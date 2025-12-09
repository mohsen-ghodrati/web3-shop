from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'brands', views.BrandViewSet, basename='brand')
router.register(r'products', views.ProductViewSet, basename='product')
router.register(r'variants', views.ProductVariantViewSet, basename='variant')

urlpatterns = [
    path('', include(router.urls)),
    
    # Additional endpoints
    path('categories/tree/', views.CategoryTreeView.as_view(), name='category-tree'),
    
    # Product detail endpoints
    path('products/<int:pk>/images/', views.ProductImagesView.as_view(), name='product-images'),
    path('products/<int:pk>/attributes/', views.ProductAttributesView.as_view(), name='product-attributes'),
    path('products/<int:pk>/tags/', views.ProductTagsView.as_view(), name='product-tags'),
    path('products/<int:pk>/inventory/', views.ProductInventoryView.as_view(), name='product-inventory'),
    
    # Search and filter
    path('search/', views.ProductSearchView.as_view(), name='product-search'),
    path('filter/options/', views.ProductFilterView.as_view(), name='product-filter-options'),
    
    # Featured and new products
    path('featured/', views.FeaturedProductsView.as_view(), name='featured-products'),
    path('new-arrivals/', views.NewArrivalsView.as_view(), name='new-arrivals'),
    path('on-sale/', views.OnSaleProductsView.as_view(), name='on-sale-products'),
    
    # Inventory management
    path('inventory/adjust/', views.InventoryAdjustView.as_view(), name='inventory-adjust'),
    path('inventory/history/<int:product_id>/', views.InventoryHistoryView.as_view(), name='inventory-history'),
    
    # Health check
    path('health/', views.HealthCheckView.as_view(), name='health-check'),
]