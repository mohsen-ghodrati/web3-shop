from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
import uuid


class User(AbstractUser):
    """
    مدل کاربر سفارشی شده با قابلیت‌های Web3
    """
    # اطلاعات پایه
    email = models.EmailField(unique=True)
    phone_regex = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number must be entered in the format: '+999999999'"
    )
    phone = models.CharField(validators=[phone_regex], max_length=17, blank=True)
    
    # آدرس‌ها
    default_shipping_address = models.ForeignKey(
        'Address', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='default_shipping_users'
    )
    default_billing_address = models.ForeignKey(
        'Address', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='default_billing_users'
    )
    
    # تنظیمات
    email_verified = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)
    two_factor_enabled = models.BooleanField(default=False)
    
    # Web3 Fields
    web3_address = models.CharField(max_length=42, blank=True, null=True, unique=True)  # آدرس کیف پول
    web3_address_verified = models.BooleanField(default=False)
    nonce = models.CharField(max_length=100, default=uuid.uuid4)  # برای احراز هویت Web3
    
    # ترجیحات
    language = models.CharField(max_length=10, default='en')
    currency = models.CharField(max_length=10, default='USD')
    theme = models.CharField(max_length=20, default='light')
    
    # اطلاعات مالی
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # زمان‌ها
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # فیلدهای بازنشانی رمز عبور
    reset_token = models.CharField(max_length=100, blank=True, null=True)
    reset_token_expires = models.DateTimeField(null=True, blank=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']
    
    # حل conflict مربوط به related_name
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name='web3_store_users',
        related_query_name='user'
    )
    
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name='web3_store_users',
        related_query_name='user'
    )
    
    class Meta:
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['web3_address']),
            models.Index(fields=['date_joined']),
        ]
    
    def __str__(self):
        return self.email
    
    def generate_nonce(self):
        """تولید nonce جدید برای احراز هویت Web3"""
        self.nonce = uuid.uuid4().hex
        self.save()
        return self.nonce
    
    @property
    def display_name(self):
        """نام نمایشی کاربر"""
        return f"{self.first_name} {self.last_name}".strip() or self.username
    
class Address(models.Model):
    """
    آدرس‌های کاربر
    """
    ADDRESS_TYPE_CHOICES = [
        ('shipping', 'Shipping'),
        ('billing', 'Billing'),
        ('both', 'Both'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    address_type = models.CharField(max_length=10, choices=ADDRESS_TYPE_CHOICES, default='both')
    is_default = models.BooleanField(default=False)
    
    # اطلاعات آدرس
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    company = models.CharField(max_length=255, blank=True)
    street_address_1 = models.CharField(max_length=255)
    street_address_2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100)
    
    # اطلاعات تماس
    phone = models.CharField(max_length=17, blank=True)
    
    # موقعیت جغرافیایی
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Addresses"
        ordering = ['-is_default', '-created_at']
    
    def __str__(self):
        return f"{self.street_address_1}, {self.city}, {self.country}"


class UserWallet(models.Model):
    """
    کیف پول‌های Web3 کاربر
    """
    WALLET_TYPE_CHOICES = [
        ('metamask', 'MetaMask'),
        ('trustwallet', 'Trust Wallet'),
        ('coinbase', 'Coinbase Wallet'),
        ('phantom', 'Phantom'),
        ('other', 'Other'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wallets')
    wallet_type = models.CharField(max_length=20, choices=WALLET_TYPE_CHOICES)
    address = models.CharField(max_length=42, unique=True)  # آدرس کیف پول
    is_primary = models.BooleanField(default=False)
    
    # اطلاعات شبکه
    chain_id = models.IntegerField(default=1)  # Ethereum Mainnet by default
    network_name = models.CharField(max_length=50, default='Ethereum Mainnet')
    
    # توکن‌ها و NFTها
    tokens = models.JSONField(default=dict)  # ذخیره توکن‌ها و موجودی‌ها
    nfts = models.JSONField(default=dict)  # ذخیره NFTها
    
    verified = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    
    last_synced = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'address']
        indexes = [
            models.Index(fields=['address']),
            models.Index(fields=['user', 'is_primary']),
        ]
    
    def __str__(self):
        return f"{self.user.email} - {self.wallet_type} - {self.address[:10]}..."
    
    def save(self, *args, **kwargs):
        if self.is_primary:
            # فقط یک کیف پول اصلی می‌تواند وجود داشته باشد
            UserWallet.objects.filter(
                user=self.user, 
                is_primary=True
            ).update(is_primary=False)
        super().save(*args, **kwargs)


class UserPreferences(models.Model):
    """
    تنظیمات و ترجیحات کاربر
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences')
    
    # تنظیمات اعلانات
    email_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    
    # اعلانات خاص
    notify_new_products = models.BooleanField(default=True)
    notify_price_drops = models.BooleanField(default=True)
    notify_order_updates = models.BooleanField(default=True)
    notify_review_requests = models.BooleanField(default=True)
    
    # حریم خصوصی
    show_email = models.BooleanField(default=False)
    show_phone = models.BooleanField(default=False)
    allow_targeted_ads = models.BooleanField(default=True)
    share_purchase_history = models.BooleanField(default=False)
    
    # تنظیمات نمایش
    products_per_page = models.IntegerField(default=24)
    show_out_of_stock = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Preferences for {self.user.email}"