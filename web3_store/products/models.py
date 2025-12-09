from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from mptt.models import MPTTModel, TreeForeignKey
from django.utils.text import slugify
from django.contrib.auth.models import User
import uuid
from django.conf import settings

class Category(MPTTModel):
    """
    دسته‌بندی محصولات با قابلیت درختی (MPTT)
    """
    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    parent = TreeForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class MPTTMeta:
        order_insertion_by = ['name']
    
    class Meta:
        verbose_name_plural = "Categories"
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['is_active']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    
    def get_all_descendants(self):
        """تمام زیردسته‌های این دسته‌بندی را برمی‌گرداند"""
        return self.get_descendants(include_self=True)
    
    def get_active_products_count(self):
        """تعداد محصولات فعال در این دسته‌بندی"""
        return self.products.filter(is_active=True).count()


class Brand(models.Model):
    """
    مدل برند محصولات
    """
    name = models.CharField(max_length=255, unique=True)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to='brands/', blank=True, null=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['slug']),
        ]
    
    def __str__(self):
        return self.name


class Product(models.Model):
    """
    مدل اصلی محصول با ویژگی‌های پیشرفته
    """
    # اطلاعات پایه
    sku = models.CharField(max_length=100, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=500)
    slug = models.SlugField(max_length=500, unique=True, blank=True)
    description = models.TextField()
    short_description = models.CharField(max_length=300, blank=True)
    
    # دسته‌بندی و برند
    categories = models.ManyToManyField(Category, related_name='products')
    brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, related_name='products')
    
    # قیمت و مالیات
    price = models.DecimalField(max_digits=12, decimal_places=2)
    compare_at_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    
    # موجودی
    inventory_quantity = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=5)
    track_inventory = models.BooleanField(default=True)
    allow_backorder = models.BooleanField(default=False)
    
    # وضعیت
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_digital = models.BooleanField(default=False)  # محصول دیجیتال
    requires_shipping = models.BooleanField(default=True)
    
    # وزن و ابعاد
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    height = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    width = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    length = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # SEO
    meta_title = models.CharField(max_length=255, blank=True)
    meta_description = models.TextField(blank=True)
    meta_keywords = models.TextField(blank=True)
    
    # زمان‌ها
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
    
    # Web3 Fields
    nft_address = models.CharField(max_length=42, blank=True, null=True)  # آدرس قرارداد NFT
    token_id = models.BigIntegerField(null=True, blank=True)  # Token ID برای NFT
    is_nft = models.BooleanField(default=False)  # آیا محصول NFT است؟
    blockchain = models.CharField(max_length=50, default='ethereum')  # بلاکچین
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['sku']),
            models.Index(fields=['slug']),
            models.Index(fields=['is_active']),
            models.Index(fields=['is_featured']),
            models.Index(fields=['price']),
            models.Index(fields=['created_at']),
            models.Index(fields=['inventory_quantity']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    
    @property
    def discount_percentage(self):
        """درصد تخفیف محصول"""
        if self.compare_at_price and self.compare_at_price > self.price:
            return round(((self.compare_at_price - self.price) / self.compare_at_price) * 100, 2)
        return 0
    
    @property
    def is_in_stock(self):
        """آیا محصول موجود است؟"""
        if not self.track_inventory:
            return True
        return self.inventory_quantity > 0
    
    @property
    def is_low_stock(self):
        """آیا موجودی محصول کم است؟"""
        if not self.track_inventory:
            return False
        return 0 < self.inventory_quantity <= self.low_stock_threshold
    
    @property
    def average_rating(self):
        """میانگین امتیاز محصول"""
        reviews = self.reviews.filter(is_approved=True)
        if reviews.exists():
            return reviews.aggregate(models.Avg('rating'))['rating__avg']
        return 0
    
    @property
    def total_reviews(self):
        """تعداد کل نظرات"""
        return self.reviews.filter(is_approved=True).count()


class ProductImage(models.Model):
    """
    تصاویر محصول
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/')
    alt_text = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['order', '-is_primary', 'created_at']
    
    def save(self, *args, **kwargs):
        if self.is_primary:
            # فقط یک تصویر اصلی می‌تواند وجود داشته باشد
            ProductImage.objects.filter(
                product=self.product, 
                is_primary=True
            ).update(is_primary=False)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Image for {self.product.name}"


class ProductVariant(models.Model):
    """
    مدل برای انواع مختلف یک محصول (مانند سایز، رنگ، مدل)
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    sku = models.CharField(max_length=100, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=255)
    
    # قیمت مخصوص واریانت (اختیاری)
    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    compare_at_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    
    # موجودی مخصوص واریانت
    inventory_quantity = models.IntegerField(default=0)
    track_inventory = models.BooleanField(default=True)
    
    # ویژگی‌های فیزیکی
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    
    # Web3 Fields برای واریانت
    nft_address = models.CharField(max_length=42, blank=True, null=True)
    token_id = models.BigIntegerField(null=True, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['sku']),
            models.Index(fields=['is_active']),
        ]
    
    def __str__(self):
        return f"{self.product.name} - {self.name}"
    
    @property
    def final_price(self):
        """قیمت نهایی واریانت"""
        return self.price if self.price else self.product.price
    
    @property
    def is_in_stock(self):
        """آیا واریانت موجود است؟"""
        if not self.track_inventory:
            return True
        return self.inventory_quantity > 0


class VariantAttribute(models.Model):
    """
    ویژگی‌های واریانت (مانند رنگ، سایز، مواد)
    """
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name='attributes')
    name = models.CharField(max_length=100)  # مانند 'color', 'size', 'material'
    value = models.CharField(max_length=255)  # مانند 'red', 'XL', 'cotton'
    
    class Meta:
        unique_together = ['variant', 'name']
    
    def __str__(self):
        return f"{self.name}: {self.value}"


class ProductAttribute(models.Model):
    """
    ویژگی‌های فنی محصول (مانند مشخصات فنی لپ‌تاپ)
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='attributes')
    name = models.CharField(max_length=255)
    value = models.CharField(max_length=500)
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order', 'name']
    
    def __str__(self):
        return f"{self.name}: {self.value}"


class ProductTag(models.Model):
    """
    تگ‌های محصول برای جستجوی بهتر
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='tags')
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, blank=True)
    
    class Meta:
        unique_together = ['product', 'name']
        indexes = [
            models.Index(fields=['slug']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name


class InventoryHistory(models.Model):
    INVENTORY_CHOICES = [
        ('purchase', 'Purchase'),
        ('sale', 'Sale'),
        ('return', 'Return'),
        ('adjustment', 'Adjustment'),
        ('damaged', 'Damaged'),
    ]
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='inventory_history')
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True)
    change_type = models.CharField(max_length=20, choices=INVENTORY_CHOICES)
    quantity_change = models.IntegerField()  # مثبت برای اضافه شدن، منفی برای کم شدن
    new_quantity = models.IntegerField()
    note = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,  # تغییر این خط
        on_delete=models.SET_NULL, 
        null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Inventory Histories"
    
    def __str__(self):
        return f"{self.product.name} - {self.change_type} - {self.quantity_change}"