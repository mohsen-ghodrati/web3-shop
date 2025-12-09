from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count, Avg, F, ExpressionWrapper, DecimalField
from django.shortcuts import get_object_or_404

from .models import (
    Category, Brand, Product, ProductImage, ProductVariant,
    VariantAttribute, ProductAttribute, ProductTag, InventoryHistory
)
from .serializers import (
    CategorySerializer, CategoryTreeSerializer,
    ProductListSerializer, ProductDetailSerializer,
    ProductVariantSerializer, ProductImageSerializer,
    ProductAttributeSerializer, ProductTagSerializer
)
from .filters import ProductFilter


class CategoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت دسته‌بندی‌ها
    """
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    @action(detail=True, methods=['GET'])
    def products(self, request, pk=None):
        """
        دریافت محصولات یک دسته‌بندی خاص
        """
        category = self.get_object()
        products = category.products.filter(is_active=True)
        
        # فیلتر کردن بر اساس پارامترهای درخواست
        filter_backend = ProductFilter()
        filtered_queryset = filter_backend.filter_queryset(request, products, self)
        
        page = self.paginate_queryset(filtered_queryset)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(filtered_queryset, many=True)
        return Response(serializer.data)


class CategoryTreeView(APIView):
    """
    دریافت درخت کامل دسته‌بندی‌ها
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        root_categories = Category.objects.filter(parent=None, is_active=True)
        serializer = CategoryTreeSerializer(root_categories, many=True)
        return Response(serializer.data)


class BrandViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت برندها
    """
    queryset = Brand.objects.filter(is_active=True)  # اضافه کردن queryset
    serializer_class = CategorySerializer  # استفاده از همان سریالایزر برای سادگی
    permission_classes = [AllowAny]
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    @action(detail=True, methods=['GET'])
    def products(self, request, pk=None):
        """
        دریافت محصولات یک برند خاص
        """
        brand = self.get_object()
        products = brand.products.filter(is_active=True)
        
        page = self.paginate_queryset(products)
        if page is not None:
            serializer = ProductListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)


class ProductViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت محصولات
    """
    queryset = Product.objects.filter(is_active=True)
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['name', 'description', 'short_description', 'sku', 'tags__name']
    ordering_fields = ['price', 'created_at', 'average_rating', 'name']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ProductListSerializer
        return ProductDetailSerializer
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # فیلترهای اضافی
        category = self.request.query_params.get('category', None)
        if category:
            queryset = queryset.filter(categories__id=category)
        
        brand = self.request.query_params.get('brand', None)
        if brand:
            queryset = queryset.filter(brand__id=brand)
        
        min_price = self.request.query_params.get('min_price', None)
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        
        max_price = self.request.query_params.get('max_price', None)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        
        in_stock = self.request.query_params.get('in_stock', None)
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(
                Q(track_inventory=False) | 
                Q(inventory_quantity__gt=0)
            )
        
        featured = self.request.query_params.get('featured', None)
        if featured and featured.lower() == 'true':
            queryset = queryset.filter(is_featured=True)
        
        on_sale = self.request.query_params.get('on_sale', None)
        if on_sale and on_sale.lower() == 'true':
            queryset = queryset.filter(compare_at_price__gt=F('price'))
        
        is_nft = self.request.query_params.get('is_nft', None)
        if is_nft:
            queryset = queryset.filter(is_nft=(is_nft.lower() == 'true'))
        
        return queryset.distinct()
    
    @action(detail=True, methods=['GET'])
    def variants(self, request, pk=None):
        """
        دریافت واریانت‌های یک محصول
        """
        product = self.get_object()
        variants = product.variants.filter(is_active=True)
        serializer = ProductVariantSerializer(variants, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'])
    def related(self, request, pk=None):
        """
        دریافت محصولات مرتبط
        """
        product = self.get_object()
        
        # پیدا کردن محصولات با دسته‌بندی مشترک
        related_products = Product.objects.filter(
            categories__in=product.categories.all(),
            is_active=True
        ).exclude(id=product.id).distinct()[:10]
        
        serializer = ProductListSerializer(related_products, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['POST'])
    def adjust_inventory(self, request, pk=None):
        """
        تنظیم موجودی محصول
        """
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can adjust inventory'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = self.get_object()
        quantity = request.data.get('quantity')
        change_type = request.data.get('change_type', 'adjustment')
        note = request.data.get('note', '')
        
        if quantity is None:
            return Response(
                {'error': 'Quantity is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
        except ValueError:
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ایجاد تاریخچه موجودی
        old_quantity = product.inventory_quantity
        new_quantity = max(0, old_quantity + quantity)
        
        InventoryHistory.objects.create(
            product=product,
            change_type=change_type,
            quantity_change=quantity,
            new_quantity=new_quantity,
            note=note,
            created_by=request.user
        )
        
        # به‌روزرسانی موجودی محصول
        product.inventory_quantity = new_quantity
        product.save()
        
        return Response({
            'message': 'Inventory adjusted successfully',
            'old_quantity': old_quantity,
            'new_quantity': new_quantity,
            'change': quantity
        })


# Viewهای اضافی که در urls.py اشاره شده‌اند

class ProductImagesView(APIView):
    """
    مدیریت تصاویر محصول
    """
    permission_classes = [AllowAny]
    
    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk, is_active=True)
        images = product.images.all().order_by('order', '-is_primary')
        serializer = ProductImageSerializer(images, many=True)
        return Response(serializer.data)
    
    def post(self, request, pk):
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can add images'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductImageSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(product=product)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductAttributesView(APIView):
    """
    مدیریت ویژگی‌های محصول
    """
    permission_classes = [AllowAny]
    
    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk, is_active=True)
        attributes = product.attributes.all().order_by('order', 'name')
        serializer = ProductAttributeSerializer(attributes, many=True)
        return Response(serializer.data)
    
    def post(self, request, pk):
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can add attributes'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductAttributeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(product=product)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductTagsView(APIView):
    """
    مدیریت تگ‌های محصول
    """
    permission_classes = [AllowAny]
    
    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk, is_active=True)
        tags = product.tags.all()
        serializer = ProductTagSerializer(tags, many=True)
        return Response(serializer.data)
    
    def post(self, request, pk):
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can add tags'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = get_object_or_404(Product, pk=pk)
        serializer = ProductTagSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(product=product)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductInventoryView(APIView):
    """
    مشاهده و مدیریت موجودی محصول
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, pk):
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can view inventory details'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = get_object_or_404(Product, pk=pk)
        
        inventory_data = {
            'product': product.name,
            'sku': product.sku,
            'current_inventory': product.inventory_quantity,
            'low_stock_threshold': product.low_stock_threshold,
            'track_inventory': product.track_inventory,
            'allow_backorder': product.allow_backorder,
            'is_in_stock': product.is_in_stock,
            'is_low_stock': product.is_low_stock,
            'variants': []
        }
        
        # اطلاعات واریانت‌ها
        for variant in product.variants.all():
            inventory_data['variants'].append({
                'id': variant.id,
                'name': variant.name,
                'sku': variant.sku,
                'inventory_quantity': variant.inventory_quantity,
                'is_in_stock': variant.is_in_stock
            })
        
        return Response(inventory_data)


class ProductSearchView(APIView):
    """
    جستجوی پیشرفته محصولات
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        query = request.query_params.get('q', '')
        
        if not query:
            return Response({'products': []})
        
        # جستجو در چندین فیلد
        products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(short_description__icontains=query) |
            Q(sku__icontains=query) |
            Q(tags__name__icontains=query)
        ).filter(is_active=True).distinct()
        
        # فیلترهای اضافی
        min_price = request.query_params.get('min_price')
        max_price = request.query_params.get('max_price')
        category = request.query_params.get('category')
        brand = request.query_params.get('brand')
        
        if min_price:
            products = products.filter(price__gte=min_price)
        if max_price:
            products = products.filter(price__lte=max_price)
        if category:
            products = products.filter(categories__id=category)
        if brand:
            products = products.filter(brand__id=brand)
        
        # مرتب‌سازی
        sort_by = request.query_params.get('sort_by', 'relevance')
        if sort_by == 'price_asc':
            products = products.order_by('price')
        elif sort_by == 'price_desc':
            products = products.order_by('-price')
        elif sort_by == 'newest':
            products = products.order_by('-created_at')
        elif sort_by == 'rating':
            products = products.annotate(
                avg_rating=Avg('reviews__rating')
            ).order_by('-avg_rating')
        
        # صفحه‌بندی
        page = request.query_params.get('page', 1)
        page_size = request.query_params.get('page_size', 20)
        
        try:
            page = int(page)
            page_size = int(page_size)
        except ValueError:
            page = 1
            page_size = 20
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_products = products[start_index:end_index]
        total_products = products.count()
        
        serializer = ProductListSerializer(paginated_products, many=True)
        
        return Response({
            'products': serializer.data,
            'total': total_products,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_products + page_size - 1) // page_size
        })


