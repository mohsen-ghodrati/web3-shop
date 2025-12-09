from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.db.models import Count, Sum, Avg, Max, Min, F, Q
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth, TruncYear
from django.utils import timezone
from datetime import timedelta
import json

from .models import PageView, ProductView, UserActivity, SalesAnalytics, SearchAnalytics
from .serializers import (
    PageViewSerializer, ProductViewSerializer,
    UserActivitySerializer, SalesAnalyticsSerializer,
    SearchAnalyticsSerializer
)
from products.models import Product
from orders.models import Order, OrderItem
from users.models import User

import csv
from django.http import HttpResponse
from django.db.models import Prefetch


class RecordPageViewView(APIView):
    """
    ثبت بازدید صفحه
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = PageViewSerializer(data=request.data)
        if serializer.is_valid():
            # تنظیم اطلاعات کاربر
            if request.user.is_authenticated:
                serializer.validated_data['user'] = request.user
            
            # ذخیره بازدید
            serializer.save()
            
            return Response({'status': 'success'}, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PageViewStatsView(APIView):
    """
    آمار بازدید صفحات
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # پارامترهای تاریخ
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # فیلتر تاریخ
        page_views = PageView.objects.all()
        
        if start_date:
            page_views = page_views.filter(created_at__gte=start_date)
        
        if end_date:
            page_views = page_views.filter(created_at__lte=end_date)
        
        # آمار کلی
        total_views = page_views.count()
        unique_visitors = page_views.values('session_id').distinct().count()
        registered_users = page_views.filter(user__isnull=False).values('user').distinct().count()
        
        # صفحات پربازدید
        popular_pages = page_views.values('path').annotate(
            views=Count('id'),
            unique_visitors=Count('session_id', distinct=True)
        ).order_by('-views')[:10]
        
        # آمار جغرافیایی
        geographic_stats = page_views.exclude(country='').values('country').annotate(
            views=Count('id'),
            visitors=Count('session_id', distinct=True)
        ).order_by('-views')[:10]
        
        # آمار دستگاه‌ها
        device_stats = page_views.values('device_type').annotate(
            views=Count('id')
        ).order_by('-views')
        
        return Response({
            'period': {
                'start_date': start_date,
                'end_date': end_date or timezone.now().date().isoformat()
            },
            'overview': {
                'total_views': total_views,
                'unique_visitors': unique_visitors,
                'registered_users': registered_users,
                'avg_views_per_visitor': total_views / unique_visitors if unique_visitors > 0 else 0
            },
            'popular_pages': list(popular_pages),
            'geographic_stats': list(geographic_stats),
            'device_stats': list(device_stats)
        })


class RecordProductViewView(APIView):
    """
    ثبت بازدید محصول
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = ProductViewSerializer(data=request.data)
        if serializer.is_valid():
            # تنظیم اطلاعات کاربر
            if request.user.is_authenticated:
                serializer.validated_data['user'] = request.user
            
            product_id = request.data.get('product')
            if product_id:
                try:
                    product = Product.objects.get(id=product_id)
                    serializer.validated_data['product'] = product
                except Product.DoesNotExist:
                    pass
            
            # ذخیره بازدید
            serializer.save()
            
            return Response({'status': 'success'}, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductViewStatsView(APIView):
    """
    آمار بازدید محصولات
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # پارامترهای تاریخ
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        product_id = request.query_params.get('product_id')
        
        # فیلترها
        product_views = ProductView.objects.all()
        
        if start_date:
            product_views = product_views.filter(created_at__gte=start_date)
        
        if end_date:
            product_views = product_views.filter(created_at__lte=end_date)
        
        if product_id:
            product_views = product_views.filter(product_id=product_id)
        
        # آمار کلی
        total_views = product_views.count()
        unique_visitors = product_views.values('session_id').distinct().count()
        avg_duration = product_views.aggregate(avg=Avg('duration'))['avg'] or 0
        
        # محصولات پربازدید
        popular_products = product_views.values(
            'product__id', 'product__name', 'product__sku'
        ).annotate(
            views=Count('id'),
            unique_visitors=Count('session_id', distinct=True),
            avg_duration=Avg('duration')
        ).order_by('-views')[:10]
        
        # منبع ترافیک
        traffic_sources = product_views.exclude(source='').values('source').annotate(
            views=Count('id'),
            conversions=Count('id', filter=Q(duration__gt=30))  # فرض: بازدید طولانی = تبدیل
        ).order_by('-views')
        
        return Response({
            'period': {
                'start_date': start_date,
                'end_date': end_date or timezone.now().date().isoformat()
            },
            'overview': {
                'total_views': total_views,
                'unique_visitors': unique_visitors,
                'avg_duration': avg_duration
            },
            'popular_products': list(popular_products),
            'traffic_sources': list(traffic_sources)
        })


