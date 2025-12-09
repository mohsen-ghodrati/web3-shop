from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.utils import timezone
import uuid

from .models import Order, OrderItem, OrderStatusHistory, Cart, CartItem
from .serializers import (
    OrderSerializer, CreateOrderSerializer,
    CartSerializer, CartItemSerializer,
    AddToCartSerializer, UpdateCartQuantitySerializer
)
from products.models import Product, ProductVariant
from django.db import transaction
from web3 import Web3
import json


class OrderViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت سفارشات
    """
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['order_number', 'customer_email', 'tracking_number']
    ordering_fields = ['created_at', 'total', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return Order.objects.all()
        return Order.objects.filter(user=user)
    
    def get_permissions(self):
        if self.action in ['create', 'retrieve', 'list']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def create(self, request, *args, **kwargs):
        serializer = CreateOrderSerializer(data=request.data)
        if serializer.is_valid():
            # ایجاد سفارش
            order = serializer.save(
                user=request.user,
                order_number=str(uuid.uuid4())[:8].upper(),
                customer_email=request.user.email,
                customer_phone=request.user.phone if request.user.phone else '',
                subtotal=0,
                total=0
            )
            
            # محاسبه قیمت‌ها
            order.save()  # save مجدد برای محاسبه قیمت‌ها
            
            return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['POST'])
    def cancel(self, request, pk=None):
        """لغو سفارش"""
        order = self.get_object()
        
        if not order.can_cancel:
            return Response(
                {'error': 'این سفارش قابل لغو نیست'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        order.status = 'cancelled'
        order.cancelled_at = timezone.now()
        order.save()
        
        # ایجاد تاریخچه
        OrderStatusHistory.objects.create(
            order=order,
            old_status='cancelling',
            new_status='cancelled',
            created_by=request.user,
            note=f"سفارش توسط کاربر لغو شد"
        )
        
        return Response({'message': 'سفارش با موفقیت لغو شد'})


class OrderItemViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت آیتم‌های سفارش
    """
    queryset = OrderItem.objects.all()
    serializer_class = CartItemSerializer  # استفاده از سریالایزر مشابه
    permission_classes = [IsAdminUser]


