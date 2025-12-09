from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count, Q
from django.utils import timezone

from .models import ProductReview, ReviewMedia, ReviewHelpful, ReviewReport
from .serializers import (
    ProductReviewSerializer, CreateProductReviewSerializer,
    ReviewMediaSerializer, ReviewHelpfulSerializer,
    ReviewReportSerializer, CreateReviewReportSerializer
)
from products.models import Product


class ProductReviewViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت نظرات محصولات
    """
    serializer_class = ProductReviewSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['rating', 'is_approved', 'is_verified_purchase']
    search_fields = ['title', 'content', 'product__name']
    ordering_fields = ['rating', 'created_at', 'helpful_count']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        
        if user.is_staff:
            return ProductReview.objects.all()
        
        # کاربران عادی فقط نظرات تأیید شده را می‌بینند
        queryset = ProductReview.objects.filter(is_approved=True)
        
        # کاربر نظرات خودش را هم می‌بیند
        if user.is_authenticated:
            queryset = queryset | ProductReview.objects.filter(user=user)
        
        return queryset.distinct()
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        elif self.action in ['create', 'update', 'partial_update']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReviewMediaViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت رسانه‌های نظرات
    """
    queryset = ReviewMedia.objects.all()
    serializer_class = ReviewMediaSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated()]


class ProductReviewsView(APIView):
    """
    لیست نظرات یک محصول
    """
    permission_classes = [AllowAny]
    
    def get(self, request, product_id):
        try:
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            return Response(
                {'error': 'محصول یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # فیلترها
        rating = request.query_params.get('rating')
        verified = request.query_params.get('verified')
        sort_by = request.query_params.get('sort_by', 'recent')
        
        reviews = ProductReview.objects.filter(
            product=product,
            is_approved=True
        )
        
        if rating:
            reviews = reviews.filter(rating=rating)
        
        if verified and verified.lower() == 'true':
            reviews = reviews.filter(is_verified_purchase=True)
        
        if sort_by == 'helpful':
            reviews = reviews.order_by('-helpful_count')
        elif sort_by == 'rating_desc':
            reviews = reviews.order_by('-rating')
        elif sort_by == 'rating_asc':
            reviews = reviews.order_by('rating')
        else:  # recent
            reviews = reviews.order_by('-created_at')
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 10))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_reviews = reviews[start_index:end_index]
        total_reviews = reviews.count()
        
        serializer = ProductReviewSerializer(paginated_reviews, many=True)
        
        return Response({
            'product_id': product.id,
            'product_name': product.name,
            'reviews': serializer.data,
            'total': total_reviews,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_reviews + page_size - 1) // page_size
        })