class TopProductsView(APIView):
    """
    محصولات برتر (پربازدید و پرفروش)
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        period = request.query_params.get('period', '7days')  # 7days, 30days, 90days
        
        # محاسبه تاریخ شروع بر اساس دوره
        now = timezone.now()
        if period == '7days':
            start_date = now - timedelta(days=7)
        elif period == '30days':
            start_date = now - timedelta(days=30)
        elif period == '90days':
            start_date = now - timedelta(days=90)
        else:
            start_date = now - timedelta(days=7)
        
        # محصولات پربازدید
        viewed_products = ProductView.objects.filter(
            created_at__gte=start_date
        ).values(
            'product__id', 'product__name'
        ).annotate(
            views=Count('id'),
            avg_duration=Avg('duration')
        ).order_by('-views')[:20]
        
        # محصولات پرفروش
        sold_products = OrderItem.objects.filter(
            order__created_at__gte=start_date,
            order__status='delivered'
        ).values(
            'product__id', 'product__name'
        ).annotate(
            units_sold=Sum('quantity'),
            revenue=Sum(F('quantity') * F('unit_price'))
        ).order_by('-revenue')[:20]
        
        # تبدیل به لیست
        viewed_list = list(viewed_products)
        sold_list = list(sold_products)
        
        return Response({
            'period': period,
            'start_date': start_date,
            'end_date': now,
            'most_viewed': viewed_list,
            'best_selling': sold_list
        })


class RecordUserActivityView(APIView):
    """
    ثبت فعالیت کاربر
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        serializer = UserActivitySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response({'status': 'success'}, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserActivityStatsView(APIView):
    """
    آمار فعالیت کاربران
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # پارامترهای تاریخ
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        # فیلتر تاریخ
        activities = UserActivity.objects.all()
        
        if start_date:
            activities = activities.filter(created_at__gte=start_date)
        
        if end_date:
            activities = activities.filter(created_at__lte=end_date)
        
        # آمار کلی
        total_activities = activities.count()
        active_users = activities.values('user').distinct().count()
        
        # فعالیت‌های پرتکرار
        popular_activities = activities.values('activity_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        # فعالیت‌های روزانه
        daily_activity = activities.annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            count=Count('id'),
            users=Count('user', distinct=True)
        ).order_by('date')
        
        # کاربران فعال
        active_users_list = activities.values(
            'user__id', 'user__email', 'user__username'
        ).annotate(
            activity_count=Count('id'),
            last_activity=Max('created_at')
        ).order_by('-activity_count')[:20]
        
        return Response({
            'period': {
                'start_date': start_date,
                'end_date': end_date or timezone.now().date().isoformat()
            },
            'overview': {
                'total_activities': total_activities,
                'active_users': active_users,
                'avg_activities_per_user': total_activities / active_users if active_users > 0 else 0
            },
            'popular_activities': list(popular_activities),
            'daily_activity': list(daily_activity),
            'most_active_users': list(active_users_list)
        })


class DailySalesView(APIView):
    """
    فروش روزانه
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        days = int(request.query_params.get('days', 30))
        
        start_date = timezone.now() - timedelta(days=days)
        
        # سفارشات روزانه
        daily_sales = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            orders=Count('id'),
            revenue=Sum('total'),
            avg_order_value=Avg('total'),
            items_sold=Sum('items__quantity')
        ).order_by('date')
        
        # آمار کلی
        total_orders = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).count()
        
        total_revenue = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).aggregate(total=Sum('total'))['total'] or 0
        
        return Response({
            'period': {
                'days': days,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'overview': {
                'total_orders': total_orders,
                'total_revenue': total_revenue,
                'avg_daily_revenue': total_revenue / days if days > 0 else 0
            },
            'daily_sales': list(daily_sales)
        })


class WeeklySalesView(APIView):
    """
    فروش هفتگی
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        weeks = int(request.query_params.get('weeks', 12))
        
        start_date = timezone.now() - timedelta(weeks=weeks)
        
        # سفارشات هفتگی
        weekly_sales = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).annotate(
            week=TruncWeek('created_at')
        ).values('week').annotate(
            orders=Count('id'),
            revenue=Sum('total'),
            avg_order_value=Avg('total')
        ).order_by('week')
        
        return Response({
            'period': {
                'weeks': weeks,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'weekly_sales': list(weekly_sales)
        })


class MonthlySalesView(APIView):
    """
    فروش ماهانه
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        months = int(request.query_params.get('months', 12))
        
        start_date = timezone.now() - timedelta(days=months*30)
        
        # سفارشات ماهانه
        monthly_sales = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).annotate(
            month=TruncMonth('created_at')
        ).values('month').annotate(
            orders=Count('id'),
            revenue=Sum('total'),
            avg_order_value=Avg('total'),
            new_customers=Count('user', distinct=True, filter=Q(user__date_joined__month=F('created_at__month')))
        ).order_by('month')
        
        return Response({
            'period': {
                'months': months,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'monthly_sales': list(monthly_sales)
        })


class YearlySalesView(APIView):
    """
    فروش سالانه
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        years = int(request.query_params.get('years', 3))
        
        start_date = timezone.now() - timedelta(days=years*365)
        
        # سفارشات سالانه
        yearly_sales = Order.objects.filter(
            created_at__gte=start_date,
            payment_status='paid'
        ).annotate(
            year=TruncYear('created_at')
        ).values('year').annotate(
            orders=Count('id'),
            revenue=Sum('total'),
            avg_order_value=Avg('total'),
            customers=Count('user', distinct=True)
        ).order_by('year')
        
        return Response({
            'period': {
                'years': years,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'yearly_sales': list(yearly_sales)
        })


class SalesComparisonView(APIView):
    """
    مقایسه فروش دوره‌های مختلف
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        period1 = request.query_params.get('period1', 'current_month')
        period2 = request.query_params.get('period2', 'previous_month')
        
        now = timezone.now()
        
        # تعریف دوره‌ها
        periods = {
            'today': {
                'start': now.replace(hour=0, minute=0, second=0, microsecond=0),
                'end': now
            },
            'yesterday': {
                'start': (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0),
                'end': now.replace(hour=0, minute=0, second=0, microsecond=0)
            },
            'current_week': {
                'start': now - timedelta(days=now.weekday()),
                'end': now
            },
            'previous_week': {
                'start': now - timedelta(days=now.weekday() + 7),
                'end': now - timedelta(days=now.weekday())
            },
            'current_month': {
                'start': now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
                'end': now
            },
            'previous_month': {
                'start': (now.replace(day=1) - timedelta(days=1)).replace(day=1, hour=0, minute=0, second=0, microsecond=0),
                'end': now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            }
        }
        
        # محاسبه آمار برای هر دوره
        def get_period_stats(period_name):
            period = periods.get(period_name)
            if not period:
                return None
            
            orders = Order.objects.filter(
                created_at__gte=period['start'],
                created_at__lte=period['end'],
                payment_status='paid'
            )
            
            return {
                'period': period_name,
                'start': period['start'],
                'end': period['end'],
                'orders_count': orders.count(),
                'total_revenue': orders.aggregate(total=Sum('total'))['total'] or 0,
                'avg_order_value': orders.aggregate(avg=Avg('total'))['avg'] or 0,
                'customers_count': orders.values('user').distinct().count()
            }
        
        stats1 = get_period_stats(period1)
        stats2 = get_period_stats(period2)
        
        if not stats1 or not stats2:
            return Response(
                {'error': 'دوره نامعتبر'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # محاسبه تغییرات
        def calculate_change(current, previous):
            if previous == 0:
                return 0
            return ((current - previous) / previous) * 100
        
        comparison = {
            'period1': stats1,
            'period2': stats2,
            'comparison': {
                'orders_change': calculate_change(stats1['orders_count'], stats2['orders_count']),
                'revenue_change': calculate_change(stats1['total_revenue'], stats2['total_revenue']),
                'avg_order_value_change': calculate_change(stats1['avg_order_value'], stats2['avg_order_value']),
                'customers_change': calculate_change(stats1['customers_count'], stats2['customers_count'])
            }
        }
        
        return Response(comparison)


class RecordSearchView(APIView):
    """
    ثبت جستجو
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = SearchAnalyticsSerializer(data=request.data)
        if serializer.is_valid():
            # تنظیم اطلاعات کاربر
            if request.user.is_authenticated:
                serializer.validated_data['user'] = request.user
            
            # ذخیره جستجو
            serializer.save()
            
            return Response({'status': 'success'}, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PopularSearchesView(APIView):
    """
    جستجوهای محبوب
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        days = int(request.query_params.get('days', 30))
        
        start_date = timezone.now() - timedelta(days=days)
        
        # جستجوهای محبوب
        popular_searches = SearchAnalytics.objects.filter(
            created_at__gte=start_date
        ).exclude(
            query=''
        ).values('query').annotate(
            searches=Count('id'),
            results_avg=Avg('results_count'),
            conversion_count=Count('id', filter=Q(conversion=True))
        ).order_by('-searches')[:20]
        
        # جستجوهای بدون نتیجه
        no_result_searches = SearchAnalytics.objects.filter(
            created_at__gte=start_date,
            results_count=0
        ).exclude(
            query=''
        ).values('query').annotate(
            searches=Count('id')
        ).order_by('-searches')[:10]
        
        return Response({
            'period': {
                'days': days,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'popular_searches': list(popular_searches),
            'no_result_searches': list(no_result_searches)
        })


class SearchConversionView(APIView):
    """
    نرخ تبدیل جستجو
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        days = int(request.query_params.get('days', 30))
        
        start_date = timezone.now() - timedelta(days=days)
        
        # آمار تبدیل
        search_stats = SearchAnalytics.objects.filter(
            created_at__gte=start_date
        ).exclude(
            query=''
        ).aggregate(
            total_searches=Count('id'),
            total_conversions=Count('id', filter=Q(conversion=True)),
            avg_results=Avg('results_count')
        )
        
        # محاسبه نرخ تبدیل
        total_searches = search_stats['total_searches'] or 0
        total_conversions = search_stats['total_conversions'] or 0
        conversion_rate = (total_conversions / total_searches * 100) if total_searches > 0 else 0
        
        # جستجوهای با بالاترین نرخ تبدیل
        high_conversion_searches = SearchAnalytics.objects.filter(
            created_at__gte=start_date,
            conversion=True
        ).exclude(
            query=''
        ).values('query').annotate(
            searches=Count('id'),
            conversions=Count('id', filter=Q(conversion=True))
        ).order_by('-conversions')[:10]
        
        return Response({
            'period': {
                'days': days,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'overview': {
                'total_searches': total_searches,
                'total_conversions': total_conversions,
                'conversion_rate': conversion_rate,
                'avg_results_per_search': search_stats['avg_results'] or 0
            },
            'high_conversion_searches': list(high_conversion_searches)
        })


class UserStatsView(APIView):
    """
    آمار کاربران
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # آمار کلی کاربران
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        new_users_today = User.objects.filter(
            date_joined__date=timezone.now().date()
        ).count()
        
        # کاربران بر اساس نوع
        user_types = {
            'regular': User.objects.filter(is_staff=False, is_superuser=False).count(),
            'staff': User.objects.filter(is_staff=True).count(),
            'superuser': User.objects.filter(is_superuser=True).count()
        }
        
        # کاربران تأیید شده
        verified_stats = {
            'email_verified': User.objects.filter(email_verified=True).count(),
            'phone_verified': User.objects.filter(phone_verified=True).count(),
            'web3_verified': User.objects.filter(web3_address_verified=True).count()
        }
        
        # ثبت‌نام روزانه (30 روز اخیر)
        daily_registrations = User.objects.filter(
            date_joined__gte=timezone.now() - timedelta(days=30)
        ).annotate(
            date=TruncDate('date_joined')
        ).values('date').annotate(
            count=Count('id')
        ).order_by('date')
        
        return Response({
            'overview': {
                'total_users': total_users,
                'active_users': active_users,
                'new_users_today': new_users_today,
                'inactive_users': total_users - active_users
            },
            'user_types': user_types,
            'verification_stats': verified_stats,
            'daily_registrations': list(daily_registrations)
        })


class UserRetentionView(APIView):
    """
    نرخ حفظ کاربران
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # کاربرانی که در 30 روز اخیر ثبت‌نام کرده‌اند و فعال بوده‌اند
        thirty_days_ago = timezone.now() - timedelta(days=30)
        
        new_users = User.objects.filter(
            date_joined__gte=thirty_days_ago
        )
        
        # کاربرانی که در هفته گذشته لاگین کرده‌اند
        active_new_users = new_users.filter(
            last_login__gte=timezone.now() - timedelta(days=7)
        ).count()
        
        # نرخ حفظ کاربران جدید
        retention_rate = (active_new_users / new_users.count() * 100) if new_users.count() > 0 else 0
        
        # فعالیت کاربران بر اساس گروه‌های ثبت‌نام
        cohort_data = []
        for i in range(4):  # 4 هفته اخیر
            week_start = timezone.now() - timedelta(weeks=i+1)
            week_end = timezone.now() - timedelta(weeks=i)
            
            cohort_users = User.objects.filter(
                date_joined__gte=week_start,
                date_joined__lt=week_end
            )
            
            active_in_cohort = cohort_users.filter(
                last_login__gte=timezone.now() - timedelta(days=7)
            ).count()
            
            cohort_data.append({
                'week': f'Week {i+1}',
                'start_date': week_start,
                'end_date': week_end,
                'total_users': cohort_users.count(),
                'active_users': active_in_cohort,
                'retention_rate': (active_in_cohort / cohort_users.count() * 100) if cohort_users.count() > 0 else 0
            })
        
        return Response({
            'retention_rate': retention_rate,
            'new_users_count': new_users.count(),
            'active_new_users': active_new_users,
            'cohort_analysis': cohort_data
        })


class UserGeographicView(APIView):
    """
    آمار جغرافیایی کاربران
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # از آدرس‌های کاربران استفاده می‌کنیم
        from users.models import Address
        
        # کاربران بر اساس کشور
        users_by_country = Address.objects.values('country').annotate(
            user_count=Count('user', distinct=True)
        ).exclude(country='').order_by('-user_count')[:20]
        
        # کاربران بر اساس شهر (برای کشور اصلی)
        main_country = 'Iran'  # می‌توانید دینامیک کنید
        users_by_city = Address.objects.filter(
            country=main_country
        ).values('city').annotate(
            user_count=Count('user', distinct=True)
        ).exclude(city='').order_by('-user_count')[:10]
        
        return Response({
            'users_by_country': list(users_by_country),
            'users_by_city': list(users_by_city),
            'main_country': main_country
        })


class ProductPerformanceView(APIView):
    """
    عملکرد محصولات
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        days = int(request.query_params.get('days', 30))
        
        start_date = timezone.now() - timedelta(days=days)
        
        # محصولات با بهترین عملکرد
        product_performance = Product.objects.filter(is_active=True).annotate(
            views_count=Count('views', filter=Q(views__created_at__gte=start_date)),
            orders_count=Count('order_items', filter=Q(order_items__order__created_at__gte=start_date)),
            revenue=Sum(
                F('order_items__quantity') * F('order_items__unit_price'),
                filter=Q(order_items__order__created_at__gte=start_date)
            ),
            avg_rating=Avg('reviews__rating', filter=Q(reviews__is_approved=True))
        ).order_by('-revenue')[:20]
        
        # تبدیل به لیست قابل بازگشت
        performance_list = []
        for product in product_performance:
            performance_list.append({
                'id': product.id,
                'name': product.name,
                'sku': product.sku,
                'views': product.views_count or 0,
                'orders': product.orders_count or 0,
                'revenue': product.revenue or 0,
                'avg_rating': product.avg_rating or 0,
                'conversion_rate': (product.orders_count / product.views_count * 100) if product.views_count > 0 else 0
            })
        
        return Response({
            'period': {
                'days': days,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'product_performance': performance_list
        })


class InventoryAnalyticsView(APIView):
    """
    تحلیل موجودی
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # محصولات با موجودی کم
        low_stock_products = Product.objects.filter(
            track_inventory=True,
            inventory_quantity__lte=F('low_stock_threshold'),
            inventory_quantity__gt=0,
            is_active=True
        ).values(
            'id', 'name', 'sku',
            'inventory_quantity', 'low_stock_threshold'
        ).order_by('inventory_quantity')[:20]
        
        # محصولات تمام شده
        out_of_stock_products = Product.objects.filter(
            track_inventory=True,
            inventory_quantity=0,
            is_active=True
        ).values(
            'id', 'name', 'sku'
        ).count()
        
        # محصولات با موجودی بالا
        high_stock_products = Product.objects.filter(
            track_inventory=True,
            inventory_quantity__gt=100,
            is_active=True
        ).values(
            'id', 'name', 'sku', 'inventory_quantity'
        ).order_by('-inventory_quantity')[:10]
        
        # ارزش کل موجودی
        total_inventory_value = Product.objects.filter(
            track_inventory=True,
            is_active=True
        ).aggregate(
            total_value=Sum(F('inventory_quantity') * F('cost_price'))
        )['total_value'] or 0
        
        return Response({
            'inventory_summary': {
                'total_inventory_value': total_inventory_value,
                'low_stock_count': len(low_stock_products),
                'out_of_stock_count': out_of_stock_products,
                'high_stock_count': len(high_stock_products)
            },
            'low_stock_products': list(low_stock_products),
            'high_stock_products': list(high_stock_products)
        })


class Web3StatsView(APIView):
    """
    آمار Web3
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        from users.models import UserWallet
        
        # کیف پول‌های متصل
        connected_wallets = UserWallet.objects.filter(verified=True).count()
        
        # کاربران با کیف پول تأیید شده
        web3_users = User.objects.filter(web3_address_verified=True).count()
        
        # تراکنش‌های Web3
        from payments.models import Payment
        web3_payments = Payment.objects.filter(method='crypto', status='completed')
        
        web3_stats = {
            'connected_wallets': connected_wallets,
            'web3_users': web3_users,
            'total_web3_payments': web3_payments.count(),
            'web3_revenue': web3_payments.aggregate(total=Sum('amount'))['total'] or 0,
            'avg_web3_payment': web3_payments.aggregate(avg=Avg('amount'))['avg'] or 0
        }
        
        # کیف پول‌ها بر اساس نوع
        wallets_by_type = UserWallet.objects.values('wallet_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        return Response({
            'web3_stats': web3_stats,
            'wallets_by_type': list(wallets_by_type)
        })


class Web3TransactionsView(APIView):
    """
    تراکنش‌های Web3
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        from payments.models import Payment
        
        days = int(request.query_params.get('days', 30))
        start_date = timezone.now() - timedelta(days=days)
        
        # تراکنش‌های Web3
        web3_transactions = Payment.objects.filter(
            method='crypto',
            created_at__gte=start_date
        ).order_by('-created_at')
        
        # آمار بر اساس رمزارز
        by_currency = web3_transactions.values('crypto_currency').annotate(
            count=Count('id'),
            total_amount=Sum('crypto_amount'),
            total_revenue=Sum('amount')
        ).order_by('-total_revenue')
        
        # تراکنش‌های روزانه
        daily_transactions = web3_transactions.annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            count=Count('id'),
            total_revenue=Sum('amount')
        ).order_by('date')
        
        return Response({
            'period': {
                'days': days,
                'start_date': start_date,
                'end_date': timezone.now()
            },
            'by_currency': list(by_currency),
            'daily_transactions': list(daily_transactions),
            'total_transactions': web3_transactions.count(),
            'total_revenue': web3_transactions.aggregate(total=Sum('amount'))['total'] or 0
        })


class NFTAnalyticsView(APIView):
    """
    آمار NFTها
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        from products.models import Product
        
        # محصولات NFT
        nft_products = Product.objects.filter(is_nft=True, is_active=True)
        
        # NFTهای فروخته شده
        from orders.models import OrderItem
        sold_nfts = OrderItem.objects.filter(
            is_nft=True,
            order__status='delivered'
        )
        
        nft_stats = {
            'total_nft_products': nft_products.count(),
            'sold_nfts': sold_nfts.count(),
            'nft_revenue': sold_nfts.aggregate(total=Sum(F('quantity') * F('unit_price')))['total'] or 0,
            'avg_nft_price': sold_nfts.aggregate(avg=Avg('unit_price'))['avg'] or 0
        }
        
        # NFTها بر اساس بلاکچین
        nfts_by_blockchain = nft_products.values('blockchain').annotate(
            count=Count('id'),
            avg_price=Avg('price')
        ).order_by('-count')
        
        return Response({
            'nft_stats': nft_stats,
            'nfts_by_blockchain': list(nfts_by_blockchain)
        })

# ==================== EXPORT VIEWS ====================

class ExportSalesDataView(APIView):
    """
    خروجی داده‌های فروش
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        # پارامترها
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        format_type = request.query_params.get('format', 'csv')
        
        # فیلتر سفارشات
        orders = Order.objects.filter(payment_status='paid')
        
        if start_date:
            orders = orders.filter(created_at__gte=start_date)
        
        if end_date:
            orders = orders.filter(created_at__lte=end_date)
        
        if format_type == 'csv':
            return self.export_to_csv(orders)
        elif format_type == 'json':
            return self.export_to_json(orders)
        else:
            return Response(
                {'error': 'فرمت نامعتبر. فقط csv و json پشتیبانی می‌شوند.'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def export_to_csv(self, orders):
        """خروجی CSV"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="sales_data.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'Order Number', 'Date', 'Customer Email', 'Customer Name',
            'Status', 'Payment Status', 'Subtotal', 'Tax', 'Shipping',
            'Discount', 'Total', 'Payment Method', 'Items Count'
        ])
        
        for order in orders:
            customer_name = f"{order.user.first_name} {order.user.last_name}" if order.user else ""
            
            writer.writerow([
                order.order_number,
                order.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                order.customer_email,
                customer_name,
                order.get_status_display(),
                order.get_payment_status_display(),
                order.subtotal,
                order.tax_amount,
                order.shipping_cost,
                order.discount_amount,
                order.total,
                order.get_payment_method_display(),
                order.items.count()
            ])
        
        return response
    
    def export_to_json(self, orders):
        """خروجی JSON"""
        from django.core import serializers
        data = serializers.serialize('json', orders)
        return HttpResponse(data, content_type='application/json')


class ExportUserDataView(APIView):
    """
    خروجی داده‌های کاربران
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        format_type = request.query_params.get('format', 'csv')
        
        users = User.objects.all()
        
        if format_type == 'csv':
            return self.export_users_to_csv(users)
        elif format_type == 'json':
            return self.export_users_to_json(users)
        else:
            return Response(
                {'error': 'فرمت نامعتبر. فقط csv و json پشتیبانی می‌شوند.'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def export_users_to_csv(self, users):
        """خروجی CSV کاربران"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="users_data.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'ID', 'Email', 'Username', 'First Name', 'Last Name',
            'Phone', 'Date Joined', 'Last Login', 'Is Active',
            'Is Staff', 'Email Verified', 'Web3 Address', 'Balance'
        ])
        
        for user in users:
            writer.writerow([
                user.id,
                user.email,
                user.username,
                user.first_name or '',
                user.last_name or '',
                user.phone or '',
                user.date_joined.strftime('%Y-%m-%d %H:%M:%S'),
                user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else '',
                'Yes' if user.is_active else 'No',
                'Yes' if user.is_staff else 'No',
                'Yes' if user.email_verified else 'No',
                user.web3_address or '',
                user.balance
            ])
        
        return response
    
    def export_users_to_json(self, users):
        """خروجی JSON کاربران"""
        from django.core import serializers
        data = serializers.serialize('json', users)
        return HttpResponse(data, content_type='application/json')


class ExportProductDataView(APIView):
    """
    خروجی داده‌های محصولات
    """
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        format_type = request.query_params.get('format', 'csv')
        
        products = Product.objects.filter(is_active=True)
        
        if format_type == 'csv':
            return self.export_products_to_csv(products)
        elif format_type == 'json':
            return self.export_products_to_json(products)
        else:
            return Response(
                {'error': 'فرمت نامعتبر. فقط csv و json پشتیبانی می‌شوند.'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def export_products_to_csv(self, products):
        """خروجی CSV محصولات"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="products_data.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'ID', 'SKU', 'Name', 'Description', 'Price',
            'Compare Price', 'Cost Price', 'Inventory',
            'Low Stock Threshold', 'Is Active', 'Is Featured',
            'Is NFT', 'NFT Address', 'Token ID', 'Blockchain',
            'Brand', 'Categories', 'Created At'
        ])
        
        for product in products:
            categories = ', '.join([cat.name for cat in product.categories.all()])
            brand = product.brand.name if product.brand else ''
            
            writer.writerow([
                product.id,
                product.sku,
                product.name,
                product.description[:100] + '...' if len(product.description) > 100 else product.description,
                product.price,
                product.compare_at_price or '',
                product.cost_price or '',
                product.inventory_quantity,
                product.low_stock_threshold,
                'Yes' if product.is_active else 'No',
                'Yes' if product.is_featured else 'No',
                'Yes' if product.is_nft else 'No',
                product.nft_address or '',
                product.token_id or '',
                product.blockchain,
                brand,
                categories,
                product.created_at.strftime('%Y-%m-%d %H:%M:%S')
            ])
        
        return response
    
    def export_products_to_json(self, products):
        """خروجی JSON محصولات"""
        from django.core import serializers
        data = serializers.serialize('json', products)
        return HttpResponse(data, content_type='application/json')