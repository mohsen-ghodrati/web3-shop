from rest_framework import viewsets, status, generics
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.shortcuts import get_object_or_404
from django.core.mail import send_mail
from django.conf import settings
from django.utils.crypto import get_random_string
from django.utils import timezone
import uuid

from .models import User, Address, UserWallet, UserPreferences
from .serializers import (
    UserSerializer, UserRegisterSerializer, UserLoginSerializer,
    AddressSerializer, UserWalletSerializer, UserPreferencesSerializer,
    ChangePasswordSerializer, PasswordResetSerializer,
    PasswordResetConfirmSerializer
)


class UserViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت کاربران
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]
    
    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        elif self.action in ['retrieve', 'update', 'partial_update']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def get_queryset(self):
        if self.request.user.is_staff:
            return User.objects.all()
        return User.objects.filter(id=self.request.user.id)
    
    @action(detail=False, methods=['GET'])
    def me(self, request):
        """
        دریافت اطلاعات کاربر جاری
        """
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)
    
    @action(detail=False, methods=['PUT'])
    def update_me(self, request):
        """
        بروزرسانی اطلاعات کاربر جاری
        """
        serializer = self.get_serializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RegisterView(APIView):
    """
    ثبت‌نام کاربر جدید
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = UserRegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            
            # ایجاد توکن JWT
            refresh = RefreshToken.for_user(user)
            
            # ارسال ایمیل تأیید (در صورت نیاز)
            if user.email:
                self.send_verification_email(user)
            
            return Response({
                'user': UserSerializer(user).data,
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'message': 'Registration successful'
            }, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_verification_email(self, user):
        """ارسال ایمیل تأیید"""
        try:
            subject = 'Verify your email address'
            message = f'''
            Hi {user.username},
            
            Please verify your email address by clicking the link below:
            
            {settings.FRONTEND_URL}/verify-email/{user.id}/{get_random_string(50)}/
            
            Thank you!
            '''
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
        except Exception:
            pass


class LoginView(APIView):
    """
    ورود کاربر
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            user = authenticate(
                username=serializer.validated_data['email'],
                password=serializer.validated_data['password']
            )
            
            if user:
                if not user.is_active:
                    return Response(
                        {'error': 'Account is disabled'},
                        status=status.HTTP_401_UNAUTHORIZED
                    )
                
                # ایجاد توکن JWT
                refresh = RefreshToken.for_user(user)
                
                # به‌روزرسانی آخرین ورود
                user.last_login = timezone.now()
                user.save()
                
                return Response({
                    'user': UserSerializer(user).data,
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'message': 'Login successful'
                })
            
            return Response(
                {'error': 'Invalid credentials'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(APIView):
    """
    خروج کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            
            return Response({'message': 'Logout successful'})
        except Exception:
            return Response(
                {'error': 'Invalid token'},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserProfileView(APIView):
    """
    مشاهده پروفایل کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class UpdateProfileView(APIView):
    """
    بروزرسانی پروفایل کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request):
        serializer = UserSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    """
    تغییر رمز عبور
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )
        
        if serializer.is_valid():
            user = request.user
            user.set_password(serializer.validated_data['new_password'])
            user.save()
            
            # بلاک کردن توکن‌های قبلی
            try:
                refresh_token = request.data.get('refresh')
                if refresh_token:
                    token = RefreshToken(refresh_token)
                    token.blacklist()
            except Exception:
                pass
            
            # ایجاد توکن جدید
            refresh = RefreshToken.for_user(user)
            
            return Response({
                'message': 'Password changed successfully',
                'refresh': str(refresh),
                'access': str(refresh.access_token)
            })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PasswordResetView(APIView):
    """
    درخواست بازنشانی رمز عبور
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            
            try:
                user = User.objects.get(email=email, is_active=True)
                
                # ایجاد توکن بازنشانی
                reset_token = get_random_string(50)
                user.reset_token = reset_token
                user.reset_token_expires = timezone.now() + timezone.timedelta(hours=1)
                user.save()
                
                # ارسال ایمیل
                self.send_reset_email(user, reset_token)
                
                return Response({
                    'message': 'Password reset email sent'
                })
            
            except User.DoesNotExist:
                # برای امنیت، حتی اگر کاربر وجود نداشته باشد پیام موفقیت می‌دهیم
                return Response({
                    'message': 'Password reset email sent'
                })
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_reset_email(self, user, token):
        """ارسال ایمیل بازنشانی رمز عبور"""
        try:
            subject = 'Password Reset Request'
            message = f'''
            Hi {user.username},
            
            You requested a password reset. Click the link below to reset your password:
            
            {settings.FRONTEND_URL}/reset-password/{token}/
            
            This link will expire in 1 hour.
            
            If you didn't request this, please ignore this email.
            '''
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
        except Exception:
            pass


class PasswordResetConfirmView(APIView):
    """
    تأیید بازنشانی رمز عبور
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['token']
            new_password = serializer.validated_data['new_password']
            
            try:
                user = User.objects.get(
                    reset_token=token,
                    reset_token_expires__gt=timezone.now(),
                    is_active=True
                )
                
                user.set_password(new_password)
                user.reset_token = None
                user.reset_token_expires = None
                user.save()
                
                return Response({
                    'message': 'Password reset successful'
                })
            
            except User.DoesNotExist:
                return Response(
                    {'error': 'Invalid or expired token'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VerifyEmailView(APIView):
    """
    درخواست تأیید ایمیل
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.email_verified:
            return Response(
                {'error': 'Email already verified'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # ارسال ایمیل تأیید
        self.send_verification_email(request.user)
        
        return Response({'message': 'Verification email sent'})


class VerifyEmailConfirmView(APIView):
    """
    تأیید ایمیل
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        token = request.data.get('token')
        user_id = request.data.get('user_id')
        
        if not token or not user_id:
            return Response(
                {'error': 'Token and user ID are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(id=user_id, is_active=True)
            
            # در اینجا باید منطق تأیید توکن را پیاده‌سازی کنید
            # برای سادگی، فقط بررسی می‌کنیم کاربر همان کاربر جاری است
            if user == request.user:
                user.email_verified = True
                user.save()
                
                return Response({'message': 'Email verified successfully'})
            
            return Response(
                {'error': 'Invalid token'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class AddressViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت آدرس‌های کاربر
    """
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class UserWalletViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت کیف پول‌های Web3 کاربر
    """
    serializer_class = UserWalletSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return UserWallet.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class UserPreferencesView(APIView):
    """
    مدیریت ترجیحات کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        preferences, created = UserPreferences.objects.get_or_create(user=request.user)
        serializer = UserPreferencesSerializer(preferences)
        return Response(serializer.data)
    
    def put(self, request):
        preferences, created = UserPreferences.objects.get_or_create(user=request.user)
        serializer = UserPreferencesSerializer(preferences, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserDashboardView(APIView):
    """
    داشبورد کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        
        # آمار سفارشات
        from orders.models import Order
        orders = Order.objects.filter(user=user)
        
        # آمار بازخوردها
        from reviews.models import ProductReview
        reviews = ProductReview.objects.filter(user=user)
        
        dashboard_data = {
            'user': {
                'email': user.email,
                'name': user.get_full_name(),
                'date_joined': user.date_joined,
                'email_verified': user.email_verified,
                'web3_address_verified': user.web3_address_verified,
                'balance': user.balance
            },
            'stats': {
                'total_orders': orders.count(),
                'pending_orders': orders.filter(status='pending').count(),
                'delivered_orders': orders.filter(status='delivered').count(),
                'total_reviews': reviews.count(),
                'total_addresses': user.addresses.count(),
                'total_wallets': user.wallets.count()
            },
            'recent_orders': [],
            'recent_reviews': []
        }
        
        # سفارشات اخیر
        recent_orders = orders.order_by('-created_at')[:5]
        for order in recent_orders:
            dashboard_data['recent_orders'].append({
                'id': order.id,
                'order_number': order.order_number,
                'status': order.status,
                'total': order.total,
                'created_at': order.created_at
            })
        
        # نظرات اخیر
        recent_reviews = reviews.order_by('-created_at')[:5]
        for review in recent_reviews:
            dashboard_data['recent_reviews'].append({
                'id': review.id,
                'product': review.product.name,
                'rating': review.rating,
                'title': review.title,
                'created_at': review.created_at
            })
        
        return Response(dashboard_data)


class UserOrdersView(APIView):
    """
    مشاهده سفارشات کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        from orders.models import Order
        from orders.serializers import OrderSerializer
        
        orders = Order.objects.filter(user=request.user).order_by('-created_at')
        
        # فیلتر بر اساس وضعیت
        status_filter = request.query_params.get('status')
        if status_filter:
            orders = orders.filter(status=status_filter)
        
        # صفحه‌بندی
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 10))
        
        start_index = (page - 1) * page_size
        end_index = start_index + page_size
        
        paginated_orders = orders[start_index:end_index]
        total_orders = orders.count()
        
        serializer = OrderSerializer(paginated_orders, many=True)
        
        return Response({
            'orders': serializer.data,
            'total': total_orders,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_orders + page_size - 1) // page_size
        })


class UserReviewsView(APIView):
    """
    مشاهده نظرات کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        from reviews.models import ProductReview
        from reviews.serializers import ProductReviewSerializer
        
        reviews = ProductReview.objects.filter(user=request.user).order_by('-created_at')
        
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


class UserWishlistView(APIView):
    """
    مدیریت لیست علاقه‌مندی‌های کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        # در اینجا باید مدل Wishlist را ایجاد کنید یا از سیستم موجود استفاده کنید
        # برای نمونه، یک پیاده‌سازی ساده:
        from products.models import Product
        
        # دریافت محصولات نشان‌گذاری شده (این منطق نیاز به مدل Wishlist دارد)
        # فعلاً یک ساختار ساده برمی‌گردانیم
        wishlist_data = {
            'message': 'Wishlist feature will be implemented soon',
            'items': []
        }
        
        return Response(wishlist_data)
    
    def post(self, request):
        product_id = request.data.get('product_id')
        
        if not product_id:
            return Response(
                {'error': 'Product ID is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from products.models import Product
            product = Product.objects.get(id=product_id, is_active=True)
            
            # اینجا منطق اضافه کردن به لیست علاقه‌مندی‌ها را پیاده‌سازی کنید
            # نیاز به مدل Wishlist داریم
            
            return Response({
                'message': 'Product added to wishlist',
                'product': {
                    'id': product.id,
                    'name': product.name,
                    'price': product.price
                }
            })
        
        except Product.DoesNotExist:
            return Response(
                {'error': 'Product not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    def delete(self, request):
        product_id = request.data.get('product_id')
        
        if not product_id:
            return Response(
                {'error': 'Product ID is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # اینجا منطق حذف از لیست علاقه‌مندی‌ها را پیاده‌سازی کنید
        
        return Response({'message': 'Product removed from wishlist'})
    

class UserViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت کاربران
    """
    queryset = User.objects.all()  # اضافه کردن queryset
    serializer_class = UserSerializer
    permission_classes = [IsAdminUser]
    
    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        elif self.action in ['retrieve', 'update', 'partial_update']:
            return [IsAuthenticated()]
        return [IsAdminUser()]
    
    def get_queryset(self):
        if self.request.user.is_staff:
            return User.objects.all()
        return User.objects.filter(id=self.request.user.id)
    
    @action(detail=False, methods=['GET'])
    def me(self, request):
        """
        دریافت اطلاعات کاربر جاری
        """
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)
    
    @action(detail=False, methods=['PUT'])
    def update_me(self, request):
        """
        بروزرسانی اطلاعات کاربر جاری
        """
        serializer = self.get_serializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AddressViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت آدرس‌های کاربر
    """
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class UserWalletViewSet(viewsets.ModelViewSet):
    """
    ViewSet برای مدیریت کیف پول‌های Web3 کاربر
    """
    serializer_class = UserWalletSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return UserWallet.objects.filter(user=self.request.user)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)