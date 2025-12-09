from django.contrib import admin
from django.utils.html import format_html
from .models import Order, OrderItem, OrderStatusHistory, Cart, CartItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['unit_price', 'total_price']
    fields = ['product', 'variant', 'quantity', 'unit_price', 'total_price']


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ['created_at', 'created_by']
    fields = ['old_status', 'new_status', 'note', 'created_by', 'created_at']
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'user_email', 'status', 'payment_status',
        'total', 'item_count', 'created_at', 'admin_actions'
    ]
    list_display_links = ['order_number']
    list_filter = [
        'status', 'payment_status', 'payment_method',
        'requires_shipping', 'is_digital', 'created_at'
    ]
    search_fields = [
        'order_number', 'user__email', 'customer_email',
        'transaction_hash', 'tracking_number'
    ]
    readonly_fields = [
        'order_number', 'created_at', 'updated_at',
        'paid_at', 'shipped_at', 'delivered_at',
        'cancelled_at', 'subtotal', 'total'
    ]
    fieldsets = (
        ('اطلاعات سفارش', {
            'fields': (
                'order_number', 'user', 'status', 'payment_status', 'payment_method'
            )
        }),
        ('مشتری', {
            'fields': (
                'customer_email', 'customer_phone', 'customer_note'
            )
        }),
        ('آدرس‌ها', {
            'fields': ('shipping_address', 'billing_address'),
            'classes': ('collapse',)
        }),
        ('حمل و نقل', {
            'fields': (
                'requires_shipping', 'shipping_method',
                'shipping_cost', 'tracking_number', 'tracking_url'
            ),
            'classes': ('collapse',)
        }),
        ('قیمت‌گذاری', {
            'fields': (
                'subtotal', 'tax_amount', 'tax_rate',
                'discount_amount', 'discount_code', 'total'
            )
        }),
        ('Web3 پرداخت', {
            'fields': (
                'crypto_payment_address', 'crypto_amount',
                'crypto_currency', 'transaction_hash'
            ),
            'classes': ('collapse',)
        }),
        ('زمان‌ها', {
            'fields': (
                'created_at', 'updated_at', 'paid_at',
                'shipped_at', 'delivered_at', 'cancelled_at'
            ),
            'classes': ('collapse',)
        }),
    )
    inlines = [OrderItemInline, OrderStatusHistoryInline]
    
    def user_email(self, obj):
        return obj.user.email if obj.user else obj.customer_email
    user_email.short_description = 'ایمیل کاربر'
    
    def item_count(self, obj):
        return obj.items.count()
    item_count.short_description = 'تعداد آیتم'
    
    def admin_actions(self, obj):
        return format_html(
            '<a href="/admin/orders/order/{}/change/" class="button">ویرایش</a> '
            '<a href="/admin/orders/order/{}/delete/" class="button">حذف</a>',
            obj.id, obj.id
        )
    admin_actions.short_description = 'عملیات'
    
    def save_model(self, request, obj, form, change):
        if change:
            # ذخیره تاریخچه تغییر وضعیت
            original_obj = Order.objects.get(pk=obj.pk)
            if original_obj.status != obj.status:
                OrderStatusHistory.objects.create(
                    order=obj,
                    old_status=original_obj.status,
                    new_status=obj.status,
                    created_by=request.user,
                    note=f"تغییر وضعیت توسط ادمین: {request.user.email}"
                )
        
        super().save_model(request, obj, form, change)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'item_count', 'subtotal', 'created_at', 'updated_at']
    search_fields = ['user__email', 'session_key']
    readonly_fields = ['created_at', 'updated_at']
    
    def item_count(self, obj):
        return obj.items.count()
    item_count.short_description = 'تعداد آیتم'
    
    def subtotal(self, obj):
        return sum(item.total_price for item in obj.items.all())
    subtotal.short_description = 'مجموع'


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['cart', 'product', 'variant', 'quantity', 'unit_price', 'total_price']
    list_filter = ['cart__user']
    search_fields = ['product__name', 'cart__user__email']


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['order', 'old_status', 'new_status', 'created_by', 'created_at']
    list_filter = ['old_status', 'new_status', 'created_at']
    search_fields = ['order__order_number', 'note']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False