from django.core.management.base import BaseCommand
from inbox.services import sync_gmail_inbox

class Command(BaseCommand):
    help = "Sync unread emails from Gmail into the universal inbox"

    def handle(self, *args, **options):
        synced = sync_gmail_inbox()
        self.stdout.write(self.style.SUCCESS(f"Synced {len(synced)} new email(s)."))