class CartView(APIView):
    """
    مشاهده سبد خرید
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        serializer = CartSerializer(cart)
        return Response(serializer.data)


class CartItemsView(APIView):
    """
    مدیریت آیتم‌های سبد خرید
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        items = cart.items.all()
        serializer = CartItemSerializer(items, many=True)
        return Response(serializer.data)
    
    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        if serializer.is_valid():
            cart, created = Cart.objects.get_or_create(user=request.user)
            
            product_id = serializer.validated_data['product_id']
            variant_id = serializer.validated_data.get('variant_id')
            quantity = serializer.validated_data['quantity']
            
            try:
                product = Product.objects.get(id=product_id, is_active=True)
            except Product.DoesNotExist:
                return Response(
                    {'error': 'محصول یافت نشد'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            variant = None
            if variant_id:
                try:
                    variant = ProductVariant.objects.get(
                        id=variant_id,
                        product=product,
                        is_active=True
                    )
                except ProductVariant.DoesNotExist:
                    return Response(
                        {'error': 'واریانت یافت نشد'},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            # بررسی موجودی
            if product.track_inventory and product.inventory_quantity < quantity:
                return Response(
                    {'error': 'موجودی کافی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if variant and variant.track_inventory and variant.inventory_quantity < quantity:
                return Response(
                    {'error': 'موجودی واریانت کافی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # اضافه کردن به سبد خرید
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=product,
                variant=variant,
                defaults={'quantity': quantity}
            )
            
            if not created:
                cart_item.quantity += quantity
                cart_item.save()
            
            serializer = CartItemSerializer(cart_item)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CartItemDetailView(APIView):
    """
    مدیریت یک آیتم خاص در سبد خرید
    """
    permission_classes = [IsAuthenticated]
    
    def delete(self, request, item_id):
        cart, created = Cart.objects.get_or_create(user=request.user)
        
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.delete()
            return Response({'message': 'آیتم از سبد خرید حذف شد'})
        except CartItem.DoesNotExist:
            return Response(
                {'error': 'آیتم یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class ClearCartView(APIView):
    """
    پاک کردن سبد خرید
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        cart.items.all().delete()
        return Response({'message': 'سبد خرید پاک شد'})


class UpdateCartQuantityView(APIView):
    """
    به‌روزرسانی تعداد آیتم در سبد خرید
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        item_id = request.data.get('item_id')
        quantity = request.data.get('quantity')
        
        if not item_id or quantity is None:
            return Response(
                {'error': 'شناسه آیتم و تعداد الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
            if quantity < 0:
                raise ValueError
        except ValueError:
            return Response(
                {'error': 'تعداد باید یک عدد صحیح مثبت باشد'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cart, created = Cart.objects.get_or_create(user=request.user)
        
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            
            if quantity == 0:
                cart_item.delete()
                return Response({'message': 'آیتم حذف شد'})
            
            # بررسی موجودی
            product = cart_item.product
            variant = cart_item.variant
            
            if product.track_inventory and product.inventory_quantity < quantity:
                return Response(
                    {'error': 'موجودی کافی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if variant and variant.track_inventory and variant.inventory_quantity < quantity:
                return Response(
                    {'error': 'موجودی واریانت کافی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            cart_item.quantity = quantity
            cart_item.save()
            
            serializer = CartItemSerializer(cart_item)
            return Response(serializer.data)
        
        except CartItem.DoesNotExist:
            return Response(
                {'error': 'آیتم یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class CheckoutView(APIView):
    """
    پرداخت و نهایی کردن سفارش
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        
        if cart.item_count == 0:
            return Response(
                {'error': 'سبد خرید خالی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی موجودی تمام آیتم‌ها
        for item in cart.items.all():
            product = item.product
            variant = item.variant
            
            if product.track_inventory:
                if variant:
                    if variant.inventory_quantity < item.quantity:
                        return Response(
                            {'error': f'موجودی {product.name} - {variant.name} کافی نیست'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                else:
                    if product.inventory_quantity < item.quantity:
                        return Response(
                            {'error': f'موجودی {product.name} کافی نیست'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
        
        # ایجاد سفارش
        order = Order.objects.create(
            user=request.user,
            order_number=str(uuid.uuid4())[:8].upper(),
            customer_email=request.user.email,
            customer_phone=request.user.phone if request.user.phone else '',
            status='pending',
            payment_status='pending',
            payment_method=request.data.get('payment_method', 'credit_card'),
            shipping_cost=0,  # باید از سرویس حمل و نقل محاسبه شود
            tax_amount=0,  # باید محاسبه شود
            tax_rate=0,  # باید از تنظیمات خوانده شود
            discount_amount=0,  # اگر کد تخفیف وجود دارد
            subtotal=cart.subtotal,
            total=cart.subtotal,  # محاسبه مجدد پس از اضافه شدن مالیات و حمل و نقل
            requires_shipping=True  # بر اساس محصولات
        )
        
        # اضافه کردن آیتم‌ها به سفارش
        for cart_item in cart.items.all():
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                variant=cart_item.variant,
                product_name=cart_item.product.name,
                variant_name=cart_item.variant.name if cart_item.variant else '',
                unit_price=cart_item.unit_price,
                quantity=cart_item.quantity
            )
            
            # کاهش موجودی
            if cart_item.product.track_inventory:
                if cart_item.variant:
                    cart_item.variant.inventory_quantity -= cart_item.quantity
                    cart_item.variant.save()
                else:
                    cart_item.product.inventory_quantity -= cart_item.quantity
                    cart_item.product.save()
        
        # پاک کردن سبد خرید
        cart.items.all().delete()
        
        # ایجاد تاریخچه
        OrderStatusHistory.objects.create(
            order=order,
            old_status='',
            new_status='pending',
            created_by=request.user,
            note='سفارش ایجاد شد'
        )
        
        serializer = OrderSerializer(order)
        return Response({
            'message': 'سفارش با موفقیت ایجاد شد',
            'order': serializer.data
        }, status=status.HTTP_201_CREATED)


class ShippingOptionsView(APIView):
    """
    دریافت گزینه‌های حمل و نقل
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # این اطلاعات باید از سرویس حمل و نقل دریافت شود
        # برای نمونه، چند گزینه ثابت
        options = [
            {
                'id': 'standard',
                'name': 'حمل و نقل استاندارد',
                'description': 'تحویل در 3-5 روز کاری',
                'cost': 25000,
                'estimated_days': '3-5'
            },
            {
                'id': 'express',
                'name': 'حمل و نقل اکسپرس',
                'description': 'تحویل در 1-2 روز کاری',
                'cost': 50000,
                'estimated_days': '1-2'
            },
            {
                'id': 'free',
                'name': 'حمل و نقل رایگان',
                'description': 'تحویل در 5-7 روز کاری (برای سفارش‌های بالای 500,000 تومان)',
                'cost': 0,
                'estimated_days': '5-7',
                'min_order': 500000
            }
        ]
        
        return Response(options)


class PaymentMethodsView(APIView):
    """
    دریافت روش‌های پرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        methods = [
            {
                'id': 'credit_card',
                'name': 'کارت بانکی',
                'description': 'پرداخت با کلیه کارت‌های عضو شتاب',
                'icon': 'credit-card',
                'available': True
            },
            {
                'id': 'wallet',
                'name': 'کیف پول',
                'description': 'پرداخت از طریق کیف پول',
                'icon': 'wallet',
                'available': True
            },
            {
                'id': 'crypto',
                'name': 'ارز دیجیتال',
                'description': 'پرداخت با رمزارز (اتریوم، تتر و ...)',
                'icon': 'currency-bitcoin',
                'available': True
            },
            {
                'id': 'bank_transfer',
                'name': 'کارت به کارت',
                'description': 'پرداخت از طریق انتقال بانکی',
                'icon': 'bank',
                'available': True
            }
        ]
        
        return Response(methods)


class ApplyDiscountView(APIView):
    """
    اعمال کد تخفیف
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        discount_code = request.data.get('discount_code')
        
        if not discount_code:
            return Response(
                {'error': 'کد تخفیف الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # در اینجا باید کد تخفیف از دیتابیس بررسی شود
        # برای نمونه، یک کد ثابت
        if discount_code == 'WELCOME10':
            return Response({
                'message': 'کد تخفیف اعمال شد',
                'discount': {
                    'code': 'WELCOME10',
                    'amount': 10000,  # یا درصد
                    'type': 'fixed',  # fixed یا percent
                    'description': 'تخفیف ویژه خوش آمدگویی'
                }
            })
        
        return Response(
            {'error': 'کد تخفیف معتبر نیست'},
            status=status.HTTP_400_BAD_REQUEST
        )


class CancelOrderView(APIView):
    """
    لغو سفارش
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if not order.can_cancel:
            return Response(
                {'error': 'این سفارش قابل لغو نیست'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        order.status = 'cancelled'
        order.cancelled_at = timezone.now()
        order.save()
        
        # برگشت موجودی
        for item in order.items.all():
            if item.product.track_inventory:
                if item.variant:
                    item.variant.inventory_quantity += item.quantity
                    item.variant.save()
                else:
                    item.product.inventory_quantity += item.quantity
                    item.product.save()
        
        # ایجاد تاریخچه
        OrderStatusHistory.objects.create(
            order=order,
            old_status=order.status,
            new_status='cancelled',
            created_by=request.user,
            note='سفارش توسط کاربر لغو شد'
        )
        
        return Response({'message': 'سفارش با موفقیت لغو شد'})


class OrderStatusView(APIView):
    """
    مشاهده وضعیت سفارش
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
            
            # بررسی دسترسی
            if not request.user.is_staff and order.user != request.user:
                return Response(
                    {'error': 'دسترسی غیرمجاز'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            serializer = OrderSerializer(order)
            return Response(serializer.data)
        
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class TrackOrderView(APIView):
    """
    رهگیری سفارش
    """
    permission_classes = [AllowAny]
    
    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
            
            # فقط اطلاعات محدود برای رهگیری عمومی
            tracking_info = {
                'order_number': order.order_number,
                'status': order.status,
                'shipping_method': order.shipping_method,
                'tracking_number': order.tracking_number,
                'tracking_url': order.tracking_url,
                'shipped_at': order.shipped_at,
                'delivered_at': order.delivered_at,
                'estimated_delivery': None  # باید محاسبه شود
            }
            
            return Response(tracking_info)
        
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class DownloadInvoiceView(APIView):
    """
    دانلود فاکتور سفارش
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
            
            # در اینجا باید فاکتور ایجاد شود
            # فعلاً فقط اطلاعات بازگردانده می‌شود
            invoice_data = {
                'order_number': order.order_number,
                'date': order.created_at.strftime('%Y/%m/%d'),
                'customer': {
                    'name': f"{order.user.first_name} {order.user.last_name}",
                    'email': order.customer_email,
                    'phone': order.customer_phone
                },
                'items': [],
                'totals': {
                    'subtotal': order.subtotal,
                    'shipping': order.shipping_cost,
                    'tax': order.tax_amount,
                    'discount': order.discount_amount,
                    'total': order.total
                },
                'payment_method': order.get_payment_method_display(),
                'status': order.get_status_display()
            }
            
            for item in order.items.all():
                invoice_data['items'].append({
                    'name': item.product_name,
                    'variant': item.variant_name,
                    'quantity': item.quantity,
                    'unit_price': item.unit_price,
                    'total': item.total_price
                })
            
            return Response(invoice_data)
        
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class CreateReturnView(APIView):
    """
    ایجاد درخواست مرجوعی
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
            
            if not order.can_return:
                return Response(
                    {'error': 'این سفارش قابل مرجوعی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            item_id = request.data.get('item_id')
            quantity = request.data.get('quantity')
            reason = request.data.get('reason', '')
            
            if not item_id or not quantity:
                return Response(
                    {'error': 'شناسه آیتم و تعداد الزامی است'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                order_item = OrderItem.objects.get(id=item_id, order=order)
            except OrderItem.DoesNotExist:
                return Response(
                    {'error': 'آیتم سفارش یافت نشد'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            if quantity > order_item.quantity:
                return Response(
                    {'error': 'تعداد درخواستی بیشتر از تعداد خریداری شده است'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # در اینجا باید درخواست مرجوعی در دیتابیس ذخیره شود
            # فعلاً فقط پیام بازگردانده می‌شود
            
            return Response({
                'message': 'درخواست مرجوعی ثبت شد',
                'return': {
                    'order_id': order.id,
                    'item_id': item_id,
                    'quantity': quantity,
                    'reason': reason,
                    'status': 'pending',
                    'created_at': timezone.now()
                }
            })
        
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class RequestRefundView(APIView):
    """
    درخواست بازپرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
            
            if order.status != 'delivered':
                return Response(
                    {'error': 'فقط سفارش‌های تحویل شده قابل بازپرداخت هستند'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            reason = request.data.get('reason', '')
            
            # در اینجا باید درخواست بازپرداخت در دیتابیس ذخیره شود
            
            return Response({
                'message': 'درخواست بازپرداخت ثبت شد',
                'refund': {
                    'order_id': order.id,
                    'amount': order.total,
                    'reason': reason,
                    'status': 'pending',
                    'created_at': timezone.now()
                }
            })
        
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )

# ==================== WEB3 VIEWS ====================

class CreateWeb3OrderView(APIView):
    """
    ایجاد سفارش Web3 (با NFT)
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        cart, created = Cart.objects.get_or_create(user=request.user)
        
        if cart.item_count == 0:
            return Response(
                {'error': 'سبد خرید خالی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی اینکه آیا محصولات NFT در سبد خرید هستند
        nft_items = []
        for item in cart.items.all():
            if item.product.is_nft or (item.variant and item.variant.nft_address):
                nft_items.append(item)
        
        if not nft_items:
            return Response(
                {'error': 'هیچ محصول NFT در سبد خرید نیست'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی موجودی NFTها
        for item in nft_items:
            if item.product.track_inventory and item.product.inventory_quantity < item.quantity:
                return Response(
                    {'error': f'موجودی NFT {item.product.name} کافی نیست'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        try:
            with transaction.atomic():
                # ایجاد سفارش
                order = Order.objects.create(
                    user=request.user,
                    order_number=str(uuid.uuid4())[:8].upper(),
                    customer_email=request.user.email,
                    customer_phone=request.user.phone if request.user.phone else '',
                    status='pending',
                    payment_status='pending',
                    payment_method='crypto',
                    shipping_cost=0,
                    tax_amount=0,
                    tax_rate=0,
                    discount_amount=0,
                    subtotal=cart.subtotal,
                    total=cart.subtotal,
                    requires_shipping=False  # NFTها معمولاً نیازی به حمل و نقل ندارند
                )
                
                # اضافه کردن آیتم‌ها به سفارش
                for cart_item in cart.items.all():
                    order_item = OrderItem.objects.create(
                        order=order,
                        product=cart_item.product,
                        variant=cart_item.variant,
                        product_name=cart_item.product.name,
                        variant_name=cart_item.variant.name if cart_item.variant else '',
                        unit_price=cart_item.unit_price,
                        quantity=cart_item.quantity,
                        is_nft=cart_item.product.is_nft,
                        nft_address=cart_item.product.nft_address if cart_item.product.is_nft else None,
                        token_id=cart_item.product.token_id if cart_item.product.is_nft else None
                    )
                    
                    # کاهش موجودی
                    if cart_item.product.track_inventory:
                        if cart_item.variant:
                            cart_item.variant.inventory_quantity -= cart_item.quantity
                            cart_item.variant.save()
                        else:
                            cart_item.product.inventory_quantity -= cart_item.quantity
                            cart_item.product.save()
                
                # پاک کردن سبد خرید
                cart.items.all().delete()
                
                # ایجاد تاریخچه
                OrderStatusHistory.objects.create(
                    order=order,
                    old_status='',
                    new_status='pending',
                    created_by=request.user,
                    note='سفارش NFT ایجاد شد'
                )
                
                # ایجاد آدرس پرداخت Web3
                from payments.models import CryptoPaymentAddress
                
                crypto_address = CryptoPaymentAddress.objects.create(
                    currency='ETH',
                    network='ethereum',
                    address='0x' + str(uuid.uuid4().hex[:40]),  # آدرس موقت
                    private_key_encrypted='encrypted_' + str(uuid.uuid4().hex),
                    order=order,
                    user=request.user,
                    expected_amount=order.total / 200000000,  # فرض: 1 ETH = 200,000,000 تومان
                    expires_at=timezone.now() + timezone.timedelta(minutes=30)
                )
                
                # ایجاد رکورد پرداخت
                from payments.models import Payment
                
                payment = Payment.objects.create(
                    payment_id=str(uuid.uuid4()),
                    order=order,
                    user=request.user,
                    amount=order.total,
                    currency='IRT',
                    crypto_amount=crypto_address.expected_amount,
                    crypto_currency='ETH',
                    crypto_address=crypto_address.address,
                    method='crypto',
                    provider='web3',
                    status='pending'
                )
                
                serializer = OrderSerializer(order)
                
                return Response({
                    'message': 'سفارش NFT با موفقیت ایجاد شد',
                    'order': serializer.data,
                    'payment': {
                        'payment_id': payment.payment_id,
                        'crypto_address': crypto_address.address,
                        'crypto_amount': crypto_address.expected_amount,
                        'crypto_currency': 'ETH',
                        'network': 'ethereum',
                        'expires_at': crypto_address.expires_at
                    }
                }, status=status.HTTP_201_CREATED)
        
        except Exception as e:
            return Response(
                {'error': f'خطا در ایجاد سفارش: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VerifyWeb3OrderView(APIView):
    """
    تأیید سفارش Web3
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        order_id = request.data.get('order_id')
        transaction_hash = request.data.get('transaction_hash')
        
        if not order_id or not transaction_hash:
            return Response(
                {'error': 'شناسه سفارش و هش تراکنش الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if order.payment_status == 'paid':
            return Response(
                {'error': 'این سفارش قبلاً پرداخت شده است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # در اینجا باید تراکنش در بلاکچین بررسی شود
        # فعلاً شبیه‌سازی می‌کنیم
        
        try:
            with transaction.atomic():
                # به‌روزرسانی سفارش
                order.payment_status = 'paid'
                order.status = 'confirmed'
                order.paid_at = timezone.now()
                order.transaction_hash = transaction_hash
                order.save()
                
                # به‌روزرسانی پرداخت
                from payments.models import Payment
                try:
                    payment = Payment.objects.get(order=order, method='crypto')
                    payment.status = 'completed'
                    payment.completed_at = timezone.now()
                    payment.transaction_hash = transaction_hash
                    payment.is_verified = True
                    payment.save()
                except Payment.DoesNotExist:
                    pass
                
                # ایجاد تاریخچه
                OrderStatusHistory.objects.create(
                    order=order,
                    old_status='pending',
                    new_status='confirmed',
                    created_by=request.user,
                    note=f'پرداخت Web3 تأیید شد. Transaction hash: {transaction_hash[:20]}...'
                )
                
                # انتقال NFTها به کیف پول کاربر
                self.transfer_nfts(order, request.user)
                
                serializer = OrderSerializer(order)
                
                return Response({
                    'message': 'سفارش Web3 با موفقیت تأیید شد',
                    'order': serializer.data,
                    'transaction': {
                        'hash': transaction_hash,
                        'status': 'confirmed',
                        'confirmed_at': timezone.now()
                    }
                })
        
        except Exception as e:
            return Response(
                {'error': f'خطا در تأیید سفارش: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def transfer_nfts(self, order, user):
        """انتقال NFTها به کیف پول کاربر"""
        # این تابع در واقعیت باید با قرارداد هوشمند ارتباط برقرار کند
        # فعلاً فقط به‌روزرسانی رکوردها
        
        for item in order.items.filter(is_nft=True):
            # در اینجا باید NFT از کیف پول فروشگاه به کیف پول کاربر منتقل شود
            # فعلاً فقط لاگ می‌کنیم
            print(f"Transferring NFT {item.product.name} to user {user.email}")
            
            # به‌روزرسانی اطلاعات NFT در دیتابیس
            if item.product.is_nft:
                # می‌توانیم مالک جدید را ذخیره کنیم
                pass


class OrderViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت سفارشات
    """
    queryset = Order.objects.all()  # اضافه کردن queryset
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['order_number', 'customer_email', 'tracking_number']
    ordering_fields = ['created_at', 'total', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return Order.objects.all()
        return Order.objects.filter(user=user)
    
    def get_permissions(self):
        if self.action in ['create', 'retrieve', 'list']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def create(self, request, *args, **kwargs):
        serializer = CreateOrderSerializer(data=request.data)
        if serializer.is_valid():
            # ایجاد سفارش
            order = serializer.save(
                user=request.user,
                order_number=str(uuid.uuid4())[:8].upper(),
                customer_email=request.user.email,
                customer_phone=request.user.phone if request.user.phone else '',
                subtotal=0,
                total=0
            )
            
            # محاسبه قیمت‌ها
            order.save()  # save مجدد برای محاسبه قیمت‌ها
            
            return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['POST'])
    def cancel(self, request, pk=None):
        """لغو سفارش"""
        order = self.get_object()
        
        if not order.can_cancel:
            return Response(
                {'error': 'این سفارش قابل لغو نیست'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        order.status = 'cancelled'
        order.cancelled_at = timezone.now()
        order.save()
        
        # ایجاد تاریخچه
        OrderStatusHistory.objects.create(
            order=order,
            old_status='cancelling',
            new_status='cancelled',
            created_by=request.user,
            note=f"سفارش توسط کاربر لغو شد"
        )
        
        return Response({'message': 'سفارش با موفقیت لغو شد'})


class OrderItemViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت آیتم‌های سفارش
    """
    queryset = OrderItem.objects.all()  # اضافه کردن queryset
    serializer_class = CartItemSerializer  # استفاده از سریالایزر مشابه
    permission_classes = [IsAdminUser]