from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.utils import timezone
import uuid
import json

from .models import Payment, CryptoPaymentAddress, PaymentWebhook, CurrencyRate
from .serializers import (
    PaymentSerializer, CreatePaymentSerializer,
    CreateCryptoPaymentSerializer, CryptoPaymentAddressSerializer,
    PaymentWebhookSerializer, CurrencyRateSerializer
)
from orders.models import Order
from users.models import User


class PaymentViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت پرداخت‌ها
    """
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'method', 'provider', 'currency']
    search_fields = ['payment_id', 'transaction_hash', 'order__order_number']
    ordering_fields = ['created_at', 'amount', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return Payment.objects.all()
        return Payment.objects.filter(user=user)
    
    def get_permissions(self):
        if self.action in ['create', 'retrieve', 'list']:
            return [IsAuthenticated()]
        return [IsAdminUser()]


class PaymentMethodsListView(APIView):
    """
    لیست روش‌های پرداخت
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        methods = [
            {
                'id': 'credit_card',
                'name': 'کارت بانکی',
                'description': 'پرداخت امن با کلیه کارت‌های عضو شتاب',
                'icon': 'credit-card',
                'providers': ['stripe', 'zarinpal'],
                'available': True,
                'fee_percentage': 0.02,
                'fee_fixed': 0
            },
            {
                'id': 'crypto',
                'name': 'ارز دیجیتال',
                'description': 'پرداخت با رمزارز (پشتیبانی از اتریوم، تتر، بیت‌کوین)',
                'icon': 'currency-bitcoin',
                'providers': ['metamask', 'walletconnect', 'trustwallet'],
                'available': True,
                'fee_percentage': 0.01,
                'fee_fixed': 0
            },
            {
                'id': 'wallet',
                'name': 'کیف پول',
                'description': 'پرداخت از موجودی کیف پول',
                'icon': 'wallet',
                'providers': ['internal'],
                'available': True,
                'fee_percentage': 0,
                'fee_fixed': 0
            },
            {
                'id': 'bank_transfer',
                'name': 'کارت به کارت',
                'description': 'پرداخت از طریق انتقال بانکی',
                'icon': 'bank-transfer',
                'providers': ['manual'],
                'available': True,
                'fee_percentage': 0,
                'fee_fixed': 0
            }
        ]
        
        return Response(methods)


class PaymentMethodDetailView(APIView):
    """
    جزئیات روش پرداخت
    """
    permission_classes = [AllowAny]
    
    def get(self, request, method):
        method_details = {
            'credit_card': {
                'name': 'کارت بانکی',
                'description': 'پرداخت امن با کلیه کارت‌های عضو شتاب',
                'instructions': 'اطلاعات کارت خود را وارد کنید',
                'supported_cards': ['visa', 'mastercard', 'mada'],
                'min_amount': 1000,
                'max_amount': 50000000,
                'processing_time': 'فوری'
            },
            'crypto': {
                'name': 'ارز دیجیتال',
                'description': 'پرداخت با رمزارز',
                'instructions': 'کیف پول خود را متصل کنید و تأیید کنید',
                'supported_currencies': ['ETH', 'USDT', 'BTC'],
                'supported_networks': ['ethereum', 'polygon', 'bsc'],
                'min_amount': 0.001,
                'processing_time': '2-5 دقیقه'
            },
            'wallet': {
                'name': 'کیف پول',
                'description': 'پرداخت از موجودی کیف پول',
                'instructions': 'از موجودی کیف پول خود استفاده کنید',
                'min_amount': 1000,
                'processing_time': 'فوری'
            },
            'bank_transfer': {
                'name': 'کارت به کارت',
                'description': 'پرداخت از طریق انتقال بانکی',
                'instructions': 'مبلغ را به شماره کارت زیر واریز کنید',
                'bank_accounts': [
                    {'bank': 'ملت', 'card_number': '6104-3378-****-****'},
                    {'bank': 'پاسارگاد', 'card_number': '5022-2910-****-****'}
                ],
                'processing_time': '24 ساعت'
            }
        }
        
        if method in method_details:
            return Response(method_details[method])
        
        return Response(
            {'error': 'روش پرداخت یافت نشد'},
            status=status.HTTP_404_NOT_FOUND
        )