class ProductReviewStatsView(APIView):
    """
    آمار نظرات یک محصول
    """
    permission_classes = [AllowAny]
    
    def get(self, request, product_id):
        try:
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            return Response(
                {'error': 'محصول یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        reviews = ProductReview.objects.filter(product=product, is_approved=True)
        
        # آمار رتبه‌بندی
        rating_stats = reviews.aggregate(
            total=Count('id'),
            average=Avg('rating'),
            one_star=Count('id', filter=Q(rating=1)),
            two_stars=Count('id', filter=Q(rating=2)),
            three_stars=Count('id', filter=Q(rating=3)),
            four_stars=Count('id', filter=Q(rating=4)),
            five_stars=Count('id', filter=Q(rating=5))
        )
        
        # درصد هر رتبه
        if rating_stats['total'] > 0:
            rating_stats['one_star_percent'] = (rating_stats['one_star'] / rating_stats['total']) * 100
            rating_stats['two_stars_percent'] = (rating_stats['two_stars'] / rating_stats['total']) * 100
            rating_stats['three_stars_percent'] = (rating_stats['three_stars'] / rating_stats['total']) * 100
            rating_stats['four_stars_percent'] = (rating_stats['four_stars'] / rating_stats['total']) * 100
            rating_stats['five_stars_percent'] = (rating_stats['five_stars'] / rating_stats['total']) * 100
        else:
            rating_stats['one_star_percent'] = 0
            rating_stats['two_stars_percent'] = 0
            rating_stats['three_stars_percent'] = 0
            rating_stats['four_stars_percent'] = 0
            rating_stats['five_stars_percent'] = 0
        
        # آمار خرید تأیید شده
        verified_stats = {
            'total_verified': reviews.filter(is_verified_purchase=True).count(),
            'total_with_media': reviews.filter(media__isnull=False).distinct().count()
        }
        
        return Response({
            'product_id': product.id,
            'product_name': product.name,
            'rating_stats': rating_stats,
            'verified_stats': verified_stats
        })


class CreateProductReviewView(APIView):
    """
    ایجاد نظر جدید برای محصول
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, product_id):
        try:
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            return Response(
                {'error': 'محصول یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # بررسی اینکه کاربر قبلاً نظر داده است
        existing_review = ProductReview.objects.filter(
            product=product,
            user=request.user
        ).first()
        
        if existing_review:
            return Response(
                {'error': 'شما قبلاً برای این محصول نظر داده‌اید'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی اینکه کاربر این محصول را خریده است (برای verified purchase)
        is_verified_purchase = False
        if hasattr(request.user, 'orders'):
            from orders.models import OrderItem
            has_purchased = OrderItem.objects.filter(
                order__user=request.user,
                order__status='delivered',
                product=product
            ).exists()
            
            if has_purchased:
                is_verified_purchase = True
        
        serializer = CreateProductReviewSerializer(data=request.data)
        if serializer.is_valid():
            review = serializer.save(
                product=product,
                user=request.user,
                is_verified_purchase=is_verified_purchase,
                is_approved=False  # نیاز به تأیید مدیر
            )
            
            full_serializer = ProductReviewSerializer(review)
            return Response(full_serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MarkReviewHelpfulView(APIView):
    """
    علامت‌گذاری نظر به عنوان مفید/غیرمفید
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id, is_approved=True)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        is_helpful = request.data.get('is_helpful')
        
        if is_helpful is None:
            return Response(
                {'error': 'مقدار is_helpful الزامی است (true/false)'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی اینکه کاربر قبلاً رأی داده است
        existing_vote = ReviewHelpful.objects.filter(
            review=review,
            user=request.user
        ).first()
        
        if existing_vote:
            # اگر رأی جدید با قبلی فرق دارد، به‌روزرسانی
            if existing_vote.is_helpful != is_helpful:
                # کاهش آمار قبلی
                if existing_vote.is_helpful:
                    review.helpful_count -= 1
                else:
                    review.not_helpful_count -= 1
                
                # افزایش آمار جدید
                if is_helpful:
                    review.helpful_count += 1
                else:
                    review.not_helpful_count += 1
                
                existing_vote.is_helpful = is_helpful
                existing_vote.save()
                review.save()
        else:
            # رأی جدید
            ReviewHelpful.objects.create(
                review=review,
                user=request.user,
                is_helpful=is_helpful
            )
            
            if is_helpful:
                review.helpful_count += 1
            else:
                review.not_helpful_count += 1
            
            review.save()
        
        return Response({
            'message': 'نظر شما ثبت شد',
            'review_id': review.id,
            'helpful_count': review.helpful_count,
            'not_helpful_count': review.not_helpful_count,
            'total_feedback': review.helpful_count + review.not_helpful_count
        })


class ReportReviewView(APIView):
    """
    گزارش دادن یک نظر
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # بررسی اینکه کاربر قبلاً این نظر را گزارش داده است
        existing_report = ReviewReport.objects.filter(
            review=review,
            user=request.user
        ).first()
        
        if existing_report:
            return Response(
                {'error': 'شما قبلاً این نظر را گزارش داده‌اید'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = CreateReviewReportSerializer(data=request.data)
        if serializer.is_valid():
            report = serializer.save(
                review=review,
                user=request.user,
                status='pending'
            )
            
            full_serializer = ReviewReportSerializer(report)
            return Response(full_serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserReviewsView(APIView):
    """
    نظرات کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        reviews = ProductReview.objects.filter(user=request.user).order_by('-created_at')
        
        # فیلترها
        status_filter = request.query_params.get('status')
        product_filter = request.query_params.get('product_id')
        
        if status_filter == 'approved':
            reviews = reviews.filter(is_approved=True)
        elif status_filter == 'pending':
            reviews = reviews.filter(is_approved=False)
        
        if product_filter:
            reviews = reviews.filter(product_id=product_filter)
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 10))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_reviews = reviews[start_index:end_index]
        total_reviews = reviews.count()
        
        serializer = ProductReviewSerializer(paginated_reviews, many=True)
        
        return Response({
            'reviews': serializer.data,
            'total': total_reviews,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_reviews + page_size - 1) // page_size
        })


