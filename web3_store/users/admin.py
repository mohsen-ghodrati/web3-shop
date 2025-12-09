from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from .models import User, Address, UserWallet, UserPreferences


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0
    fields = [
        'address_type', 'is_default', 'first_name', 'last_name',
        'street_address_1', 'city', 'state', 'country', 'phone'
    ]
    readonly_fields = ['created_at', 'updated_at']


class UserWalletInline(admin.TabularInline):
    model = UserWallet
    extra = 0
    fields = ['wallet_type', 'address', 'is_primary', 'chain_id', 'verified']
    readonly_fields = ['last_synced', 'created_at']


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = [
        'email', 'username', 'first_name', 'last_name',
        'is_active', 'is_staff', 'web3_address_verified',
        'date_joined', 'admin_actions'
    ]
    list_filter = [
        'is_active', 'is_staff', 'is_superuser',
        'email_verified', 'web3_address_verified',
        'date_joined'
    ]
    search_fields = ['email', 'username', 'first_name', 'last_name', 'web3_address']
    readonly_fields = [
        'date_joined', 'last_login', 'updated_at',
        'last_login_ip', 'nonce'
    ]
    fieldsets = (
        ('اطلاعات پایه', {
            'fields': (
                'email', 'username', 'password',
                'first_name', 'last_name', 'phone'
            )
        }),
        ('وضعیت', {
            'fields': (
                'is_active', 'is_staff', 'is_superuser',
                'email_verified', 'phone_verified'
            )
        }),
        ('Web3', {
            'fields': (
                'web3_address', 'web3_address_verified', 'nonce'
            )
        }),
        ('ترجیحات', {
            'fields': (
                'language', 'currency', 'theme', 'balance'
            )
        }),
        ('دسترسی‌ها', {
            'fields': ('groups', 'user_permissions'),
            'classes': ('collapse',)
        }),
        ('زمان‌ها', {
            'fields': ('date_joined', 'last_login', 'updated_at', 'last_login_ip'),
            'classes': ('collapse',)
        }),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2'),
        }),
    )
    ordering = ['-date_joined']
    inlines = [AddressInline, UserWalletInline]
    
    def admin_actions(self, obj):
        return format_html(
            '<a href="/admin/users/user/{}/change/" class="button">ویرایش</a> '
            '<a href="/admin/users/user/{}/delete/" class="button">حذف</a>',
            obj.id, obj.id
        )
    admin_actions.short_description = 'عملیات'


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ['user', 'address_type', 'city', 'state', 'country', 'is_default']
    list_filter = ['address_type', 'country', 'state', 'city', 'is_default']
    search_fields = [
        'user__email', 'first_name', 'last_name',
        'street_address_1', 'city', 'postal_code'
    ]
    readonly_fields = ['created_at', 'updated_at']


@admin.register(UserWallet)
class UserWalletAdmin(admin.ModelAdmin):
    list_display = ['user', 'wallet_type', 'address_short', 'is_primary', 'verified']
    list_filter = ['wallet_type', 'is_primary', 'verified', 'chain_id']
    search_fields = ['user__email', 'address']
    readonly_fields = ['created_at', 'last_synced', 'verified_at']
    
    def address_short(self, obj):
        return f"{obj.address[:10]}...{obj.address[-8:]}" if obj.address else ""
    address_short.short_description = 'آدرس'


@admin.register(UserPreferences)
class UserPreferencesAdmin(admin.ModelAdmin):
    list_display = ['user', 'email_notifications', 'push_notifications', 'products_per_page']
    search_fields = ['user__email']
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False