from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'addresses', views.AddressViewSet, basename='address')
router.register(r'wallets', views.UserWalletViewSet, basename='wallet')

urlpatterns = [
    path('', include(router.urls)),
    
    # Authentication
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.LoginView.as_view(), name='login'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('profile/', views.UserProfileView.as_view(), name='user-profile'),
    path('profile/update/', views.UpdateProfileView.as_view(), name='update-profile'),
    path('password/change/', views.ChangePasswordView.as_view(), name='change-password'),
    path('password/reset/', views.PasswordResetView.as_view(), name='password-reset'),
    path('password/reset/confirm/', views.PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    
    # Email verification
    path('verify-email/', views.VerifyEmailView.as_view(), name='verify-email'),
    path('verify-email/confirm/', views.VerifyEmailConfirmView.as_view(), name='verify-email-confirm'),
    
    # Preferences
    path('preferences/', views.UserPreferencesView.as_view(), name='user-preferences'),
    
    # Dashboard
    path('dashboard/', views.UserDashboardView.as_view(), name='user-dashboard'),
    path('dashboard/orders/', views.UserOrdersView.as_view(), name='user-orders'),
    path('dashboard/reviews/', views.UserReviewsView.as_view(), name='user-reviews'),
    path('dashboard/wishlist/', views.UserWishlistView.as_view(), name='user-wishlist'),
]