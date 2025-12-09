from rest_framework import serializers
from django.core.validators import MinValueValidator
from .models import Payment, CryptoPaymentAddress, PaymentWebhook, CurrencyRate


class PaymentSerializer(serializers.ModelSerializer):
    order = serializers.StringRelatedField()
    user = serializers.StringRelatedField()
    
    class Meta:
        model = Payment
        fields = [
            'id', 'payment_id', 'order', 'user', 'amount', 'currency',
            'method', 'provider', 'status', 'crypto_amount', 'crypto_currency',
            'crypto_address', 'transaction_hash', 'block_number',
            'from_address', 'to_address', 'card_last4', 'card_brand',
            'payment_email', 'is_verified', 'error_message', 'notes',
            'created_at', 'updated_at', 'completed_at', 'failed_at'
        ]
        read_only_fields = [
            'payment_id', 'created_at', 'updated_at', 'completed_at',
            'failed_at', 'is_verified'
        ]
        extra_kwargs = {
            'amount': {'required': True},
            'currency': {'required': True, 'default': 'USD'},
            'method': {'required': True},
            'status': {'required': True, 'default': 'pending'}
        }


class CreatePaymentSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(required=True)
    payment_method = serializers.CharField(required=True)
    provider = serializers.CharField(required=False)


class CreateCryptoPaymentSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(required=True)
    crypto_currency = serializers.CharField(required=True)
    network = serializers.CharField(required=True)


class CryptoPaymentAddressSerializer(serializers.ModelSerializer):
    order = serializers.StringRelatedField()
    user = serializers.StringRelatedField()
    is_expired = serializers.BooleanField(read_only=True)
    is_paid = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = CryptoPaymentAddress
        fields = [
            'id', 'currency', 'network', 'address',
            'order', 'user', 'is_active', 'is_used',
            'expected_amount', 'received_amount',
            'is_expired', 'is_paid',
            'created_at', 'expires_at'
        ]
        read_only_fields = ['created_at', 'expires_at']
        extra_kwargs = {
            'currency': {'required': True},
            'network': {'required': True},
            'address': {'required': True},
            'expected_amount': {'required': True},
            'is_active': {'required': False, 'default': True}
        }


class PaymentWebhookSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentWebhook
        fields = [
            'id', 'source', 'event_type', 'payload',
            'processed', 'processing_error', 'payment',
            'created_at', 'processed_at'
        ]
        read_only_fields = ['created_at', 'processed_at']
        extra_kwargs = {
            'source': {'required': True},
            'event_type': {'required': True}
        }


class CurrencyRateSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = CurrencyRate
        fields = [
            'id', 'from_currency', 'to_currency', 'rate',
            'source', 'effective_from', 'effective_to',
            'is_active', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'from_currency': {'required': True},
            'to_currency': {'required': True},
            'rate': {'required': True},
            'source': {'required': True}
        }