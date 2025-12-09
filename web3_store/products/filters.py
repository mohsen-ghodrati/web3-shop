import django_filters
from .models import Product


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    category = django_filters.NumberFilter(field_name='categories__id')
    brand = django_filters.NumberFilter(field_name='brand__id')
    in_stock = django_filters.BooleanFilter(method='filter_in_stock')
    featured = django_filters.BooleanFilter(field_name='is_featured')
    on_sale = django_filters.BooleanFilter(method='filter_on_sale')
    is_nft = django_filters.BooleanFilter(field_name='is_nft')
    
    class Meta:
        model = Product
        fields = ['min_price', 'max_price', 'category', 'brand', 'in_stock', 'featured', 'on_sale', 'is_nft']
    
    def filter_in_stock(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(track_inventory=False) | 
                Q(inventory_quantity__gt=0)
            )
        return queryset
    
    def filter_on_sale(self, queryset, name, value):
        if value:
            return queryset.filter(compare_at_price__gt=0)
        return queryset