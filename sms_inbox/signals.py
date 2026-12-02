import re
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import ReceivedSMS
from archive.models import QRPaymentClaim, UserProductAccess


def extract_reference_number(text):
    # Matches GCash "Ref. No. 1234567890123" or Maya "Ref. No: ABC123456789"
    pattern = r'(?:Ref(?:\.|erence)?\s*(?:No|ID|Num)?\.?[:\s]+)([A-Za-z0-9]{8,25})'
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def extract_amount(text):
    match = re.search(r'(?:PHP|₱)\s*([\d,]+\.\d{2})', text)
    return float(match.group(1).replace(',', '')) if match else None


@receiver(post_save, sender=ReceivedSMS)
def auto_unlock_qr_payment(sender, instance, created, **kwargs):
    if not created:
        return

    allowed_senders = ['gcash', 'maya', 'paymaya', '9677303627']
    if not any(s in instance.sender.lower() for s in allowed_senders):
        return

    ref_num = extract_reference_number(instance.message_text)
    if not ref_num:
        return

    claim = QRPaymentClaim.objects.select_related('user', 'product').filter(
        reference_number__iexact=ref_num,
        status='PENDING',
    ).first()

    if not claim:
        return

    # Verify the paid amount covers the product price
    paid_amount = extract_amount(instance.message_text)
    if paid_amount is not None and paid_amount < float(claim.product.price):
        return

    # Mark claim verified and unlock product access
    claim.status = 'VERIFIED'
    claim.matched_sms = instance
    claim.verified_at = timezone.now()
    claim.save()

    access, _ = UserProductAccess.objects.get_or_create(
        user=claim.user,
        service_slug=claim.product.service_slug,
        defaults={'product': claim.product},
    )
    access.grant_access(paid_product=claim.product, payment_reference=ref_num)
