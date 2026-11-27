from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from .models import ReceivedEmail
from .services import sync_gmail_inbox

@staff_member_required
def inbox_dashboard(request):
    if request.method == "POST":
        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
        try:
            synced = sync_gmail_inbox()
            if is_ajax:
                return JsonResponse({"status": "ok", "new_count": len(synced)})
            messages.success(request, f"Synced {len(synced)} new email(s).")
        except Exception as e:
            if is_ajax:
                return JsonResponse({"status": "error", "message": str(e)}, status=500)
            messages.error(request, f"Sync failed: {e}")
        return redirect("inbox_dashboard")

    category = request.GET.get("category", "")
    emails = ReceivedEmail.objects.all()
    if category:
        emails = emails.filter(category=category)

    return render(request, "inbox/dashboard.html", {
        "emails": emails[:50],
        "selected_category": category,
    })
