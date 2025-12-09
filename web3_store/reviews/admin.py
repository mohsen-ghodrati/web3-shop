from django.contrib import admin
from django.utils.html import format_html
from .models import ProductReview, ReviewMedia, ReviewHelpful, ReviewReport


class ReviewMediaInline(admin.TabularInline):
    model = ReviewMedia
    extra = 0
    fields = ['media_type', 'file', 'thumbnail', 'caption', 'order']
    readonly_fields = ['created_at']


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = [
        'product', 'user', 'rating', 'title_short',
        'is_approved', 'is_verified_purchase',
        'helpful_count', 'created_at', 'admin_actions'
    ]
    list_filter = [
        'rating', 'is_approved', 'is_verified_purchase',
        'created_at'
    ]
    search_fields = [
        'product__name', 'user__email', 'title', 'content'
    ]
    readonly_fields = [
        'created_at', 'updated_at', 'approved_at',
        'helpful_count', 'not_helpful_count', 'total_feedback'
    ]
    inlines = [ReviewMediaInline]
    fieldsets = (
        ('اطلاعات پایه', {
            'fields': (
                'product', 'user', 'order_item',
                'rating', 'title', 'content'
            )
        }),
        ('وضعیت', {
            'fields': (
                'is_approved', 'is_verified_purchase',
                'approved_at'
            )
        }),
        ('بازخورد', {
            'fields': (
                'helpful_count', 'not_helpful_count',
                'total_feedback', 'helpful_percentage'
            ),
            'classes': ('collapse',)
        }),
        ('زمان‌ها', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def title_short(self, obj):
        return obj.title[:50] + '...' if len(obj.title) > 50 else obj.title
    title_short.short_description = 'عنوان'
    
    def admin_actions(self, obj):
        return format_html(
            '<a href="/admin/reviews/productreview/{}/change/" class="button">ویرایش</a> '
            '<a href="/admin/reviews/productreview/{}/delete/" class="button">حذف</a>',
            obj.id, obj.id
        )
    admin_actions.short_description = 'عملیات'


@admin.register(ReviewReport)
class ReviewReportAdmin(admin.ModelAdmin):
    list_display = [
        'review', 'user', 'reason', 'status',
        'created_at', 'resolved_at'
    ]
    list_filter = ['reason', 'status', 'created_at']
    search_fields = ['review__title', 'user__email', 'description']
    readonly_fields = ['created_at', 'updated_at', 'resolved_at']
    
    def save_model(self, request, obj, form, change):
        if obj.status == 'action_taken' and not obj.resolved_at:
            from django.utils import timezone
            obj.resolved_at = timezone.now()
        super().save_model(request, obj, form, change)