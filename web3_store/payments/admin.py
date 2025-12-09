from django.contrib import admin
from django.utils.html import format_html
from .models import Payment, CryptoPaymentAddress, PaymentWebhook, CurrencyRate


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'payment_id', 'order', 'amount', 'currency',
        'status', 'method', 'is_verified', 'created_at'
    ]
    list_filter = [
        'status', 'method', 'provider', 'is_verified',
        'currency', 'created_at'
    ]
    search_fields = [
        'payment_id', 'order__order_number',
        'transaction_hash', 'payment_email'
    ]
    readonly_fields = [
        'payment_id', 'created_at', 'updated_at',
        'completed_at', 'failed_at', 'verification_attempts'
    ]
    fieldsets = (
        ('اطلاعات پرداخت', {
            'fields': (
                'payment_id', 'order', 'user', 'amount', 'currency',
                'method', 'provider', 'status'
            )
        }),
        ('اطلاعات Web3', {
            'fields': (
                'crypto_amount', 'crypto_currency', 'crypto_address',
                'transaction_hash', 'block_number',
                'from_address', 'to_address'
            ),
            'classes': ('collapse',)
        }),
        ('اطلاعات کارت/حساب', {
            'fields': ('card_last4', 'card_brand', 'payment_email'),
            'classes': ('collapse',)
        }),
        ('تأیید', {
            'fields': ('is_verified', 'verification_attempts'),
            'classes': ('collapse',)
        }),
        ('زمان‌ها', {
            'fields': ('created_at', 'updated_at', 'completed_at', 'failed_at'),
            'classes': ('collapse',)
        }),
        ('خطاها و توضیحات', {
            'fields': ('error_message', 'notes'),
            'classes': ('collapse',)
        }),
    )
    
    def transaction_hash_short(self, obj):
        if obj.transaction_hash:
            return f"{obj.transaction_hash[:10]}...{obj.transaction_hash[-8:]}"
        return ""
    transaction_hash_short.short_description = 'Transaction Hash'


@admin.register(CryptoPaymentAddress)
class CryptoPaymentAddressAdmin(admin.ModelAdmin):
    list_display = [
        'address_short', 'currency', 'network', 'expected_amount',
        'received_amount', 'is_paid', 'is_expired', 'created_at'
    ]
    list_filter = ['currency', 'network', 'is_active', 'is_used', 'created_at']
    search_fields = ['address', 'order__order_number', 'user__email']
    readonly_fields = [
        'created_at', 'expires_at', 'received_amount',
        'is_used', 'is_paid', 'is_expired'
    ]
    
    def address_short(self, obj):
        return f"{obj.address[:10]}...{obj.address[-8:]}"
    address_short.short_description = 'آدرس'
    
    def is_paid(self, obj):
        return obj.is_paid
    is_paid.boolean = True
    is_paid.short_description = 'پرداخت شده'
    
    def is_expired(self, obj):
        return obj.is_expired
    is_expired.boolean = True
    is_expired.short_description = 'منقضی شده'


@admin.register(PaymentWebhook)
class PaymentWebhookAdmin(admin.ModelAdmin):
    list_display = ['id', 'source', 'event_type', 'processed', 'created_at']
    list_filter = ['source', 'processed', 'event_type', 'created_at']
    search_fields = ['payload', 'processing_error']
    readonly_fields = ['created_at', 'processed_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(CurrencyRate)
class CurrencyRateAdmin(admin.ModelAdmin):
    list_display = ['from_currency', 'to_currency', 'rate', 'source', 'is_active', 'effective_from']
    list_filter = ['from_currency', 'to_currency', 'source', 'effective_from']
    search_fields = ['from_currency', 'to_currency']
    readonly_fields = ['created_at']