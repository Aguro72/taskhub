import datetime
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError

from django.db.models.signals import post_save
from django.dispatch import receiver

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

    TITLE_CHOICES = [
        ('Receiving Copy', 'Receiving Copy'),
        ('JRS Waybill', 'JRS Waybill'),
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
    title = models.CharField(
        max_length=255,
        choices=TITLE_CHOICES,
    )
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

from django.core.exceptions import ValidationError


class Product(models.Model):
    BILLING_CHOICES = [
        ('free', 'Free'),
        ('permanent', 'Permanent (One-Time)'),
        ('timed_pass', 'Timed Pass'),
        ('monthly', 'Monthly Subscription'),
    ]

    name = models.CharField(
        max_length=150,
        help_text="Service title (e.g., 'Courier + Archive' or 'Courier Logistics').",
    )
    service_slug = models.SlugField(
        help_text="Auto-copied from Name, or pick an existing service slug from the dropdown.",
    )
    plan_name = models.CharField(
        max_length=150,
        help_text="Custom plan title shown on the card (e.g., '1-Day Free Trial', '7-Day Pass', 'Monthly').",
    )
    billing_type = models.CharField(
        max_length=20,
        choices=BILLING_CHOICES,
    )
    duration_days = models.PositiveIntegerField(
        default=30,
        help_text="Number of days access lasts (e.g., 1 for trial, 7 for weekly, 30 for monthly).",
    )
    trial_days = models.PositiveIntegerField(
        default=0,
        help_text="Set equal to Duration days for a free trial; keep 0 for paid plans.",
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    qr_code = models.ImageField(
        upload_to='archive/qr_codes/',
        blank=True,
        null=True,
        help_text="Upload your GCash or Maya QR code image (stored on Cloudflare R2).",
    )

    class Meta:
        ordering = ['service_slug', 'price', 'duration_days']

    def clean(self):
        if self.billing_type == 'free':
            self.duration_days = 0
            self.trial_days = 0
            self.price = 0.00
        elif self.billing_type == 'permanent':
            self.duration_days = 0
            if self.trial_days > 0:
                raise ValidationError({'trial_days': "Permanent plans must have Trial days set to 0."})
            if self.price <= 0:
                raise ValidationError({'price': "Permanent plans must have a price greater than ₱0.00."})
        elif self.billing_type in ('timed_pass', 'monthly'):
            if self.duration_days <= 0:
                raise ValidationError({'duration_days': "Duration days must be greater than 0."})
            if self.trial_days > 0 and self.trial_days != self.duration_days:
                raise ValidationError({'trial_days': "For a trial plan, Trial days must equal Duration days."})
            if self.trial_days == 0 and self.price <= 0:
                raise ValidationError({'price': "Paid plans must have a price greater than ₱0.00."})

    def __str__(self):
        return f"{self.name} ({self.service_slug})"


class UserProductAccess(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='product_access',
    )
    service_slug = models.SlugField(
        help_text="Matches Product.service_slug so the user stays on ONE row per service.",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='user_access',
    )
    is_paid = models.BooleanField(default=False)
    trial_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'service_slug')
        verbose_name_plural = "User Product Accesses"

    @property
    def has_active_access(self):
        now = timezone.now()
        if self.user.username == "demo":
            five_min_cap = self.updated_at + timedelta(minutes=5)
            if self.expires_at is None or self.expires_at > five_min_cap:
                UserProductAccess.objects.filter(pk=self.pk).update(
                    expires_at=five_min_cap,
                    trial_used=False,
                )
                self.expires_at = five_min_cap
                self.trial_used = False

            # Ensure permanent plans also expire after 5 minutes for 'demo'
            if self.expires_at and self.expires_at <= now:
                if self.is_paid or self.trial_used:
                    UserProductAccess.objects.filter(pk=self.pk).update(
                        is_paid=False,
                        trial_used=False,
                    )
                    self.is_paid = False
                    self.trial_used = False
                return False

        now = timezone.now()
        if self.product and self.product.billing_type == 'free':
            return True
        if self.product and self.product.billing_type == 'permanent' and self.is_paid:
            return True
        if self.expires_at and self.expires_at > now:
            return True
        return False

    def start_trial(self, trial_product=None):
        days = (trial_product.trial_days or trial_product.duration_days) if trial_product else 1
        if not self.trial_used and days > 0:
            if trial_product:
                self.product = trial_product
            self.trial_used = True
            self.is_paid = False
            self.expires_at = timezone.now() + timedelta(days=days)
            self.save()
            return True
        return False

    def grant_access(self, paid_product=None, payment_reference=None):
        now = timezone.now()
        was_unpaid_trial = not self.is_paid

        if paid_product:
            self.product = paid_product
        self.is_paid = True

        if payment_reference:
            self.payment_reference = payment_reference

        if self.product and self.product.billing_type == 'permanent':
            self.expires_at = None
        else:
            base_time = now if (was_unpaid_trial or not self.expires_at or self.expires_at <= now) else self.expires_at
            days = 30 if (self.product and self.product.billing_type == 'monthly') else (
                self.product.duration_days if self.product else 30
            )
            self.expires_at = base_time + timedelta(days=days)

        self.save()

    def __str__(self):
        status = "Active" if self.has_active_access else "Expired/Locked"
        return f"{self.user.username} -> {self.service_slug} [{status}]"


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
        return f"{self.user.username} | {self.product.service_slug} | Ref: {self.reference_number} [{self.status}]"
