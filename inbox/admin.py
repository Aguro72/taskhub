from django.contrib import admin
from .models import ReceivedEmail

@admin.register(ReceivedEmail)
class ReceivedEmailAdmin(admin.ModelAdmin):
    list_display = ("category", "sender", "subject", "is_processed", "claimed_by_app", "received_at")
    list_filter = ("category", "is_processed", "claimed_by_app")
    search_fields = ("sender", "subject", "body_text", "metadata")
    readonly_fields = ("message_id", "received_at")

