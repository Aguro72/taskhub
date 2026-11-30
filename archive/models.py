import datetime
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

class GroupProfile(models.Model):
    group = models.OneToOneField(
        Group,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    company_name = models.CharField(
        max_length=255,
        help_text="Complete legal/business name for courier sender auto-fill (e.g., FPG Mercantile Insurance Co., Inc.)"
    )
    address = models.TextField(
        help_text="Complete sender address (e.g., Cagayan de Oro City, Misamis Oriental)"
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_groups'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.company_name} ({self.group.name})"


class MonthlyDocument(models.Model):
    YEAR_CHOICES = [(y, str(y)) for y in range(2024, 2031)]

    MONTH_CHOICES = [
        (1, 'January'),
        (2, 'February'),
        (3, 'March'),
        (4, 'April'),
        (5, 'May'),
        (6, 'June'),
        (7, 'July'),
        (8, 'August'),
        (9, 'September'),
        (10, 'October'),
        (11, 'November'),
        (12, 'December'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='monthly_documents',
    )
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='monthly_documents',
    )
    title = models.CharField(max_length=255, default='Receiving Log')
    year = models.PositiveIntegerField(
        choices=YEAR_CHOICES,
        default=datetime.date.today().year,
    )
    month = models.PositiveSmallIntegerField(
        choices=MONTH_CHOICES,
        default=datetime.date.today().month,
    )
    pdf_file = models.FileField(
        upload_to='archive/pdfs/%Y/%m/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf'])],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-year', '-month', '-uploaded_at']

    def __str__(self):
        return f"{self.title} ({self.get_month_display()} {self.year})"


class DocumentPage(models.Model):
    document = models.ForeignKey(
        MonthlyDocument,
        on_delete=models.CASCADE,
        related_name='pages',
    )
    page_number = models.PositiveIntegerField()
    keywords = models.TextField(
        blank=True,
        help_text="Auto-filled if PDF has OCR text, or type OR numbers / client names here.",
    )

    class Meta:
        ordering = ['page_number']
        unique_together = ('document', 'page_number')

    def __str__(self):
        return f"{self.document} - Page {self.page_number}"


# ==========================================
# UNIVERSAL SUBSCRIPTION & ACCESS BLUEPRINT
# ==========================================

class Product(models.Model):
    BILLING_CHOICES = [
        ('free', 'Free'),
        ('permanent', 'Permanent (One-Time)'),
        ('timed_pass', 'Timed Pass'),
        ('monthly', 'Monthly Subscription'),
    ]

    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)
    billing_type = models.CharField(
        max_length=20,
        choices=BILLING_CHOICES,
        default='free',
    )
    duration_days = models.PositiveIntegerField(
        default=30,
        help_text="Used for 'timed_pass' (e.g., 7) or 'monthly' (e.g., 30). Ignored for free/permanent.",
    )
    trial_days = models.PositiveIntegerField(
        default=0,
        help_text="Set > 0 to grant an automatic free trial on the user's first visit.",
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    qr_code = models.ImageField(
        upload_to='archive/qr_codes/',
        blank=True,
        null=True,
        help_text="Upload your GCash or Maya QR code image (stored on Cloudflare R2).",
    )

    def __str__(self):
        return f"{self.name} ({self.get_billing_type_display()})"


class UserProductAccess(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='product_access',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='user_access',
    )
    is_paid = models.BooleanField(default=False)
    trial_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'product')
        verbose_name_plural = "User Product Accesses"

    @property
    def has_active_access(self):
        now = timezone.now()

        if self.product.billing_type == 'free':
            return True

        if self.product.billing_type == 'permanent' and self.is_paid:
            return True

        if self.expires_at and self.expires_at > now:
            return True

        return False

    def start_trial(self):
        """Activates a one-time free trial if the product offers one."""
        if not self.trial_used and self.product.trial_days > 0:
            self.trial_used = True
            self.expires_at = timezone.now() + timedelta(days=self.product.trial_days)
            self.save()
            return True
        return False

    def grant_access(self, payment_reference=None):
        """Called by the payment webhook upon successful payment."""
        now = timezone.now()
        self.is_paid = True
        if payment_reference:
            self.payment_reference = payment_reference

        if self.product.billing_type == 'permanent':
            self.expires_at = None
        elif self.product.billing_type in ('timed_pass', 'monthly'):
            base_time = self.expires_at if (self.expires_at and self.expires_at > now) else now
            days = 30 if self.product.billing_type == 'monthly' else self.product.duration_days
            self.expires_at = base_time + timedelta(days=days)

        self.save()

    def __str__(self):
        status = "Active" if self.has_active_access else "Expired/Locked"
        return f"{self.user.username} -> {self.product.slug} [{status}]"





class QRPaymentClaim(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending SMS Match'),
        ('VERIFIED', 'Verified & Unlocked'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='qr_payment_claims',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='qr_payment_claims',
    )
    reference_number = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    matched_sms = models.OneToOneField(
        'sms_inbox.ReceivedSMS',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='qr_claim',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} | {self.product.slug} | Ref: {self.reference_number} [{self.status}]"
