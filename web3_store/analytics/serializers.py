from rest_framework import serializers
from .models import PageView, ProductView, UserActivity, SalesAnalytics, SearchAnalytics


class PageViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageView
        fields = [
            'id', 'user', 'session_id', 'path', 'query_params',
            'referrer', 'user_agent', 'ip_address', 'device_type',
            'browser', 'os', 'country', 'region', 'city', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'path': {'required': True},
            'session_id': {'required': True}
        }


class ProductViewSerializer(serializers.ModelSerializer):
    product = serializers.StringRelatedField()
    
    class Meta:
        model = ProductView
        fields = [
            'id', 'product', 'user', 'session_id', 'duration',
            'scroll_depth', 'source', 'campaign', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'product': {'required': True},
            'session_id': {'required': True}
        }


class UserActivitySerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField()
    
    class Meta:
        model = UserActivity
        fields = [
            'id', 'user', 'activity_type', 'metadata',
            'ip_address', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'activity_type': {'required': True}
        }


class SalesAnalyticsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesAnalytics
        fields = [
            'id', 'period', 'period_start', 'period_end',
            'total_orders', 'total_revenue', 'total_items_sold',
            'average_order_value', 'total_discounts', 'total_tax',
            'total_shipping', 'new_customers', 'returning_customers',
            'total_customers', 'crypto_orders', 'crypto_revenue',
            'nft_sales', 'top_products', 'top_categories',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
        extra_kwargs = {
            'period': {'required': True},
            'period_start': {'required': True},
            'period_end': {'required': True}
        }


class SearchAnalyticsSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField()
    clicked_result = serializers.StringRelatedField()
    
    class Meta:
        model = SearchAnalytics
        fields = [
            'id', 'query', 'results_count', 'user', 'session_id',
            'filters_applied', 'sort_by', 'clicked_result',
            'conversion', 'created_at'
        ]
        read_only_fields = ['created_at']
        extra_kwargs = {
            'query': {'required': True}
        }