class ProductFilterView(APIView):
    """
    فیلتر کردن محصولات بر اساس پارامترهای مختلف
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        from django.db.models import Min, Max
        
        # دریافت تمام پارامترهای فیلتر
        filters = {}
        
        # فیلترهای قیمت
        min_price = Product.objects.filter(is_active=True).aggregate(Min('price'))['price__min']
        max_price = Product.objects.filter(is_active=True).aggregate(Max('price'))['price__max']
        
        # دسته‌بندی‌ها
        categories = Category.objects.filter(is_active=True, products__is_active=True).distinct()
        category_list = [
            {'id': cat.id, 'name': cat.name, 'count': cat.products.filter(is_active=True).count()}
            for cat in categories
        ]
        
        # برندها
        brands = Brand.objects.filter(is_active=True, products__is_active=True).distinct()
        brand_list = [
            {'id': brand.id, 'name': brand.name, 'count': brand.products.filter(is_active=True).count()}
            for brand in brands
        ]
        
        # وضعیت موجودی
        in_stock_count = Product.objects.filter(
            is_active=True,
            inventory_quantity__gt=0
        ).count()
        
        on_sale_count = Product.objects.filter(
            is_active=True,
            compare_at_price__gt=F('price')
        ).count()
        
        return Response({
            'price_range': {
                'min': min_price or 0,
                'max': max_price or 0
            },
            'categories': category_list,
            'brands': brand_list,
            'in_stock_count': in_stock_count,
            'on_sale_count': on_sale_count
        })


class FeaturedProductsView(APIView):
    """
    دریافت محصولات ویژه
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        products = Product.objects.filter(
            is_active=True,
            is_featured=True
        ).order_by('-created_at')[:20]
        
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)


class NewArrivalsView(APIView):
    """
    دریافت محصولات جدید
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        from datetime import datetime, timedelta
        
        # محصولات 30 روز اخیر
        thirty_days_ago = datetime.now() - timedelta(days=30)
        
        products = Product.objects.filter(
            is_active=True,
            created_at__gte=thirty_days_ago
        ).order_by('-created_at')[:20]
        
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)


class OnSaleProductsView(APIView):
    """
    دریافت محصولات حراج
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        products = Product.objects.filter(
            is_active=True,
            compare_at_price__gt=F('price')
        ).annotate(
            discount_percent=ExpressionWrapper(
                (F('compare_at_price') - F('price')) / F('compare_at_price') * 100,
                output_field=DecimalField(max_digits=5, decimal_places=2)
            )
        ).order_by('-discount_percent')[:20]
        
        serializer = ProductListSerializer(products, many=True)
        return Response(serializer.data)


