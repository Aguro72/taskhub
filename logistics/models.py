import re
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

DEFAULT_SENDER_NAME = "FPG Mercantile Insurance Co., Inc."
DEFAULT_SENDER_ADDRESS = (
    "2nd Floor Cagayan Town Center (CTC), "
    "Capt. Vicente Roa St. corner Gen. Antonio Luna St., "
    "Brgy. 27, Cagayan de Oro City"
)

def validate_ph_contact_number(value):
    """
    Allows Philippine mobile (09XXXXXXXXX / +639XXXXXXXXX)
    and telephone formats ((088) 123-4567 / 088-123-4567 / 856-1234).
    """
    cleaned = value.strip()
    mobile_pattern = r'^(\+639|09)\d{9}$'
    landline_pattern = r'^(\(0\d{1,2}\)\s?|0\d{1,2}-)?\d{3,4}-\d{4}$'
    if not (re.match(mobile_pattern, cleaned) or re.match(landline_pattern, cleaned)):
        raise ValidationError(
            "Enter a valid mobile (e.g., 09171234567 or +639171234567) or telephone number (e.g., (088) 856-1234 or 856-1234)."
        )

def validate_recipient_name_format(value):
    """
    Enforces: <Capitalized Name> - <non-zero digits from Bill No.>
    Example: Juan Dela Cruz - 12345
    """
    pattern = r'^[A-Za-z0-9\s.,&\'-]+\s-\s[1-9][0-9]*$'
    if not re.match(pattern, value.strip()):
        raise ValidationError(
            "Recipient name must follow the format: 'Name - Non-Zero Digits' (e.g., Juan Dela Cruz - 12345)."
        )


class Recipient(models.Model):
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='logistics_recipients',
    )
    name = models.CharField(max_length=255)
    contact_number = models.CharField(
        max_length=25,
        validators=[validate_ph_contact_number],
        blank=True,
        default='',
    )
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        unique_together = ('group', 'name')

    def __str__(self):
        return self.name


class CourierDispatch(models.Model):
    COURIER_CHOICES = [
        # ('LBC', 'LBC'),
        ('JRS Express', 'JRS Express'),
        # ('2GO', '2GO'),
        # ('J&T', 'J&T'),
        # ('Grab/Lalamove', 'Grab/Lalamove'),
        # ('Company Messenger', 'Company Messenger'),
    ]

    dispatch_code = models.CharField(max_length=30, unique=True, editable=False)
    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='logistics_dispatches',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    sender_name = models.CharField(max_length=255, default=DEFAULT_SENDER_NAME)
    sender_address = models.TextField(default=DEFAULT_SENDER_ADDRESS)

    recipient = models.ForeignKey(
        Recipient,
        on_delete=models.PROTECT,
        related_name='dispatches',
    )
    recipient_name_snapshot = models.CharField(max_length=255)
    recipient_contact_snapshot = models.CharField(max_length=25, blank=True, default='')    
    recipient_address_snapshot = models.TextField()

    bill_no = models.CharField(max_length=100, verbose_name="Bill No.")
    policy_no = models.CharField(max_length=100, verbose_name="Policy No.")
    courier_partner = models.CharField(
        max_length=50,
        choices=COURIER_CHOICES,
        default='JRS Express',
        verbose_name="Courier Partner",
    )
    courier_waybill_no = models.CharField(
        max_length=100,
        blank=True,
        default='',
        verbose_name="Courier Waybill / Tracking No.",
    )
    dispatch_datetime = models.DateTimeField(default=timezone.now, verbose_name="Date & Time")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-dispatch_datetime', '-id']

    def save(self, *args, **kwargs):
        if not self.dispatch_code:
            today_str = timezone.localdate().strftime('%Y%m%d')
            prefix = f"FPGM-{today_str}-"
            last_today = (
                CourierDispatch.objects.filter(dispatch_code__startswith=prefix)
                .order_by('-dispatch_code')
                .first()
            )
            next_num = 1
            if last_today:
                try:
                    next_num = int(last_today.dispatch_code.split('-')[-1]) + 1
                except ValueError:
                    next_num = CourierDispatch.objects.filter(dispatch_code__startswith=prefix).count() + 1
            self.dispatch_code = f"{prefix}{next_num:04d}"

        if self.recipient:
            if not self.recipient_name_snapshot:
                self.recipient_name_snapshot = self.recipient.name
            if not self.recipient_contact_snapshot:
                self.recipient_contact_snapshot = self.recipient.contact_number
            self.recipient_address_snapshot = self.recipient.address

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.dispatch_code} -> {self.recipient_name_snapshot}"
