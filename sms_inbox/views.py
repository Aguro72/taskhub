import json
import os
import re
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import ReceivedSMS


@csrf_exempt
@require_POST
def receive_sms(request):
    expected_secret = os.getenv("SMS_SECRET", "")
    provided_secret = request.headers.get("X-SMS-Secret") or request.GET.get("secret", "")
    if not expected_secret or provided_secret != expected_secret:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    sender = "MacroDroid"
    text = ""
    raw_body = request.body.decode("utf-8", errors="ignore").strip()
    cleaned_body = raw_body.replace("\u201c", '"').replace("\u201d", '"')

    # 1. Try JSON (strict=False allows literal newlines inside SMS bodies)
    if cleaned_body.startswith("{"):
        try:
            data = json.loads(cleaned_body, strict=False)
            if isinstance(data, dict):
                sender = data.get("sender") or data.get("from") or sender
                text = data.get("message") or data.get("text") or data.get("body") or ""
        except json.JSONDecodeError:
            s_match = re.search(r'"sender"\s*:\s*"(.*?)"', cleaned_body, re.DOTALL)
            m_match = re.search(r'"message"\s*:\s*"(.*)"\s*\}', cleaned_body, re.DOTALL)
            if s_match:
                sender = s_match.group(1).strip()
            if m_match:
                text = m_match.group(1).strip()

    # 2. Try Form POST data
    if not text and request.POST:
        sender = request.POST.get("sender") or request.POST.get("from") or sender
        text = request.POST.get("message") or request.POST.get("text") or request.POST.get("body") or ""

    # 3. Fallback: raw text body
    if not text:
        text = raw_body

    if not text:
        return JsonResponse({"error": "Empty message"}, status=400)

    sms = ReceivedSMS.objects.create(sender=sender, message_text=text)
    return JsonResponse({"status": "saved", "id": sms.id})


@staff_member_required
def sms_dashboard(request):
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        latest_id = ReceivedSMS.objects.values_list("id", flat=True).first() or 0
        return JsonResponse({"latest_id": latest_id})

    return render(request, "sms_inbox/dashboard.html", {
        "sms_list": ReceivedSMS.objects.all()[:50],
    })
