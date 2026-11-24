import datetime
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.validators import FileExtensionValidator
from django.db import models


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
