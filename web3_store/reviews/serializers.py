from rest_framework import serializers
from django.core.validators import MinValueValidator, MaxValueValidator
from .models import ProductReview, ReviewMedia, ReviewHelpful, ReviewReport


class ReviewMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewMedia
        fields = [
            'id', 'review', 'media_type', 'file',
            'thumbnail', 'caption', 'order', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'media_type': {'required': True, 'default': 'image'},
            'file': {'required': True},
            'order': {'required': False, 'default': 0}
        }


class ProductReviewSerializer(serializers.ModelSerializer):
    product = serializers.StringRelatedField(read_only=True)
    user = serializers.StringRelatedField(read_only=True)
    total_feedback = serializers.IntegerField(read_only=True)
    helpful_percentage = serializers.FloatField(read_only=True)
    
    class Meta:
        model = ProductReview
        fields = [
            'id', 'product', 'user', 'order_item', 'rating',
            'title', 'content', 'is_approved', 'is_verified_purchase',
            'helpful_count', 'not_helpful_count', 'total_feedback',
            'helpful_percentage', 'media', 'created_at', 'updated_at',
            'approved_at'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'approved_at',
            'helpful_count', 'not_helpful_count'
        ]
        extra_kwargs = {
            'rating': {
                'required': True,
                'validators': [MinValueValidator(1), MaxValueValidator(5)]
            },
            'title': {'required': True},
            'content': {'required': True},
            'is_approved': {'required': False, 'default': False},
            'is_verified_purchase': {'required': False, 'default': False}
        }
    
    def create(self, validated_data):
        # بررسی اینکه کاربر قبلاً برای این محصول نظر داده است
        product = validated_data['product']
        user = self.context['request'].user
        
        existing_review = ProductReview.objects.filter(
            product=product,
            user=user
        ).first()
        
        if existing_review:
            raise serializers.ValidationError("You have already reviewed this product.")
        
        return super().create(validated_data)


class CreateProductReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductReview
        fields = ['product', 'rating', 'title', 'content']
        extra_kwargs = {
            'rating': {
                'required': True,
                'validators': [MinValueValidator(1), MaxValueValidator(5)]
            },
            'title': {'required': True},
            'content': {'required': True}
        }


class ReviewHelpfulSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewHelpful
        fields = ['id', 'review', 'user', 'is_helpful', 'created_at']
        read_only_fields = ['created_at']
        extra_kwargs = {
            'is_helpful': {'required': True}
        }


class ReviewReportSerializer(serializers.ModelSerializer):
    review = serializers.StringRelatedField(read_only=True)
    user = serializers.StringRelatedField(read_only=True)
    
    class Meta:
        model = ReviewReport
        fields = [
            'id', 'review', 'user', 'reason', 'description',
            'status', 'admin_note', 'created_at', 'updated_at',
            'resolved_at'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'resolved_at'
        ]
        extra_kwargs = {
            'reason': {'required': True},
            'description': {'required': False},
            'status': {'required': False, 'default': 'pending'}
        }


class CreateReviewReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewReport
        fields = ['review', 'reason', 'description']
        extra_kwargs = {
            'reason': {'required': True}
        }