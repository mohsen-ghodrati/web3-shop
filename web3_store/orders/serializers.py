from rest_framework import serializers
from django.core.validators import MinValueValidator
from .models import Order, OrderItem, OrderStatusHistory, Cart, CartItem


class OrderItemSerializer(serializers.ModelSerializer):
    product = serializers.StringRelatedField(read_only=True)
    variant = serializers.StringRelatedField(read_only=True)
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    
    class Meta:
        model = OrderItem
        fields = [
            'id', 'product', 'variant', 'product_name', 'variant_name',
            'unit_price', 'compare_at_price', 'tax_rate',
            'quantity', 'total_price', 'is_nft',
            'nft_address', 'token_id', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'product_name': {'required': True},
            'unit_price': {'required': True},
            'quantity': {'required': True, 'validators': [MinValueValidator(1)]}
        }


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    created_by = serializers.StringRelatedField()
    
    class Meta:
        model = OrderStatusHistory
        fields = ['id', 'old_status', 'new_status', 'note', 'created_by', 'created_at']
        read_only_fields = ['created_at']
        extra_kwargs = {
            'new_status': {'required': True}
        }


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    shipping_address = serializers.StringRelatedField(read_only=True)
    billing_address = serializers.StringRelatedField(read_only=True)
    user = serializers.StringRelatedField()
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)
    can_return = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'status', 'payment_status',
            'payment_method', 'shipping_address', 'billing_address',
            'shipping_method', 'shipping_cost', 'tracking_number',
            'tracking_url', 'tax_amount', 'tax_rate', 'discount_amount',
            'discount_code', 'subtotal', 'total', 'items', 'item_count',
            'crypto_payment_address', 'crypto_amount', 'crypto_currency',
            'transaction_hash', 'customer_email', 'customer_phone',
            'customer_note', 'requires_shipping', 'is_digital',
            'can_cancel', 'can_return', 'status_history',
            'created_at', 'updated_at', 'paid_at', 'shipped_at',
            'delivered_at', 'cancelled_at'
        ]
        read_only_fields = [
            'order_number', 'created_at', 'updated_at', 'paid_at',
            'shipped_at', 'delivered_at', 'cancelled_at', 'subtotal', 'total'
        ]
        extra_kwargs = {
            'status': {'required': True},
            'payment_status': {'required': True},
            'payment_method': {'required': True},
            'customer_email': {'required': True}
        }


class CreateOrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = [
            'shipping_address', 'billing_address',
            'shipping_method', 'payment_method',
            'customer_note'
        ]
        extra_kwargs = {
            'payment_method': {'required': True},
            'shipping_method': {'required': False},
            'customer_note': {'required': False}
        }


class CartItemSerializer(serializers.ModelSerializer):
    product = serializers.StringRelatedField(read_only=True)
    variant = serializers.StringRelatedField(read_only=True)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = CartItem
        fields = [
            'id', 'product', 'variant', 'quantity',
            'unit_price', 'total_price', 'is_available',
            'added_at', 'updated_at'
        ]
        read_only_fields = ['added_at', 'updated_at']
        extra_kwargs = {
            'quantity': {'required': True, 'validators': [MinValueValidator(1)]}
        }


class AddToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(required=True)
    variant_id = serializers.IntegerField(required=False, allow_null=True)
    quantity = serializers.IntegerField(required=True, min_value=1)


class UpdateCartQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(required=True, min_value=0)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    
    class Meta:
        model = Cart
        fields = ['id', 'user', 'session_key', 'items', 'item_count', 'subtotal', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']