from django.contrib import admin
from .models import ReceivedSMS

@admin.register(ReceivedSMS)
class ReceivedSMSAdmin(admin.ModelAdmin):
    list_display = ("sender", "message_text", "received_at")
    search_fields = ("sender", "message_text")
    ordering = ("-received_at",)
