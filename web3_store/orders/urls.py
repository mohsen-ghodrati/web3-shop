from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'orders', views.OrderViewSet, basename='order')
router.register(r'order-items', views.OrderItemViewSet, basename='orderitem')

urlpatterns = [
    path('', include(router.urls)),
    
    # Cart
    path('cart/', views.CartView.as_view(), name='cart'),
    path('cart/items/', views.CartItemsView.as_view(), name='cart-items'),
    path('cart/items/<int:item_id>/', views.CartItemDetailView.as_view(), name='cart-item-detail'),
    path('cart/clear/', views.ClearCartView.as_view(), name='clear-cart'),
    path('cart/update-quantity/', views.UpdateCartQuantityView.as_view(), name='update-cart-quantity'),
    
    # Checkout
    path('checkout/', views.CheckoutView.as_view(), name='checkout'),
    path('checkout/shipping/', views.ShippingOptionsView.as_view(), name='shipping-options'),
    path('checkout/payment-methods/', views.PaymentMethodsView.as_view(), name='payment-methods'),
    path('checkout/apply-discount/', views.ApplyDiscountView.as_view(), name='apply-discount'),
    
    # Order management
    path('orders/<int:order_id>/cancel/', views.CancelOrderView.as_view(), name='cancel-order'),
    path('orders/<int:order_id>/status/', views.OrderStatusView.as_view(), name='order-status'),
    path('orders/<int:order_id>/track/', views.TrackOrderView.as_view(), name='track-order'),
    path('orders/<int:order_id>/invoice/', views.DownloadInvoiceView.as_view(), name='download-invoice'),
    
    # Returns and refunds
    path('orders/<int:order_id>/return/', views.CreateReturnView.as_view(), name='create-return'),
    path('orders/<int:order_id>/refund/', views.RequestRefundView.as_view(), name='request-refund'),
    
    # Web3 specific
    path('orders/web3/create/', views.CreateWeb3OrderView.as_view(), name='create-web3-order'),
    path('orders/web3/verify/', views.VerifyWeb3OrderView.as_view(), name='verify-web3-order'),
]