class UpdateUserReviewView(APIView):
    """
    به‌روزرسانی نظر کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id, user=request.user)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # فقط نظرات تأیید نشده قابل ویرایش هستند
        if review.is_approved:
            return Response(
                {'error': 'نظرات تأیید شده قابل ویرایش نیستند'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = CreateProductReviewSerializer(review, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            
            full_serializer = ProductReviewSerializer(review)
            return Response(full_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DeleteUserReviewView(APIView):
    """
    حذف نظر کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def delete(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id, user=request.user)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # فقط نظرات تأیید نشده قابل حذف هستند
        if review.is_approved:
            return Response(
                {'error': 'نظرات تأیید شده قابل حذف نیستند'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        review.delete()
        return Response({'message': 'نظر با موفقیت حذف شد'})


class PendingReviewsView(APIView):
    """
    نظرات در انتظار تأیید (برای ادمین)
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        reviews = ProductReview.objects.filter(is_approved=False).order_by('-created_at')
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_reviews = reviews[start_index:end_index]
        total_reviews = reviews.count()
        
        serializer = ProductReviewSerializer(paginated_reviews, many=True)
        
        return Response({
            'reviews': serializer.data,
            'total': total_reviews,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_reviews + page_size - 1) // page_size
        })


class ApproveReviewView(APIView):
    """
    تأیید نظر (برای ادمین)
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if review.is_approved:
            return Response(
                {'error': 'این نظر قبلاً تأیید شده است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        review.is_approved = True
        review.approved_at = timezone.now()
        review.save()
        
        serializer = ProductReviewSerializer(review)
        return Response({
            'message': 'نظر تأیید شد',
            'review': serializer.data
        })


class RejectReviewView(APIView):
    """
    رد نظر (برای ادمین)
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request, review_id):
        try:
            review = ProductReview.objects.get(id=review_id)
        except ProductReview.DoesNotExist:
            return Response(
                {'error': 'نظر یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        reason = request.data.get('reason', '')
        
        # حذف نظر
        review.delete()
        
        return Response({
            'message': 'نظر رد و حذف شد',
            'review_id': review_id,
            'reason': reason
        })


class ReviewReportsView(APIView):
    """
    گزارش‌های نظرات (برای ادمین)
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        reports = ReviewReport.objects.all().order_by('-created_at')
        
        # فیلتر وضعیت
        status_filter = request.query_params.get('status')
        if status_filter:
            reports = reports.filter(status=status_filter)
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_reports = reports[start_index:end_index]
        total_reports = reports.count()
        
        serializer = ReviewReportSerializer(paginated_reports, many=True)
        
        return Response({
            'reports': serializer.data,
            'total': total_reports,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_reports + page_size - 1) // page_size
        })


class ResolveReportView(APIView):
    """
    حل و فصل گزارش (برای ادمین)
    """
    permission_classes = [IsAdminUser]
    
    def post(self, request, report_id):
        try:
            report = ReviewReport.objects.get(id=report_id)
        except ReviewReport.DoesNotExist:
            return Response(
                {'error': 'گزارش یافت نشد'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        action = request.data.get('action')  # dismiss, delete_review, warn_user
        admin_note = request.data.get('admin_note', '')
        
        if not action:
            return Response(
                {'error': 'نوع اقدام الزامی است'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if action == 'dismiss':
            report.status = 'dismissed'
            report.admin_note = admin_note
            report.resolved_at = timezone.now()
            report.save()
            
            return Response({
                'message': 'گزارش رد شد',
                'report_id': report.id,
                'action': 'dismissed'
            })
        
        elif action == 'delete_review':
            # حذف نظر گزارش شده
            review = report.review
            review.delete()
            
            report.status = 'action_taken'
            report.admin_note = admin_note
            report.resolved_at = timezone.now()
            report.save()
            
            return Response({
                'message': 'نظر حذف شد',
                'report_id': report.id,
                'action': 'review_deleted',
                'review_id': review.id
            })
        
        elif action == 'warn_user':
            # اخطار به کاربر (در واقعیت باید ایمیل ارسال شود)
            report.status = 'action_taken'
            report.admin_note = admin_note
            report.resolved_at = timezone.now()
            report.save()
            
            return Response({
                'message': 'به کاربر اخطار داده شد',
                'report_id': report.id,
                'action': 'user_warned',
                'user_id': report.review.user.id
            })
        
        else:
            return Response(
                {'error': 'اقدام نامعتبر'},
                status=status.HTTP_400_BAD_REQUEST
            )


class ProductReviewViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت نظرات محصولات
    """
    queryset = ProductReview.objects.all()  # اضافه کردن queryset
    serializer_class = ProductReviewSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['rating', 'is_approved', 'is_verified_purchase']
    search_fields = ['title', 'content', 'product__name']
    ordering_fields = ['rating', 'created_at', 'helpful_count']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        
        if user.is_staff:
            return ProductReview.objects.all()
        
        # کاربران عادی فقط نظرات تأیید شده را می‌بینند
        queryset = ProductReview.objects.filter(is_approved=True)
        
        # کاربر نظرات خودش را هم می‌بیند
        if user.is_authenticated:
            queryset = queryset | ProductReview.objects.filter(user=user)
        
        return queryset.distinct()
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        elif self.action in ['create', 'update', 'partial_update']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReviewMediaViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت رسانه‌های نظرات
    """
    queryset = ReviewMedia.objects.all()  # اضافه کردن queryset
    serializer_class = ReviewMediaSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated()]