from django.db import models

class ReceivedEmail(models.Model):
    message_id = models.CharField(max_length=255, unique=True)
    sender = models.CharField(max_length=255, db_index=True)
    subject = models.CharField(max_length=500)
    body_text = models.TextField(blank=True)
    body_html = models.TextField(blank=True)

    # Universal routing & claim fields for all TaskHub products
    category = models.CharField(max_length=50, default="uncategorized", db_index=True)
    is_processed = models.BooleanField(default=False, db_index=True)
    claimed_by_app = models.CharField(max_length=100, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    email_date = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"[{self.category}] {self.sender} - {self.subject}"