class InventoryAdjustView(APIView):
    """
    تنظیم موجودی محصولات
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request):
        product_id = request.data.get('product_id')
        variant_id = request.data.get('variant_id', None)
        quantity = request.data.get('quantity')
        change_type = request.data.get('change_type', 'adjustment')
        note = request.data.get('note', '')
        
        if not product_id or quantity is None:
            return Response(
                {'error': 'Product ID and quantity are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response(
                {'error': 'Product not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        variant = None
        if variant_id:
            try:
                variant = ProductVariant.objects.get(id=variant_id, product=product)
            except ProductVariant.DoesNotExist:
                return Response(
                    {'error': 'Variant not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        try:
            quantity = int(quantity)
        except ValueError:
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ایجاد تاریخچه موجودی
        if variant:
            old_quantity = variant.inventory_quantity
            new_quantity = max(0, old_quantity + quantity)
            
            InventoryHistory.objects.create(
                product=product,
                variant=variant,
                change_type=change_type,
                quantity_change=quantity,
                new_quantity=new_quantity,
                note=note,
                created_by=request.user
            )
            
            # به‌روزرسانی موجودی واریانت
            variant.inventory_quantity = new_quantity
            variant.save()
            
            target_name = f"{product.name} - {variant.name}"
        else:
            old_quantity = product.inventory_quantity
            new_quantity = max(0, old_quantity + quantity)
            
            InventoryHistory.objects.create(
                product=product,
                change_type=change_type,
                quantity_change=quantity,
                new_quantity=new_quantity,
                note=note,
                created_by=request.user
            )
            
            # به‌روزرسانی موجودی محصول
            product.inventory_quantity = new_quantity
            product.save()
            
            target_name = product.name
        
        return Response({
            'message': 'Inventory adjusted successfully',
            'target': target_name,
            'old_quantity': old_quantity,
            'new_quantity': new_quantity,
            'change': quantity
        })


class InventoryHistoryView(APIView):
    """
    مشاهده تاریخچه موجودی یک محصول
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, product_id):
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can view inventory history'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response(
                {'error': 'Product not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        history = InventoryHistory.objects.filter(product=product).order_by('-created_at')
        
        history_data = []
        for item in history:
            history_data.append({
                'id': item.id,
                'date': item.created_at,
                'change_type': item.get_change_type_display(),
                'quantity_change': item.quantity_change,
                'new_quantity': item.new_quantity,
                'variant': item.variant.name if item.variant else None,
                'note': item.note,
                'user': item.created_by.email if item.created_by else 'System'
            })
        
        return Response({
            'product': product.name,
            'sku': product.sku,
            'current_inventory': product.inventory_quantity,
            'history': history_data
        })


class ProductVariantViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت واریانت‌های محصول
    """
    queryset = ProductVariant.objects.filter(is_active=True)
    serializer_class = ProductVariantSerializer
    permission_classes = [AllowAny]
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # فیلتر بر اساس محصول
        product_id = self.request.query_params.get('product_id')
        if product_id:
            queryset = queryset.filter(product_id=product_id)
        
        # فیلتر بر اساس موجودی
        in_stock = self.request.query_params.get('in_stock')
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(
                Q(track_inventory=False) | 
                Q(inventory_quantity__gt=0)
            )
        
        return queryset
    
    @action(detail=True, methods=['POST'])
    def adjust_inventory(self, request, pk=None):
        """
        تنظیم موجودی واریانت
        """
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can adjust inventory'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        variant = self.get_object()
        quantity = request.data.get('quantity')
        change_type = request.data.get('change_type', 'adjustment')
        note = request.data.get('note', '')
        
        if quantity is None:
            return Response(
                {'error': 'Quantity is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
        except ValueError:
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ایجاد تاریخچه موجودی
        old_quantity = variant.inventory_quantity
        new_quantity = max(0, old_quantity + quantity)
        
        InventoryHistory.objects.create(
            product=variant.product,
            variant=variant,
            change_type=change_type,
            quantity_change=quantity,
            new_quantity=new_quantity,
            note=note,
            created_by=request.user
        )
        
        # به‌روزرسانی موجودی واریانت
        variant.inventory_quantity = new_quantity
        variant.save()
        
        return Response({
            'message': 'Inventory adjusted successfully',
            'variant': variant.name,
            'old_quantity': old_quantity,
            'new_quantity': new_quantity,
            'change': quantity
        })

class HealthCheckView(APIView):
    """
    بررسی سلامت سرویس
    """
    permission_classes = [AllowAny]
    
    def get(self, request):
        from django.db import connection
        from django.db.utils import OperationalError
        
        # بررسی اتصال به دیتابیس
        db_connected = True
        try:
            connection.ensure_connection()
        except OperationalError:
            db_connected = False
        
        # تعداد محصولات
        product_count = Product.objects.filter(is_active=True).count()
        
        return Response({
            'status': 'healthy',
            'database': 'connected' if db_connected else 'disconnected',
            'products_count': product_count,
            'timestamp': timezone.now().isoformat()
        })
        

class ProductViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت محصولات
    """
    queryset = Product.objects.filter(is_active=True)  # اضافه کردن queryset
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['name', 'description', 'short_description', 'sku', 'tags__name']
    ordering_fields = ['price', 'created_at', 'average_rating', 'name']
    ordering = ['-created_at']
    
    def get_serializer_class(self):
        if self.action == 'list':
            return ProductListSerializer
        return ProductDetailSerializer
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # فیلترهای اضافی
        category = self.request.query_params.get('category', None)
        if category:
            queryset = queryset.filter(categories__id=category)
        
        brand = self.request.query_params.get('brand', None)
        if brand:
            queryset = queryset.filter(brand__id=brand)
        
        min_price = self.request.query_params.get('min_price', None)
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        
        max_price = self.request.query_params.get('max_price', None)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        
        in_stock = self.request.query_params.get('in_stock', None)
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(
                Q(track_inventory=False) | 
                Q(inventory_quantity__gt=0)
            )
        
        featured = self.request.query_params.get('featured', None)
        if featured and featured.lower() == 'true':
            queryset = queryset.filter(is_featured=True)
        
        on_sale = self.request.query_params.get('on_sale', None)
        if on_sale and on_sale.lower() == 'true':
            queryset = queryset.filter(compare_at_price__gt=F('price'))
        
        is_nft = self.request.query_params.get('is_nft', None)
        if is_nft:
            queryset = queryset.filter(is_nft=(is_nft.lower() == 'true'))
        
        return queryset.distinct()
    
    @action(detail=True, methods=['GET'])
    def variants(self, request, pk=None):
        """
        دریافت واریانت‌های یک محصول
        """
        product = self.get_object()
        variants = product.variants.filter(is_active=True)
        serializer = ProductVariantSerializer(variants, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['GET'])
    def related(self, request, pk=None):
        """
        دریافت محصولات مرتبط
        """
        product = self.get_object()
        
        # پیدا کردن محصولات با دسته‌بندی مشترک
        related_products = Product.objects.filter(
            categories__in=product.categories.all(),
            is_active=True
        ).exclude(id=product.id).distinct()[:10]
        
        serializer = ProductListSerializer(related_products, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['POST'])
    def adjust_inventory(self, request, pk=None):
        """
        تنظیم موجودی محصول
        """
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can adjust inventory'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        product = self.get_object()
        quantity = request.data.get('quantity')
        change_type = request.data.get('change_type', 'adjustment')
        note = request.data.get('note', '')
        
        if quantity is None:
            return Response(
                {'error': 'Quantity is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
        except ValueError:
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ایجاد تاریخچه موجودی
        old_quantity = product.inventory_quantity
        new_quantity = max(0, old_quantity + quantity)
        
        InventoryHistory.objects.create(
            product=product,
            change_type=change_type,
            quantity_change=quantity,
            new_quantity=new_quantity,
            note=note,
            created_by=request.user
        )
        
        # به‌روزرسانی موجودی محصول
        product.inventory_quantity = new_quantity
        product.save()
        
        return Response({
            'message': 'Inventory adjusted successfully',
            'old_quantity': old_quantity,
            'new_quantity': new_quantity,
            'change': quantity
        })


class ProductVariantViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت واریانت‌های محصول
    """
    queryset = ProductVariant.objects.filter(is_active=True)  # اضافه کردن queryset
    serializer_class = ProductVariantSerializer
    permission_classes = [AllowAny]
    
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [AllowAny()]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # فیلتر بر اساس محصول
        product_id = self.request.query_params.get('product_id')
        if product_id:
            queryset = queryset.filter(product_id=product_id)
        
        # فیلتر بر اساس موجودی
        in_stock = self.request.query_params.get('in_stock')
        if in_stock and in_stock.lower() == 'true':
            queryset = queryset.filter(
                Q(track_inventory=False) | 
                Q(inventory_quantity__gt=0)
            )
        
        return queryset
    
    @action(detail=True, methods=['POST'])
    def adjust_inventory(self, request, pk=None):
        """
        تنظیم موجودی واریانت
        """
        if not request.user.is_staff:
            return Response(
                {'error': 'Only staff members can adjust inventory'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        variant = self.get_object()
        quantity = request.data.get('quantity')
        change_type = request.data.get('change_type', 'adjustment')
        note = request.data.get('note', '')
        
        if quantity is None:
            return Response(
                {'error': 'Quantity is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            quantity = int(quantity)
        except ValueError:
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ایجاد تاریخچه موجودی
        old_quantity = variant.inventory_quantity
        new_quantity = max(0, old_quantity + quantity)
        
        InventoryHistory.objects.create(
            product=variant.product,
            variant=variant,
            change_type=change_type,
            quantity_change=quantity,
            new_quantity=new_quantity,
            note=note,
            created_by=request.user
        )
        
        # به‌روزرسانی موجودی واریانت
        variant.inventory_quantity = new_quantity
        variant.save()
        
        return Response({
            'message': 'Inventory adjusted successfully',
            'variant': variant.name,
            'old_quantity': old_quantity,
            'new_quantity': new_quantity,
            'change': quantity
        })