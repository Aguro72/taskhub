from django.apps import AppConfig


class SmsInboxConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'sms_inbox'

class SmsInboxConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'sms_inbox'

    def ready(self):
        import sms_inbox.signals

