from rest_framework import serializers
from django.core.validators import MinValueValidator
from .models import Category, Product, ProductImage, ProductVariant, VariantAttribute, ProductAttribute, ProductTag


class RecursiveCategorySerializer(serializers.Serializer):
    """سریالایزر بازگشتی برای دسته‌بندی‌ها"""
    def to_representation(self, value):
        serializer = self.parent.parent.__class__(value, context=self.context)
        return serializer.data


class CategorySerializer(serializers.ModelSerializer):
    children = RecursiveCategorySerializer(many=True, read_only=True)
    product_count = serializers.IntegerField(source='get_active_products_count', read_only=True)
    
    class Meta:
        model = Category
        fields = [
            'id', 'name', 'slug', 'description', 'image', 
            'parent', 'is_active', 'created_at', 'updated_at',
            'children', 'product_count'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at']
        extra_kwargs = {
            'name': {'required': True},
            'is_active': {'required': False, 'default': True}
        }


class CategoryTreeSerializer(serializers.ModelSerializer):
    """سریالایزر برای نمایش درخت دسته‌بندی‌ها"""
    children = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'image', 'children']
        extra_kwargs = {
            'name': {'required': True}
        }
    
    def get_children(self, obj):
        children = obj.get_children()
        return CategoryTreeSerializer(children, many=True).data


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'alt_text', 'is_primary', 'order']
        extra_kwargs = {
            'image': {'required': True},
            'alt_text': {'required': False},
            'is_primary': {'required': False, 'default': False},
            'order': {'required': False, 'default': 0}
        }


class VariantAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = VariantAttribute
        fields = ['name', 'value']
        extra_kwargs = {
            'name': {'required': True},
            'value': {'required': True}
        }


class ProductVariantSerializer(serializers.ModelSerializer):
    attributes = VariantAttributeSerializer(many=True, read_only=True)
    
    class Meta:
        model = ProductVariant
        fields = [
            'id', 'sku', 'name', 'price', 'compare_at_price',
            'inventory_quantity', 'is_in_stock', 'attributes',
            'nft_address', 'token_id'
        ]
        extra_kwargs = {
            'sku': {'required': False},
            'name': {'required': True},
            'price': {'required': False},
            'inventory_quantity': {'required': False, 'default': 0},
            'is_active': {'required': False, 'default': True}
        }


class ProductAttributeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAttribute
        fields = ['name', 'value', 'order']
        extra_kwargs = {
            'name': {'required': True},
            'value': {'required': True},
            'order': {'required': False, 'default': 0}
        }


class ProductTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductTag
        fields = ['id', 'name', 'slug']
        read_only_fields = ['slug']
        extra_kwargs = {
            'name': {'required': True}
        }


class ProductListSerializer(serializers.ModelSerializer):
    """سریالایزر برای لیست محصولات"""
    primary_image = serializers.SerializerMethodField()
    average_rating = serializers.FloatField(read_only=True)
    discount_percentage = serializers.FloatField(read_only=True)
    
    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'slug', 'short_description',
            'price', 'compare_at_price', 'discount_percentage',
            'is_in_stock', 'is_featured', 'primary_image',
            'average_rating', 'total_reviews'
        ]
        read_only_fields = ['slug', 'average_rating', 'total_reviews']
        extra_kwargs = {
            'name': {'required': True},
            'price': {'required': True},
            'is_active': {'required': False, 'default': True}
        }
    
    def get_primary_image(self, obj):
        primary_image = obj.images.filter(is_primary=True).first()
        if primary_image:
            return ProductImageSerializer(primary_image).data
        first_image = obj.images.first()
        if first_image:
            return ProductImageSerializer(first_image).data
        return None


class ProductDetailSerializer(serializers.ModelSerializer):
    """سریالایزر برای جزئیات محصول"""
    categories = CategorySerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    attributes = ProductAttributeSerializer(many=True, read_only=True)
    tags = ProductTagSerializer(many=True, read_only=True)
    brand = serializers.StringRelatedField()
    
    # محاسبات
    average_rating = serializers.FloatField(read_only=True)
    total_reviews = serializers.IntegerField(read_only=True)
    discount_percentage = serializers.FloatField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'slug', 'description', 'short_description',
            'categories', 'brand', 'price', 'compare_at_price', 'cost_price',
            'discount_percentage', 'tax_rate', 'inventory_quantity',
            'low_stock_threshold', 'is_in_stock', 'is_low_stock',
            'track_inventory', 'allow_backorder', 'is_active', 'is_featured',
            'is_digital', 'requires_shipping', 'weight', 'height', 'width', 'length',
            'meta_title', 'meta_description', 'meta_keywords',
            'nft_address', 'token_id', 'is_nft', 'blockchain',
            'average_rating', 'total_reviews',
            'images', 'variants', 'attributes', 'tags',
            'created_at', 'updated_at', 'published_at'
        ]
        read_only_fields = ['slug', 'created_at', 'updated_at', 'published_at']
        extra_kwargs = {
            'name': {'required': True},
            'description': {'required': True},
            'price': {'required': True},
            'inventory_quantity': {'required': False, 'default': 0},
            'low_stock_threshold': {'required': False, 'default': 5},
            'is_active': {'required': False, 'default': True},
            'is_featured': {'required': False, 'default': False},
            'is_nft': {'required': False, 'default': False},
            'blockchain': {'required': False, 'default': 'ethereum'}
        }