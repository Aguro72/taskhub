from django.db import models

class ReceivedSMS(models.Model):
    sender = models.CharField(max_length=50)
    message_text = models.TextField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"{self.sender}: {self.message_text[:40]}"
