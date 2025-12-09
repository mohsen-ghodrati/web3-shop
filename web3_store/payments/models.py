from django.db import models
from decimal import Decimal
import uuid


class Payment(models.Model):
    """
    مدل پرداخت با پشتیبانی از Web3 و ارزهای دیجیتال
    """
    PAYMENT_METHOD_CHOICES = [
        ('credit_card', 'Credit Card'),
        ('paypal', 'PayPal'),
        ('stripe', 'Stripe'),
        ('bank_transfer', 'Bank Transfer'),
        ('crypto', 'Cryptocurrency'),
        ('wallet', 'Wallet Balance'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('authorized', 'Authorized'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
        ('partially_refunded', 'Partially Refunded'),
        ('cancelled', 'Cancelled'),
    ]
    
    PAYMENT_PROVIDER_CHOICES = [
        ('stripe', 'Stripe'),
        ('paypal', 'PayPal'),
        ('coinbase', 'Coinbase Commerce'),
        ('metamask', 'MetaMask'),
        ('walletconnect', 'WalletConnect'),
        ('manual', 'Manual'),
    ]
    
    # اطلاعات پایه
    payment_id = models.CharField(max_length=100, unique=True, default=uuid.uuid4)
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='payments')
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, related_name='payments')
    
    # اطلاعات پرداخت
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='USD')
    method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    provider = models.CharField(max_length=20, choices=PAYMENT_PROVIDER_CHOICES)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    
    # اطلاعات Web3/Crypto
    crypto_amount = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    crypto_currency = models.CharField(max_length=10, blank=True)
    crypto_address = models.CharField(max_length=42, blank=True, null=True)
    transaction_hash = models.CharField(max_length=66, blank=True, null=True)
    block_number = models.BigIntegerField(null=True, blank=True)
    from_address = models.CharField(max_length=42, blank=True, null=True)
    to_address = models.CharField(max_length=42, blank=True, null=True)
    
    # اطلاعات کارت/حساب
    card_last4 = models.CharField(max_length=4, blank=True)
    card_brand = models.CharField(max_length=20, blank=True)
    payment_email = models.EmailField(blank=True)
    
    # اطلاعات تأیید
    is_verified = models.BooleanField(default=False)
    verification_attempts = models.IntegerField(default=0)
    
    # زمان‌ها
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    failed_at = models.DateTimeField(null=True, blank=True)
    
    # خطاها و توضیحات
    error_message = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment_id']),
            models.Index(fields=['order', 'status']),
            models.Index(fields=['transaction_hash']),
            models.Index(fields=['created_at']),
            models.Index(fields=['status', 'created_at']),
        ]
    
    def __str__(self):
        return f"Payment {self.payment_id} - {self.amount} {self.currency}"
    
    def mark_as_completed(self, transaction_hash=None, block_number=None):
        """علامت‌گذاری پرداخت به عنوان تکمیل شده"""
        self.status = 'completed'
        self.completed_at = models.DateTimeField(auto_now=True)
        self.is_verified = True
        
        if transaction_hash:
            self.transaction_hash = transaction_hash
        if block_number:
            self.block_number = block_number
        
        self.save()
        
        # به روزرسانی وضعیت سفارش
        self.order.payment_status = 'paid'
        self.order.paid_at = self.completed_at
        self.order.save()


class CryptoPaymentAddress(models.Model):
    """
    آدرس‌های رمزارز برای پرداخت
    """
    NETWORK_CHOICES = [
        ('ethereum', 'Ethereum'),
        ('polygon', 'Polygon'),
        ('binance', 'Binance Smart Chain'),
        ('arbitrum', 'Arbitrum'),
        ('optimism', 'Optimism'),
        ('solana', 'Solana'),
    ]
    
    currency = models.CharField(max_length=10)  # ETH, BTC, USDT, etc.
    network = models.CharField(max_length=20, choices=NETWORK_CHOICES, default='ethereum')
    address = models.CharField(max_length=42)
    private_key_encrypted = models.TextField()  # رمزگذاری شده
    
    # اطلاعات مرتبط
    order = models.ForeignKey('orders.Order', on_delete=models.SET_NULL, null=True, blank=True, related_name='crypto_addresses')
    user = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, blank=True)
    
    # وضعیت
    is_active = models.BooleanField(default=True)
    is_used = models.BooleanField(default=False)
    
    # مانده
    expected_amount = models.DecimalField(max_digits=20, decimal_places=8)
    received_amount = models.DecimalField(max_digits=20, decimal_places=8, default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        indexes = [
            models.Index(fields=['address']),
            models.Index(fields=['order']),
            models.Index(fields=['is_active', 'expires_at']),
        ]
    
    def __str__(self):
        return f"{self.currency} - {self.address}"
    
    @property
    def is_expired(self):
        """آیا آدرس منقضی شده است؟"""
        from django.utils import timezone
        return timezone.now() > self.expires_at
    
    @property
    def is_paid(self):
        """آیا پرداخت کامل دریافت شده است؟"""
        return self.received_amount >= self.expected_amount


class PaymentWebhook(models.Model):
    """
    وب‌هوک‌های دریافتی از سیستم‌های پرداخت
    """
    WEBHOOK_SOURCE_CHOICES = [
        ('stripe', 'Stripe'),
        ('paypal', 'PayPal'),
        ('coinbase', 'Coinbase'),
        ('web3', 'Web3 Listener'),
        ('manual', 'Manual'),
    ]
    
    source = models.CharField(max_length=20, choices=WEBHOOK_SOURCE_CHOICES)
    event_type = models.CharField(max_length=100)
    payload = models.JSONField()
    
    # وضعیت پردازش
    processed = models.BooleanField(default=False)
    processing_error = models.TextField(blank=True)
    
    # ارتباط با پرداخت
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='webhooks')
    
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['source', 'processed']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.source} - {self.event_type}"


class CurrencyRate(models.Model):
    """
    نرخ تبدیل ارزها
    """
    from_currency = models.CharField(max_length=10)
    to_currency = models.CharField(max_length=10)
    rate = models.DecimalField(max_digits=15, decimal_places=6)
    source = models.CharField(max_length=50)  # مانند 'coinbase', 'binance', 'manual'
    
    # زمان
    effective_from = models.DateTimeField()
    effective_to = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['from_currency', 'to_currency', 'effective_from']
        indexes = [
            models.Index(fields=['from_currency', 'to_currency']),
            models.Index(fields=['effective_from']),
        ]
    
    def __str__(self):
        return f"{self.from_currency}/{self.to_currency}: {self.rate}"
    
    @property
    def is_active(self):
        """آیا نرخ فعال است؟"""
        from django.utils import timezone
        now = timezone.now()
        
        if self.effective_to:
            return self.effective_from <= now <= self.effective_to
        return self.effective_from <= now