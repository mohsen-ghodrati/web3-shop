from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class ProductReview(models.Model):
    """
    نظرات و امتیازات محصولات
    """
    RATING_CHOICES = [
        (1, '1 Star'),
        (2, '2 Stars'),
        (3, '3 Stars'),
        (4, '4 Stars'),
        (5, '5 Stars'),
    ]
    
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='reviews')
    order_item = models.ForeignKey('orders.OrderItem', on_delete=models.SET_NULL, null=True, blank=True)
    
    # امتیاز و محتوا
    rating = models.IntegerField(choices=RATING_CHOICES, validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=200)
    content = models.TextField()
    
    # تأیید
    is_approved = models.BooleanField(default=False)
    is_verified_purchase = models.BooleanField(default=False)
    
    # مفید بودن
    helpful_count = models.IntegerField(default=0)
    not_helpful_count = models.IntegerField(default=0)
    
    # زمان‌ها
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        unique_together = ['product', 'user', 'order_item']
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product', 'is_approved']),
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['rating']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Review for {self.product.name} by {self.user.email}"
    
    @property
    def total_feedback(self):
        """مجموع بازخوردهای مفید و غیرمفید"""
        return self.helpful_count + self.not_helpful_count
    
    @property
    def helpful_percentage(self):
        """درصد مفید بودن"""
        if self.total_feedback > 0:
            return (self.helpful_count / self.total_feedback) * 100
        return 0


class ReviewMedia(models.Model):
    """
    تصاویر و ویدیوهای مرتبط با نظرات
    """
    MEDIA_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
    ]
    
    review = models.ForeignKey(ProductReview, on_delete=models.CASCADE, related_name='media')
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES, default='image')
    
    # فایل
    file = models.FileField(upload_to='review_media/')
    thumbnail = models.ImageField(upload_to='review_thumbnails/', null=True, blank=True)
    
    # اطلاعات
    caption = models.CharField(max_length=200, blank=True)
    order = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f"{self.media_type} for review #{self.review.id}"


class ReviewHelpful(models.Model):
    """
    ثبت نظر کاربران درباره مفید بودن نظرات
    """
    review = models.ForeignKey(ProductReview, on_delete=models.CASCADE, related_name='helpful_votes')
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='helpful_votes')
    is_helpful = models.BooleanField()
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['review', 'user']
    
    def __str__(self):
        return f"{self.user.email} marked review #{self.review.id} as {'helpful' if self.is_helpful else 'not helpful'}"


class ReviewReport(models.Model):
    """
    گزارش نظرات نامناسب
    """
    REPORT_REASON_CHOICES = [
        ('spam', 'Spam'),
        ('inappropriate', 'Inappropriate Content'),
        ('fake', 'Fake Review'),
        ('offensive', 'Offensive Language'),
        ('other', 'Other'),
    ]
    
    REPORT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('reviewed', 'Reviewed'),
        ('dismissed', 'Dismissed'),
        ('action_taken', 'Action Taken'),
    ]
    
    review = models.ForeignKey(ProductReview, on_delete=models.CASCADE, related_name='reports')
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name='review_reports')
    
    reason = models.CharField(max_length=20, choices=REPORT_REASON_CHOICES)
    description = models.TextField(blank=True)
    
    status = models.CharField(max_length=20, choices=REPORT_STATUS_CHOICES, default='pending')
    admin_note = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['review', 'status']),
            models.Index(fields=['user', 'created_at']),
        ]
    
    def __str__(self):
        return f"Report on review #{self.review.id} by {self.user.email}"