from django.contrib import admin
from .models import PageView, ProductView, UserActivity, SalesAnalytics, SearchAnalytics


@admin.register(PageView)
class PageViewAdmin(admin.ModelAdmin):
    list_display = ['path', 'user', 'country', 'city', 'created_at']
    list_filter = ['device_type', 'country', 'city', 'created_at']
    search_fields = ['path', 'user__email', 'session_id']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ProductView)
class ProductViewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'duration', 'source', 'created_at']
    list_filter = ['source', 'created_at']
    search_fields = ['product__name', 'user__email', 'session_id']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(UserActivity)
class UserActivityAdmin(admin.ModelAdmin):
    list_display = ['user', 'activity_type', 'ip_address', 'created_at']
    list_filter = ['activity_type', 'created_at']
    search_fields = ['user__email', 'metadata']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SalesAnalytics)
class SalesAnalyticsAdmin(admin.ModelAdmin):
    list_display = [
        'period', 'period_start', 'period_end',
        'total_orders', 'total_revenue', 'average_order_value'
    ]
    list_filter = ['period', 'period_start']
    search_fields = ['period', 'period_start']
    readonly_fields = [
        'created_at', 'updated_at',
        'total_orders', 'total_revenue', 'total_items_sold',
        'average_order_value', 'total_discounts', 'total_tax',
        'total_shipping', 'new_customers', 'returning_customers',
        'total_customers', 'crypto_orders', 'crypto_revenue',
        'nft_sales', 'top_products', 'top_categories'
    ]
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SearchAnalytics)
class SearchAnalyticsAdmin(admin.ModelAdmin):
    list_display = ['query', 'results_count', 'user', 'conversion', 'created_at']
    list_filter = ['conversion', 'created_at']
    search_fields = ['query', 'user__email']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False