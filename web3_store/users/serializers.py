from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from .models import User, Address, UserWallet, UserPreferences


class UserSerializer(serializers.ModelSerializer):
    """سریالایزر برای کاربران"""
    
    class Meta:
        model = User
        fields = [
            'id', 'email', 'username', 'first_name', 'last_name',
            'phone', 'web3_address', 'web3_address_verified',
            'is_active', 'is_staff', 'date_joined', 'last_login',
            'email_verified', 'phone_verified',
            'language', 'currency', 'theme', 'balance'
        ]
        read_only_fields = [
            'id', 'is_active', 'is_staff', 'date_joined', 'last_login',
            'email_verified', 'phone_verified', 'web3_address_verified',
            'balance'
        ]
        extra_kwargs = {
            'email': {'required': True},
            'username': {'required': True}
        }
    
    def validate_email(self, value):
        """اعتبارسنجی ایمیل"""
        if User.objects.filter(email=value).exists():
            if self.instance and self.instance.email == value:
                return value
            raise serializers.ValidationError("این ایمیل قبلاً ثبت شده است.")
        return value
    
    def validate_username(self, value):
        """اعتبارسنجی نام کاربری"""
        if User.objects.filter(username=value).exists():
            if self.instance and self.instance.username == value:
                return value
            raise serializers.ValidationError("این نام کاربری قبلاً انتخاب شده است.")
        return value


class UserRegisterSerializer(serializers.ModelSerializer):
    """سریالایزر برای ثبت‌نام کاربر"""
    password = serializers.CharField(
        write_only=True, 
        required=True, 
        validators=[validate_password],
        style={'input_type': 'password'}
    )
    password2 = serializers.CharField(
        write_only=True, 
        required=True,
        style={'input_type': 'password'}
    )
    
    class Meta:
        model = User
        fields = ['email', 'username', 'password', 'password2', 'first_name', 'last_name', 'phone']
        extra_kwargs = {
            'email': {'required': True},
            'username': {'required': True},
            'first_name': {'required': False},
            'last_name': {'required': False},
            'phone': {'required': False}
        }
    
    def validate(self, attrs):
        """اعتبارسنجی تطابق رمز عبور"""
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({"password2": "رمز عبور و تکرار آن یکسان نیستند."})
        return attrs
    
    def create(self, validated_data):
        """ایجاد کاربر جدید"""
        validated_data.pop('password2')
        user = User.objects.create_user(
            email=validated_data['email'],
            username=validated_data['username'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            phone=validated_data.get('phone', '')
        )
        return user


class UserLoginSerializer(serializers.Serializer):
    """سریالایزر برای ورود کاربر"""
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, required=True)


class AddressSerializer(serializers.ModelSerializer):
    """سریالایزر برای آدرس‌ها"""
    
    class Meta:
        model = Address
        fields = [
            'id', 'user', 'address_type', 'is_default',
            'first_name', 'last_name', 'company',
            'street_address_1', 'street_address_2',
            'city', 'state', 'postal_code', 'country',
            'phone', 'latitude', 'longitude',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['user', 'created_at', 'updated_at']
        extra_kwargs = {
            'address_type': {'required': True},
            'street_address_1': {'required': True},
            'city': {'required': True},
            'country': {'required': True},
            'postal_code': {'required': True}
        }
    
    def validate(self, attrs):
        """اعتبارسنجی آدرس"""
        if attrs.get('is_default'):
            # اگر این آدرس به عنوان پیش‌فرض علامت زده شده،
            # آدرس‌های پیش‌فرض قبلی را غیرفعال کنیم
            user = self.context['request'].user
            Address.objects.filter(user=user, is_default=True).update(is_default=False)
        return attrs


class UserWalletSerializer(serializers.ModelSerializer):
    """سریالایزر برای کیف پول‌های Web3"""
    
    class Meta:
        model = UserWallet
        fields = [
            'id', 'user', 'wallet_type', 'address', 'is_primary',
            'chain_id', 'network_name', 'tokens', 'nfts',
            'verified', 'verified_at', 'last_synced', 'created_at'
        ]
        read_only_fields = ['user', 'verified', 'verified_at', 'last_synced', 'created_at']
        extra_kwargs = {
            'wallet_type': {'required': True},
            'address': {'required': True},
            'chain_id': {'required': False, 'default': 1},
            'network_name': {'required': False, 'default': 'Ethereum Mainnet'}
        }
    
    def validate_address(self, value):
        """اعتبارسنجی آدرس کیف پول"""
        # بررسی فرمت آدرس کیف پول (ساده)
        if value and (not value.startswith('0x') or len(value) != 42):
            raise serializers.ValidationError("آدرس کیف پول نامعتبر است.")
        return value
    
    def validate(self, attrs):
        """اعتبارسنجی کیف پول"""
        if attrs.get('is_primary'):
            # اگر این کیف پول به عنوان اصلی علامت زده شده،
            # کیف پول‌های اصلی قبلی را غیرفعال کنیم
            user = self.context['request'].user
            UserWallet.objects.filter(user=user, is_primary=True).update(is_primary=False)
        return attrs


class UserPreferencesSerializer(serializers.ModelSerializer):
    """سریالایزر برای ترجیحات کاربر"""
    
    class Meta:
        model = UserPreferences
        fields = [
            'id', 'user',
            'email_notifications', 'push_notifications', 'sms_notifications',
            'notify_new_products', 'notify_price_drops',
            'notify_order_updates', 'notify_review_requests',
            'show_email', 'show_phone',
            'allow_targeted_ads', 'share_purchase_history',
            'products_per_page', 'show_out_of_stock',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['user', 'created_at', 'updated_at']
        extra_kwargs = {
            'email_notifications': {'required': False, 'default': True},
            'push_notifications': {'required': False, 'default': True},
            'sms_notifications': {'required': False, 'default': False},
            'products_per_page': {'required': False, 'default': 24},
            'show_out_of_stock': {'required': False, 'default': True}
        }


class ChangePasswordSerializer(serializers.Serializer):
    """سریالایزر برای تغییر رمز عبور"""
    old_password = serializers.CharField(write_only=True, required=True)
    new_password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    new_password2 = serializers.CharField(write_only=True, required=True)
    
    def validate_old_password(self, value):
        """اعتبارسنجی رمز عبور قدیمی"""
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("رمز عبور فعلی اشتباه است.")
        return value
    
    def validate(self, attrs):
        """اعتبارسنجی تطابق رمز عبور جدید"""
        if attrs['new_password'] != attrs['new_password2']:
            raise serializers.ValidationError({"new_password2": "رمز عبور جدید و تکرار آن یکسان نیستند."})
        return attrs


class PasswordResetSerializer(serializers.Serializer):
    """سریالایزر برای درخواست بازنشانی رمز عبور"""
    email = serializers.EmailField(required=True)


class PasswordResetConfirmSerializer(serializers.Serializer):
    """سریالایزر برای تأیید بازنشانی رمز عبور"""
    token = serializers.CharField(required=True)
    new_password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    new_password2 = serializers.CharField(write_only=True, required=True)
    
    def validate(self, attrs):
        """اعتبارسنجی تطابق رمز عبور جدید"""
        if attrs['new_password'] != attrs['new_password2']:
            raise serializers.ValidationError({"new_password2": "رمز عبور جدید و تکرار آن یکسان نیستند."})
        return attrs