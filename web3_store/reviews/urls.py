from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'reviews', views.ProductReviewViewSet, basename='review')
router.register(r'review-media', views.ReviewMediaViewSet, basename='reviewmedia')

urlpatterns = [
    path('', include(router.urls)),
    
    # Product reviews
    path('product/<int:product_id>/reviews/', views.ProductReviewsView.as_view(), name='product-reviews'),
    path('product/<int:product_id>/reviews/stats/', views.ProductReviewStatsView.as_view(), name='product-review-stats'),
    path('product/<int:product_id>/reviews/create/', views.CreateProductReviewView.as_view(), name='create-product-review'),
    
    # Review interactions
    path('review/<int:review_id>/helpful/', views.MarkReviewHelpfulView.as_view(), name='mark-review-helpful'),
    path('review/<int:review_id>/report/', views.ReportReviewView.as_view(), name='report-review'),
    
    # User reviews
    path('user/reviews/', views.UserReviewsView.as_view(), name='user-reviews'),
    path('user/reviews/<int:review_id>/update/', views.UpdateUserReviewView.as_view(), name='update-user-review'),
    path('user/reviews/<int:review_id>/delete/', views.DeleteUserReviewView.as_view(), name='delete-user-review'),
    
    # Admin review management
    path('admin/pending/', views.PendingReviewsView.as_view(), name='pending-reviews'),
    path('admin/review/<int:review_id>/approve/', views.ApproveReviewView.as_view(), name='approve-review'),
    path('admin/review/<int:review_id>/reject/', views.RejectReviewView.as_view(), name='reject-review'),
    
    # Review reports
    path('admin/reports/', views.ReviewReportsView.as_view(), name='review-reports'),
    path('admin/report/<int:report_id>/resolve/', views.ResolveReportView.as_view(), name='resolve-report'),
]