class CreatePaymentView(APIView):
    """
    ایجاد پرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = CreatePaymentSerializer(data=request.data)
        if serializer.is_valid():
            order_id = serializer.validated_data['order_id']
            payment_method = serializer.validated_data['payment_method']
            provider = serializer.validated_data.get('provider', 'stripe')
            
            try:
                order = Order.objects.get(id=order_id, user=request.user)
            except Order.DoesNotExist:
                return Response(
                    {'error': 'سفارش یافت نشد'},
                    status=status.HTTP_404_NOT_FOUND
            )
            
            # ایجاد رکورد پرداخت
            payment = Payment.objects.create(
                payment_id=str(uuid.uuid4()),
                order=order,
                user=request.user,
                amount=order.total,
                currency='IRT',
                method=payment_method,
                provider=provider,
                status='pending'
            )
            
            # بر اساس روش پرداخت، ادامه فرآیند
            if payment_method == 'crypto':
                return Response({
                    'message': 'برای ادامه پرداخت با رمزارز، از endpoint مخصوص استفاده کنید',
                    'payment_id': payment.payment_id,
                    'redirect_url': f'/api/payments/create/crypto/?payment_id={payment.payment_id}'
                })
            
            elif payment_method == 'wallet':
                # بررسی موجودی کیف پول
                if request.user.balance >= order.total:
                    payment.status = 'processing'
                    payment.save()
                    
                    return Response({
                        'message': 'پرداخت از کیف پول در حال پردازش است',
                        'payment_id': payment.payment_id,
                        'action': 'confirm_wallet_payment'
                    })
                else:
                    return Response(
                        {'error': 'موجودی کیف پول کافی نیست'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            elif payment_method == 'credit_card':
                # ایجاد لینک پرداخت
                payment_url = f'https://payment-gateway.com/pay/{payment.payment_id}'
                
                return Response({
                    'message': 'برای تکمیل پرداخت به درگاه هدایت می‌شوید',
                    'payment_id': payment.payment_id,
                    'redirect_url': payment_url,
                    'payment_amount': payment.amount,
                    'payment_currency': payment.currency
                })
            
            else:
                return Response({
                    'message': 'پرداخت ایجاد شد',
                    'payment_id': payment.payment_id,
                    'status': payment.status
                })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CreateCryptoPaymentView(APIView):
    """
    ایجاد پرداخت با رمزارز
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = CreateCryptoPaymentSerializer(data=request.data)
        if serializer.is_valid():
            order_id = serializer.validated_data['order_id']
            crypto_currency = serializer.validated_data['crypto_currency']
            network = serializer.validated_data['network']
            
            try:
                order = Order.objects.get(id=order_id, user=request.user)
            except Order.DoesNotExist:
                return Response(
                    {'error': 'سفارش یافت نشد'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # تبدیل مبلغ به رمزارز (نیاز به API نرخ تبدیل)
            # برای نمونه، نرخ ثابت
            exchange_rate = 200000000  # 1 ETH = 200,000,000 تومان
            crypto_amount = order.total / exchange_rate
            
            # ایجاد آدرس دریافت
            crypto_address = CryptoPaymentAddress.objects.create(
                currency=crypto_currency,
                network=network,
                address='0x' + str(uuid.uuid4().hex[:40]),
                private_key_encrypted='encrypted_key',  # در واقعیت باید رمزگذاری شود
                order=order,
                user=request.user,
                expected_amount=crypto_amount,
                expires_at=timezone.now() + timezone.timedelta(minutes=30)
            )
            
            # ایجاد رکورد پرداخت
            payment = Payment.objects.create(
                payment_id=str(uuid.uuid4()),
                order=order,
                user=request.user,
                amount=order.total,
                currency='IRT',
                crypto_amount=crypto_amount,
                crypto_currency=crypto_currency,
                crypto_address=crypto_address.address,
                method='crypto',
                provider='web3',
                status='pending'
            )
            
            return Response({
                'message': 'آدرس دریافت رمزارز ایجاد شد',
                'payment_id': payment.payment_id,
                'crypto_address': crypto_address.address,
                'crypto_amount': crypto_amount,
                'crypto_currency': crypto_currency,
                'network': network,
                'expires_at': crypto_address.expires_at,
                'qr_code_url': f'https://api.qrserver.com/v1/create-qr-code/?size=200x200&data={crypto_address.address}'
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProcessPaymentView(APIView):
    """
    پردازش پرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, payment_id):
        try:
            payment = Payment.objects.get(payment_id=payment_id, user=request.user)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'پرداخت یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if payment.status != 'pending':
            return Response(
                {'error': 'این پرداخت قبلاً پردازش شده است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # شبیه‌سازی پردازش پرداخت
        payment.status = 'processing'
        payment.save()
        
        # در اینجا باید با درگاه پرداخت ارتباط برقرار شود
        # فعلاً شبیه‌سازی می‌کنیم
        
        return Response({
            'message': 'پرداخت در حال پردازش است',
            'payment_id': payment.payment_id,
            'status': payment.status,
            'next_action': 'wait_for_callback'
        })


class ProcessCryptoPaymentView(APIView):
    """
    پردازش پرداخت رمزارز
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, payment_id):
        try:
            payment = Payment.objects.get(payment_id=payment_id, user=request.user)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'پرداخت یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        transaction_hash = request.data.get('transaction_hash')
        
        if not transaction_hash:
            return Response(
                {'error': 'شناسه تراکنش الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        payment.transaction_hash = transaction_hash
        payment.status = 'processing'
        payment.save()
        
        # بررسی تراکنش در بلاکچین
        # این بخش نیاز به اتصال به node بلاکچین دارد
        
        return Response({
            'message': 'تراکنش ثبت شد و در حال بررسی است',
            'payment_id': payment.payment_id,
            'transaction_hash': transaction_hash,
            'status': payment.status,
            'check_url': f'/api/payments/verify/crypto/{payment.payment_id}/'
        })


class VerifyPaymentView(APIView):
    """
    تأیید وضعیت پرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, payment_id):
        try:
            payment = Payment.objects.get(payment_id=payment_id)
            
            # بررسی دسترسی
            if not request.user.is_staff and payment.user != request.user:
                return Response(
                    {'error': 'دسترسی غیرمجاز'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # شبیه‌سازی تأیید پرداخت
            # در واقعیت باید با درگاه پرداخت چک شود
            
            if payment.status == 'pending':
                # شبیه‌سازی پرداخت موفق
                payment.status = 'completed'
                payment.completed_at = timezone.now()
                payment.is_verified = True
                payment.save()
                
                # به‌روزرسانی سفارش
                payment.order.payment_status = 'paid'
                payment.order.paid_at = timezone.now()
                payment.order.save()
            
            serializer = PaymentSerializer(payment)
            return Response(serializer.data)
        
        except Payment.DoesNotExist:
            return Response(
                {'error': 'پرداخت یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class VerifyCryptoPaymentView(APIView):
    """
    تأیید پرداخت رمزارز
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, payment_id):
        try:
            payment = Payment.objects.get(payment_id=payment_id)
            
            # بررسی دسترسی
            if not request.user.is_staff and payment.user != request.user:
                return Response(
                    {'error': 'دسترسی غیرمجاز'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # شبیه‌سازی بررسی تراکنش بلاکچین
            if payment.transaction_hash:
                # فرض می‌کنیم تراکنش تأیید شده است
                payment.status = 'completed'
                payment.completed_at = timezone.now()
                payment.is_verified = True
                payment.block_number = 12345678  # شماره بلاک فرضی
                payment.save()
                
                # به‌روزرسانی سفارش
                payment.order.payment_status = 'paid'
                payment.order.paid_at = timezone.now()
                payment.order.save()
                
                # به‌روزرسانی آدرس رمزارز
                if payment.crypto_address:
                    try:
                        crypto_address = CryptoPaymentAddress.objects.get(
                            address=payment.crypto_address
                        )
                        crypto_address.is_used = True
                        crypto_address.received_amount = payment.crypto_amount
                        crypto_address.save()
                    except CryptoPaymentAddress.DoesNotExist:
                        pass
            
            serializer = PaymentSerializer(payment)
            return Response(serializer.data)
        
        except Payment.DoesNotExist:
            return Response(
                {'error': 'پرداخت یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class StripeWebhookView(APIView):
    """
    وب‌هوک Stripe
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        payload = request.body
        sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
        
        # در اینجا باید payload را با secret key Stripe تأیید کنید
        
        try:
            # پردازش رویداد
            event = json.loads(payload)
            
            # ذخیره وب‌هوک
            webhook = PaymentWebhook.objects.create(
                source='stripe',
                event_type=event.get('type'),
                payload=event
            )
            
            # پردازش بر اساس نوع رویداد
            if event['type'] == 'payment_intent.succeeded':
                payment_intent = event['data']['object']
                payment_id = payment_intent.get('metadata', {}).get('payment_id')
                
                if payment_id:
                    try:
                        payment = Payment.objects.get(payment_id=payment_id)
                        payment.status = 'completed'
                        payment.completed_at = timezone.now()
                        payment.is_verified = True
                        payment.save()
                        
                        webhook.payment = payment
                        webhook.processed = True
                        webhook.save()
                        
                        # به‌روزرسانی سفارش
                        payment.order.payment_status = 'paid'
                        payment.order.paid_at = timezone.now()
                        payment.order.save()
                    
                    except Payment.DoesNotExist:
                        pass
            
            webhook.processed = True
            webhook.processed_at = timezone.now()
            webhook.save()
            
            return Response({'status': 'success'})
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class CoinbaseWebhookView(APIView):
    """
    وب‌هوک Coinbase Commerce
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        payload = request.data
        
        # ذخیره وب‌هوک
        webhook = PaymentWebhook.objects.create(
            source='coinbase',
            event_type=payload.get('event', {}).get('type'),
            payload=payload
        )
        
        # پردازش رویداد
        event_type = payload.get('event', {}).get('type')
        
        if event_type == 'charge:confirmed':
            charge = payload.get('event', {}).get('data', {})
            payment_id = charge.get('metadata', {}).get('payment_id')
            
            if payment_id:
                try:
                    payment = Payment.objects.get(payment_id=payment_id)
                    payment.status = 'completed'
                    payment.completed_at = timezone.now()
                    payment.is_verified = True
                    payment.save()
                    
                    webhook.payment = payment
                    webhook.processed = True
                    webhook.save()
                    
                    # به‌روزرسانی سفارش
                    payment.order.payment_status = 'paid'
                    payment.order.paid_at = timezone.now()
                    payment.order.save()
                
                except Payment.DoesNotExist:
                    pass
        
        webhook.processed = True
        webhook.processed_at = timezone.now()
        webhook.save()
        
        return Response({'status': 'success'})


class Web3WebhookView(APIView):
    """
    وب‌هوک Web3 (برای شنیدن تراکنش‌های بلاکچین)
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        payload = request.data
        
        # ذخیره وب‌هوک
        webhook = PaymentWebhook.objects.create(
            source='web3',
            event_type=payload.get('event_type', 'transaction'),
            payload=payload
        )
        
        # پردازش تراکنش
        transaction_hash = payload.get('transaction_hash')
        to_address = payload.get('to_address')
        amount = payload.get('amount')
        
        if transaction_hash and to_address:
            # پیدا کردن آدرس دریافتی
            try:
                crypto_address = CryptoPaymentAddress.objects.get(
                    address=to_address,
                    is_active=True,
                    is_used=False,
                    expires_at__gt=timezone.now()
                )
                
                # پیدا کردن پرداخت مرتبط
                try:
                    payment = Payment.objects.get(
                        crypto_address=to_address,
                        status='pending'
                    )
                    
                    # بررسی مبلغ
                    received_amount = float(amount)
                    if received_amount >= crypto_address.expected_amount:
                        payment.status = 'completed'
                        payment.completed_at = timezone.now()
                        payment.transaction_hash = transaction_hash
                        payment.is_verified = True
                        payment.save()
                        
                        crypto_address.received_amount = received_amount
                        crypto_address.is_used = True
                        crypto_address.save()
                        
                        webhook.payment = payment
                        webhook.processed = True
                        webhook.save()
                        
                        # به‌روزرسانی سفارش
                        payment.order.payment_status = 'paid'
                        payment.order.paid_at = timezone.now()
                        payment.order.save()
                
                except Payment.DoesNotExist:
                    pass
            
            except CryptoPaymentAddress.DoesNotExist:
                pass
        
        webhook.processed = True
        webhook.processed_at = timezone.now()
        webhook.save()
        
        return Response({'status': 'success'})


class GenerateCryptoAddressView(APIView):
    """
    ایجاد آدرس رمزارز جدید
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request):
        currency = request.data.get('currency', 'ETH')
        network = request.data.get('network', 'ethereum')
        
        # در واقعیت باید از API کیف پول استفاده شود
        # اینجا یک آدرس تصادفی ایجاد می‌کنیم
        address = '0x' + str(uuid.uuid4().hex[:40])
        
        # ذخیره در دیتابیس
        crypto_address = CryptoPaymentAddress.objects.create(
            currency=currency,
            network=network,
            address=address,
            private_key_encrypted='encrypted_' + str(uuid.uuid4().hex),
            is_active=True,
            expected_amount=0,
            expires_at=timezone.now() + timezone.timedelta(days=30)
        )
        
        serializer = CryptoPaymentAddressSerializer(crypto_address)
        return Response(serializer.data)


class CheckCryptoPaymentView(APIView):
    """
    بررسی وضعیت پرداخت رمزارز
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        address = request.data.get('address')
        
        if not address:
            return Response(
                {'error': 'آدرس الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            crypto_address = CryptoPaymentAddress.objects.get(address=address)
            
            # شبیه‌سازی بررسی تراکنش
            # در واقعیت باید از API بلاکچین استفاده شود
            
            status_info = {
                'address': crypto_address.address,
                'currency': crypto_address.currency,
                'network': crypto_address.network,
                'expected_amount': crypto_address.expected_amount,
                'received_amount': crypto_address.received_amount,
                'is_paid': crypto_address.is_paid,
                'is_expired': crypto_address.is_expired,
                'expires_at': crypto_address.expires_at,
                'transactions': []  # لیست تراکنش‌های دریافتی
            }
            
            return Response(status_info)
        
        except CryptoPaymentAddress.DoesNotExist:
            return Response(
                {'error': 'آدرس یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )


class CryptoConversionView(APIView):
    """
    تبدیل ارز
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        from_currency = request.query_params.get('from', 'IRT')
        to_currency = request.query_params.get('to', 'ETH')
        amount = float(request.query_params.get('amount', 1))
        
        # نرخ‌های تبدیل ثابت (در واقعیت باید از API استفاده شود)
        rates = {
            'IRT_TO_ETH': 200000000,  # 1 ETH = 200,000,000 تومان
            'IRT_TO_USDT': 50000,     # 1 USDT = 50,000 تومان
            'IRT_TO_BTC': 12000000000 # 1 BTC = 12,000,000,000 تومان
        }
        
        key = f'{from_currency}_TO_{to_currency}'
        
        if key in rates:
            converted_amount = amount / rates[key]
            
            return Response({
                'from': from_currency,
                'to': to_currency,
                'amount': amount,
                'converted_amount': converted_amount,
                'rate': rates[key],
                'timestamp': timezone.now()
            })
        
        return Response(
            {'error': 'نرخ تبدیل برای این جفت ارز یافت نشد'},
            status=status.HTTP_400_BAD_REQUEST
        )


class CreateRefundView(APIView):
    """
    ایجاد بازپرداخت
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request, payment_id):
        try:
            payment = Payment.objects.get(payment_id=payment_id)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'پرداخت یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if payment.status != 'completed':
            return Response(
                {'error': 'فقط پرداخت‌های تکمیل شده قابل بازپرداخت هستند'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        amount = request.data.get('amount', payment.amount)
        reason = request.data.get('reason', '')
        
        # شبیه‌سازی ایجاد بازپرداخت
        refund_id = str(uuid.uuid4())
        
        # در صورت پرداخت با رمزارز، بازپرداخت به آدرس کیف پول
        if payment.method == 'crypto':
            return Response({
                'message': 'بازپرداخت رمزارز ایجاد شد',
                'refund_id': refund_id,
                'payment_id': payment.payment_id,
                'amount': amount,
                'currency': payment.currency,
                'crypto_amount': payment.crypto_amount,
                'crypto_currency': payment.crypto_currency,
                'to_address': payment.from_address,  # بازپرداخت به آدرس فرستنده
                'status': 'pending',
                'reason': reason
            })
        else:
            return Response({
                'message': 'بازپرداخت ایجاد شد',
                'refund_id': refund_id,
                'payment_id': payment.payment_id,
                'amount': amount,
                'currency': payment.currency,
                'method': payment.method,
                'status': 'processing',
                'reason': reason,
                'estimated_time': '3-5 روز کاری'
            })


class RefundStatusView(APIView):
    """
    وضعیت بازپرداخت
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, refund_id):
        # شبیه‌سازی وضعیت بازپرداخت
        status_info = {
            'refund_id': refund_id,
            'status': 'completed',
            'amount': 100000,
            'currency': 'IRT',
            'completed_at': timezone.now() - timezone.timedelta(days=1),
            'payment_method': 'credit_card',
            'reference_number': 'REF' + str(uuid.uuid4())[:8]
        }
        
        return Response(status_info)


class PaymentHistoryView(APIView):
    """
    تاریخچه پرداخت‌ها
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        payments = Payment.objects.filter(user=user).order_by('-created_at')
        
        # فیلترها
        status_filter = request.query_params.get('status')
        method_filter = request.query_params.get('method')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        if status_filter:
            payments = payments.filter(status=status_filter)
        
        if method_filter:
            payments = payments.filter(method=method_filter)
        
        if start_date:
            payments = payments.filter(created_at__gte=start_date)
        
        if end_date:
            payments = payments.filter(created_at__lte=end_date)
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_payments = payments[start_index:end_index]
        total_payments = payments.count()
        
        serializer = PaymentSerializer(paginated_payments, many=True)
        
        return Response({
            'payments': serializer.data,
            'total': total_payments,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_payments + page_size - 1) // page_size
        })


class TransactionDetailView(APIView):
    """
    جزئیات تراکنش
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, tx_hash):
        # شبیه‌سازی اطلاعات تراکنش
        # در واقعیت باید از API بلاکچین استفاده شود
        
        transaction_info = {
            'hash': tx_hash,
            'status': 'confirmed',
            'block_number': 12345678,
            'timestamp': timezone.now() - timezone.timedelta(hours=2),
            'from_address': '0x1234567890abcdef1234567890abcdef12345678',
            'to_address': '0xabcdef1234567890abcdef1234567890abcdef12',
            'value': '0.05',
            'currency': 'ETH',
            'gas_used': 21000,
            'gas_price': '50',
            'transaction_fee': '0.00105',
            'confirmations': 12,
            'explorer_url': f'https://etherscan.io/tx/{tx_hash}'
        }
        
        return Response(transaction_info)
    
class CreateWalletPaymentView(APIView):
    """
    ایجاد پرداخت از کیف پول
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        order_id = request.data.get('order_id')
        
        if not order_id:
            return Response(
                {'error': 'شناسه سفارش الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response(
                {'error': 'سفارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # بررسی موجودی کیف پول کاربر
        if request.user.balance < order.total:
            return Response(
                {'error': 'موجودی کیف پول کافی نیست'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            with transaction.atomic():
                # کسر از کیف پول کاربر
                request.user.balance -= order.total
                request.user.save()
                
                # ایجاد رکورد پرداخت
                payment = Payment.objects.create(
                    payment_id=str(uuid.uuid4()),
                    order=order,
                    user=request.user,
                    amount=order.total,
                    currency='IRT',
                    method='wallet',
                    provider='internal',
                    status='completed',
                    completed_at=timezone.now(),
                    is_verified=True
                )
                
                # به‌روزرسانی سفارش
                order.payment_status = 'paid'
                order.paid_at = timezone.now()
                order.save()
                
                # ایجاد تاریخچه
                from orders.models import OrderStatusHistory
                OrderStatusHistory.objects.create(
                    order=order,
                    old_status='pending',
                    new_status='confirmed',
                    created_by=request.user,
                    note='پرداخت از کیف پول انجام شد'
                )
                
                serializer = PaymentSerializer(payment)
                
                return Response({
                    'message': 'پرداخت از کیف پول با موفقیت انجام شد',
                    'payment': serializer.data,
                    'new_balance': request.user.balance
                })
        
        except Exception as e:
            return Response(
                {'error': f'خطا در پردازش پرداخت: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PaymentViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت پرداخت‌ها
    """
    queryset = Payment.objects.all()  # اضافه کردن queryset
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'method', 'provider', 'currency']
    search_fields = ['payment_id', 'transaction_hash', 'order__order_number']
    ordering_fields = ['created_at', 'amount', 'status']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return Payment.objects.all()
        return Payment.objects.filter(user=user)
    
    def get_permissions(self):
        if self.action in ['create', 'retrieve', 'list']:
            return [IsAuthenticated()]
        return [IsAdminUser()]