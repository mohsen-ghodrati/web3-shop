from django.db import models
from django.contrib.postgres.fields import ArrayField


class PageView(models.Model):
    """
    ثبت بازدید صفحات
    """
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True)
    session_id = models.CharField(max_length=100)
    
    # اطلاعات صفحه
    path = models.CharField(max_length=500)
    query_params = models.JSONField(default=dict, blank=True)
    referrer = models.CharField(max_length=500, blank=True)
    
    # اطلاعات دستگاه
    user_agent = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    device_type = models.CharField(max_length=50, blank=True)
    browser = models.CharField(max_length=100, blank=True)
    os = models.CharField(max_length=100, blank=True)
    
    # اطلاعات جغرافیایی
    country = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['path', 'created_at']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['session_id']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"PageView: {self.path} at {self.created_at}"


class ProductView(models.Model):
    """
    ثبت بازدید محصولات
    """
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, related_name='views')
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True)
    session_id = models.CharField(max_length=100)
    
    # اطلاعات بازدید
    duration = models.IntegerField(default=0)  # مدت زمان در ثانیه
    scroll_depth = models.IntegerField(default=0)  # درصد اسکرول
    
    # منابع
    source = models.CharField(max_length=100, blank=True)  # جستجو، دسته‌بندی، تبلیغات
    campaign = models.CharField(max_length=100, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['product', 'created_at']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"ProductView: {self.product.name} by {self.user.email if self.user else 'Anonymous'}"


class UserActivity(models.Model):
    """
    فعالیت‌های کاربران
    """
    ACTIVITY_TYPE_CHOICES = [
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('product_view', 'Product View'),
        ('add_to_cart', 'Add to Cart'),
        ('remove_from_cart', 'Remove from Cart'),
        ('wishlist_add', 'Add to Wishlist'),
        ('wishlist_remove', 'Remove from Wishlist'),
        ('search', 'Search'),
        ('filter', 'Filter'),
        ('sort', 'Sort'),
        ('checkout_start', 'Checkout Start'),
        ('checkout_complete', 'Checkout Complete'),
        ('review_submit', 'Review Submit'),
        ('address_add', 'Address Add'),
        ('address_update', 'Address Update'),
        ('profile_update', 'Profile Update'),
        ('wallet_connect', 'Wallet Connect'),
        ('wallet_disconnect', 'Wallet Disconnect'),
    ]
    
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='activities')
    activity_type = models.CharField(max_length=50, choices=ACTIVITY_TYPE_CHOICES)
    
    # اطلاعات فعالیت
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'activity_type', 'created_at']),
            models.Index(fields=['activity_type', 'created_at']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.user.email} - {self.activity_type} at {self.created_at}"


class SalesAnalytics(models.Model):
    """
    آمار فروش
    """
    PERIOD_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
    ]
    
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES)
    period_start = models.DateField()
    period_end = models.DateField()
    
    # آمار فروش
    total_orders = models.IntegerField(default=0)
    total_revenue = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    total_items_sold = models.IntegerField(default=0)
    
    # آمار مالی
    average_order_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_discounts = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_tax = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_shipping = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    # آمار کاربران
    new_customers = models.IntegerField(default=0)
    returning_customers = models.IntegerField(default=0)
    total_customers = models.IntegerField(default=0)
    
    # آمار Web3
    crypto_orders = models.IntegerField(default=0)
    crypto_revenue = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    nft_sales = models.IntegerField(default=0)
    
    # محصولات پرفروش
    top_products = models.JSONField(default=list, blank=True)
    top_categories = models.JSONField(default=list, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['period', 'period_start']
        indexes = [
            models.Index(fields=['period', 'period_start']),
            models.Index(fields=['period_start']),
        ]
    
    def __str__(self):
        return f"Sales Analytics: {self.period} from {self.period_start} to {self.period_end}"


class SearchAnalytics(models.Model):
    """
    آمار جستجو
    """
    query = models.CharField(max_length=500)
    results_count = models.IntegerField(default=0)
    
    # اطلاعات کاربر
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True)
    session_id = models.CharField(max_length=100, blank=True)
    
    # فیلترها
    filters_applied = models.JSONField(default=dict, blank=True)
    sort_by = models.CharField(max_length=50, blank=True)
    
    # نتیجه
    clicked_result = models.ForeignKey('products.Product', on_delete=models.SET_NULL, null=True, blank=True)
    conversion = models.BooleanField(default=False)  # آیا به خرید منجر شد؟
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['query', 'created_at']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Search: '{self.query}' at {self.created_at}"