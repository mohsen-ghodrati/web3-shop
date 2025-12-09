from django.contrib import admin
from django.utils.html import format_html
from mptt.admin import MPTTModelAdmin, DraggableMPTTAdmin
from .models import (
    Category, Brand, Product, ProductImage, ProductVariant,
    VariantAttribute, ProductAttribute, ProductTag, InventoryHistory
)


class InventoryHistoryInline(admin.TabularInline):
    model = InventoryHistory
    extra = 0
    readonly_fields = ['created_at', 'created_by']
    fields = ['change_type', 'quantity_change', 'new_quantity', 'note', 'created_by', 'created_at']

    def has_add_permission(self, request, obj=None):
        return False


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ['image', 'alt_text', 'is_primary', 'order']
    readonly_fields = ['created_at']


class VariantAttributeInline(admin.TabularInline):
    model = VariantAttribute
    extra = 1
    fields = ['name', 'value']


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    fields = ['sku', 'name', 'price', 'compare_at_price', 'inventory_quantity', 'is_active']
    readonly_fields = ['sku']
    show_change_link = True  # اضافه کردن لینک برای ویرایش جداگانه


class ProductAttributeInline(admin.TabularInline):
    model = ProductAttribute
    extra = 1
    fields = ['name', 'value', 'order']


class ProductTagInline(admin.TabularInline):
    model = ProductTag
    extra = 1
    fields = ['name']


@admin.register(Category)
class CategoryAdmin(DraggableMPTTAdmin):
    list_display = ['tree_actions', 'indented_title', 'product_count', 'is_active']
    list_display_links = ['indented_title']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    prepopulated_fields = {'slug': ['name']}
    fieldsets = (
        ('اطلاعات پایه', {
            'fields': ('name', 'slug', 'description', 'image', 'parent')
        }),
        ('تنظیمات', {
            'fields': ('is_active',)
        }),
    )
    
    def product_count(self, obj):
        return obj.get_active_products_count()
    product_count.short_description = 'تعداد محصولات'


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name', 'website', 'is_active', 'product_count']
    list_filter = ['is_active']
    search_fields = ['name', 'description']
    prepopulated_fields = {'slug': ['name']}
    
    def product_count(self, obj):
        return obj.products.filter(is_active=True).count()
    product_count.short_description = 'تعداد محصولات'


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ['sku', 'product', 'name', 'price', 'inventory_quantity', 'is_active']
    list_filter = ['is_active', 'product']
    search_fields = ['sku', 'name', 'product__name']
    inlines = [VariantAttributeInline]
    fieldsets = (
        ('اطلاعات پایه', {
            'fields': ('product', 'sku', 'name', 'is_active')
        }),
        ('قیمت و موجودی', {
            'fields': ('price', 'compare_at_price', 'inventory_quantity', 'track_inventory')
        }),
        ('ویژگی‌های فیزیکی', {
            'fields': ('weight',),
            'classes': ('collapse',)
        }),
        ('Web3', {
            'fields': ('nft_address', 'token_id'),
            'classes': ('collapse',)
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        if obj:  # اگر شیء از قبل وجود دارد
            return ['sku']
        return []


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'sku', 'name', 'price', 'inventory_quantity', 'is_active',
        'is_featured', 'created_at', 'admin_actions'
    ]
    list_display_links = ['sku', 'name']
    list_filter = [
        'is_active', 'is_featured', 'is_digital', 'requires_shipping',
        'brand', 'categories', 'created_at'
    ]
    search_fields = ['sku', 'name', 'description', 'short_description']
    readonly_fields = [
        'sku', 'created_at', 'updated_at', 'published_at',
        'discount_percentage', 'is_in_stock', 'is_low_stock',
        'average_rating', 'total_reviews'
    ]
    prepopulated_fields = {'slug': ['name']}
    inlines = [
        ProductImageInline,
        ProductVariantInline,
        ProductAttributeInline,
        ProductTagInline,
        InventoryHistoryInline
    ]
    fieldsets = (
        ('اطلاعات پایه', {
            'fields': (
                'sku', 'name', 'slug', 'description', 'short_description',
                'categories', 'brand'
            )
        }),
        ('قیمت و موجودی', {
            'fields': (
                'price', 'compare_at_price', 'cost_price', 'tax_rate',
                'inventory_quantity', 'low_stock_threshold',
                'track_inventory', 'allow_backorder',
                'discount_percentage', 'is_in_stock', 'is_low_stock'
            )
        }),
        ('وضعیت', {
            'fields': (
                'is_active', 'is_featured', 'is_digital', 'requires_shipping'
            )
        }),
        ('وزن و ابعاد', {
            'fields': ('weight', 'height', 'width', 'length'),
            'classes': ('collapse',)
        }),
        ('Web3', {
            'fields': (
                'is_nft', 'nft_address', 'token_id', 'blockchain'
            ),
            'classes': ('collapse',)
        }),
        ('SEO', {
            'fields': ('meta_title', 'meta_description', 'meta_keywords'),
            'classes': ('collapse',)
        }),
        ('امتیاز و نظرات', {
            'fields': ('average_rating', 'total_reviews'),
            'classes': ('collapse',)
        }),
        ('زمان‌ها', {
            'fields': ('created_at', 'updated_at', 'published_at'),
            'classes': ('collapse',)
        }),
    )
    
    def admin_actions(self, obj):
        return format_html(
            '<a href="/admin/products/product/{}/change/" class="button">ویرایش</a> '
            '<a href="/admin/products/product/{}/delete/" class="button">حذف</a>',
            obj.id, obj.id
        )
    admin_actions.short_description = 'عملیات'
    
    def save_model(self, request, obj, form, change):
        if not obj.pk:  # اگر محصول جدید است
            # SKU به طور خودکار ایجاد می‌شود، پس نیاز به مقداردهی نیست
            pass
        super().save_model(request, obj, form, change)


@admin.register(VariantAttribute)
class VariantAttributeAdmin(admin.ModelAdmin):
    list_display = ['variant', 'name', 'value']
    list_filter = ['name', 'variant__product']
    search_fields = ['name', 'value', 'variant__name']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('variant', 'variant__product')


@admin.register(InventoryHistory)
class InventoryHistoryAdmin(admin.ModelAdmin):
    list_display = ['product', 'variant_info', 'change_type', 'quantity_change', 'new_quantity', 'created_by', 'created_at']
    list_filter = ['change_type', 'created_at']
    search_fields = ['product__name', 'note', 'variant__name']
    readonly_fields = ['created_at']
    
    def variant_info(self, obj):
        if obj.variant:
            return obj.variant.name
        return "-"
    variant_info.short_description = 'واریانت'
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product', 'variant', 'created_by')


@admin.register(ProductAttribute)
class ProductAttributeAdmin(admin.ModelAdmin):
    list_display = ['product', 'name', 'value', 'order']
    list_filter = ['name', 'product']
    search_fields = ['name', 'value', 'product__name']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product')


@admin.register(ProductTag)
class ProductTagAdmin(admin.ModelAdmin):
    list_display = ['product', 'name', 'slug']
    list_filter = ['product']
    search_fields = ['name', 'product__name']
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'image_tag', 'alt_text', 'is_primary', 'order', 'created_at']
    list_filter = ['is_primary', 'created_at']
    search_fields = ['product__name', 'alt_text']
    readonly_fields = ['created_at', 'image_tag']
    
    def image_tag(self, obj):
        if obj.image:
            return format_html(f'<img src="{obj.image.url}" width="50" height="50" />')
        return "-"
    image_tag.short_description = 'تصویر'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product')