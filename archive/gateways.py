import base64
import hashlib
import hmac
import json
import os
import requests
from django.urls import reverse


def create_checkout_session(provider, user, product, success_url, cancel_url):
    """
    Universal checkout router. Returns a hosted checkout redirect URL.
    Add new providers here without touching views.py.
    """
    metadata = {
        "user_id": str(user.id),
        "product_slug": product.slug,
    }

    if provider == "paymongo":
        secret_key = os.environ.get("PAYMONGO_SECRET_KEY", "")
        auth_header = base64.b64encode(f"{secret_key}:".encode()).decode()

        payload = {
            "data": {
                "attributes": {
                    "send_email_receipt": True,
                    "show_description": True,
                    "show_line_items": True,
                    "payment_method_types": ["gcash", "paymaya", "card", "grab_pay"],
                    "line_items": [
                        {
                            "currency": "PHP",
                            "amount": int(product.price * 100),  # Centavos
                            "name": product.name,
                            "quantity": 1,
                        }
                    ],
                    "metadata": metadata,
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                }
            }
        }
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "authorization": f"Basic {auth_header}",
        }
        resp = requests.post(
            "https://api.paymongo.com/v1/checkout_sessions",
            json=payload,
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["data"]["attributes"]["checkout_url"]

    elif provider == "xendit":
        # Ready when you add XENDIT_SECRET_KEY to .env
        secret_key = os.environ.get("XENDIT_SECRET_KEY", "")
        auth_header = base64.b64encode(f"{secret_key}:".encode()).decode()

        payload = {
            "external_id": f"{product.slug}-{user.id}",
            "amount": float(product.price),
            "payer_email": user.email or "customer@example.com",
            "description": product.name,
            "success_redirect_url": success_url,
            "failure_redirect_url": cancel_url,
            "metadata": metadata,
        }
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {auth_header}",
        }
        resp = requests.post(
            "https://api.xendit.co/sessions",
            json=payload,
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["invoice_url"]
        
    elif provider == "qr_sms":
        return reverse("archive_qr_checkout", args=[product.slug])

    raise ValueError(f"Unsupported payment provider: {provider}")




def verify_and_parse_webhook(provider, request):
    """
    Verifies webhook authenticity and returns a standardized dict:
    {"paid": bool, "user_id": str, "product_slug": str, "reference": str}
    """
    raw_body = request.body

    if provider == "paymongo":
        webhook_secret = os.environ.get("PAYMONGO_WEBHOOK_SECRET", "")
        sig_header = request.headers.get("Paymongo-Signature", "")

        # Verify PayMongo signature if secret is set
        if webhook_secret and sig_header:
            parts = dict(item.split("=", 1) for item in sig_header.split(",") if "=" in item)
            timestamp = parts.get("t", "")
            signature = parts.get("te") or parts.get("li") or ""
            signed_payload = f"{timestamp}.{raw_body.decode('utf-8')}".encode("utf-8")
            expected = hmac.new(webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature):
                raise PermissionError("Invalid PayMongo signature")

        payload = json.loads(raw_body)
        attributes = payload.get("data", {}).get("attributes", {})
        event_type = attributes.get("type")
        resource = attributes.get("data", {}).get("attributes", {})
        metadata = resource.get("metadata", {})
        reference = attributes.get("data", {}).get("id")

        return {
            "paid": event_type in ("checkout_session.payment.paid", "payment.paid"),
            "user_id": metadata.get("user_id"),
            "product_slug": metadata.get("product_slug"),
            "reference": reference,
        }

    elif provider == "xendit":
        callback_token = os.environ.get("XENDIT_CALLBACK_TOKEN", "")
        incoming_token = request.headers.get("x-callback-token", "")
        if callback_token and not hmac.compare_digest(callback_token, incoming_token):
            raise PermissionError("Invalid Xendit callback token")

        payload = json.loads(raw_body)
        metadata = payload.get("metadata", {})
        return {
            "paid": payload.get("status") == "PAID",
            "user_id": metadata.get("user_id"),
            "product_slug": metadata.get("product_slug"),
            "reference": payload.get("id"),
        }

    raise ValueError(f"Unsupported webhook provider: {provider}")
