from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
import uuid


class Order(models.Model):
    """
    مدل سفارش با قابلیت‌های پیشرفته
    """
    ORDER_STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
        ('failed', 'Failed'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('authorized', 'Authorized'),
        ('paid', 'Paid'),
        ('partially_paid', 'Partially Paid'),
        ('refunded', 'Refunded'),
        ('cancelled', 'Cancelled'),
        ('failed', 'Failed'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('credit_card', 'Credit Card'),
        ('paypal', 'PayPal'),
        ('bank_transfer', 'Bank Transfer'),
        ('crypto', 'Cryptocurrency'),
        ('wallet', 'Wallet Balance'),
        ('cash_on_delivery', 'Cash on Delivery'),
    ]
    
    # اطلاعات پایه
    order_number = models.CharField(max_length=50, unique=True, default=uuid.uuid4)
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, related_name='orders')
    
    # وضعیت‌ها
    status = models.CharField(max_length=20, choices=ORDER_STATUS_CHOICES, default='pending')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    
    # آدرس‌ها
    shipping_address = models.ForeignKey(
        'users.Address', 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='shipping_orders'
    )
    billing_address = models.ForeignKey(
        'users.Address', 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='billing_orders'
    )
    
    # اطلاعات حمل و نقل
    shipping_method = models.CharField(max_length=100, blank=True)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tracking_number = models.CharField(max_length=100, blank=True)
    tracking_url = models.URLField(blank=True)
    
    # مالیات
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    
    # تخفیف
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_code = models.CharField(max_length=50, blank=True)
    
    # قیمت‌ها
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Web3 Payment
    crypto_payment_address = models.CharField(max_length=42, blank=True, null=True)
    crypto_amount = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    crypto_currency = models.CharField(max_length=10, default='ETH')
    transaction_hash = models.CharField(max_length=66, blank=True, null=True)
    
    # اطلاعات مشتری
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=20, blank=True)
    customer_note = models.TextField(blank=True)
    
    # مدیریت
    requires_shipping = models.BooleanField(default=True)
    is_digital = models.BooleanField(default=False)
    
    # زمان‌ها
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order_number']),
            models.Index(fields=['status']),
            models.Index(fields=['payment_status']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['created_at']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = str(uuid.uuid4())[:8].upper()
        
        # محاسبه خودکار total
        self.subtotal = sum(item.total_price for item in self.items.all())
        self.total = self.subtotal + self.shipping_cost + self.tax_amount - self.discount_amount
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Order #{self.order_number}"
    
    @property
    def item_count(self):
        """تعداد آیتم‌های سفارش"""
        return self.items.count()
    
    @property
    def can_cancel(self):
        """آیا سفارش قابل لغو است؟"""
        cancellable_statuses = ['pending', 'confirmed', 'processing']
        return self.status in cancellable_statuses
    
    @property
    def can_return(self):
        """آیا سفارش قابل برگشت است؟"""
        return self.status == 'delivered'


class OrderItem(models.Model):
    """
    آیتم‌های سفارش
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('products.Product', on_delete=models.PROTECT, related_name='order_items')
    variant = models.ForeignKey('products.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)
    
    # اطلاعات محصول
    product_name = models.CharField(max_length=500)  # ذخیره نام در زمان سفارش
    variant_name = models.CharField(max_length=255, blank=True)  # ذخیره نام واریانت
    
    # قیمت‌ها
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    compare_at_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    
    # مقدار
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    
    # Web3 Fields
    is_nft = models.BooleanField(default=False)
    nft_address = models.CharField(max_length=42, blank=True, null=True)
    token_id = models.BigIntegerField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
    
    def save(self, *args, **kwargs):
        # ذخیره اطلاعات محصول در زمان ایجاد
        if not self.product_name:
            self.product_name = self.product.name
        
        if self.variant and not self.variant_name:
            self.variant_name = self.variant.name
        
        if not self.unit_price:
            if self.variant and self.variant.final_price:
                self.unit_price = self.variant.final_price
            else:
                self.unit_price = self.product.price
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.product_name} x {self.quantity}"
    
    @property
    def total_price(self):
        """قیمت کل برای این آیتم"""
        return self.unit_price * self.quantity
    
    @property
    def tax_amount(self):
        """مقدار مالیات برای این آیتم"""
        return (self.unit_price * self.tax_rate / 100) * self.quantity


class OrderStatusHistory(models.Model):
    """
    تاریخچه تغییرات وضعیت سفارش
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    note = models.TextField(blank=True)
    created_by = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Order Status Histories"
    
    def __str__(self):
        return f"Order #{self.order.order_number}: {self.old_status} -> {self.new_status}"


class Cart(models.Model):
    """
    سبد خرید کاربر
    """
    user = models.OneToOneField('users.User', on_delete=models.CASCADE, related_name='cart')
    session_key = models.CharField(max_length=100, blank=True)  # برای کاربران مهمان
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['session_key']),
        ]
    
    def __str__(self):
        return f"Cart for {self.user.email if self.user else 'Guest'}"
    
    @property
    def item_count(self):
        """تعداد آیتم‌های سبد خرید"""
        return self.items.count()
    
    @property
    def subtotal(self):
        """مجموع قیمت آیتم‌های سبد خرید"""
        return sum(item.total_price for item in self.items.all())


class CartItem(models.Model):
    """
    آیتم‌های سبد خرید
    """
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, related_name='cart_items')
    variant = models.ForeignKey('products.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    added_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['cart', 'product', 'variant']
        ordering = ['-added_at']
    
    def __str__(self):
        return f"{self.product.name} x {self.quantity}"
    
    @property
    def unit_price(self):
        """قیمت واحد بر اساس محصول یا واریانت"""
        if self.variant and self.variant.final_price:
            return self.variant.final_price
        return self.product.price
    
    @property
    def total_price(self):
        """قیمت کل این آیتم"""
        return self.unit_price * self.quantity
    
    @property
    def is_available(self):
        """آیا محصول موجود است؟"""
        if self.variant:
            return self.variant.is_in_stock
        return self.product.is_in_stock