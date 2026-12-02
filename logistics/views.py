import json
import re
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from django.views.decorators.clickjacking import xframe_options_sameorigin
from archive.models import UserProductAccess
from django.urls import reverse
from .models import (
    CourierDispatch,
    DEFAULT_SENDER_ADDRESS,
    DEFAULT_SENDER_NAME,
    Recipient,
    validate_ph_contact_number,
)
from .pdf_utils import generate_dispatch_pdf


def _get_authorized_logistics_groups(user):
    """
    Returns the queryset of company/logistics groups the user can access.
    Raises PermissionDenied if the user has no logistics/company group access.
    """
    if not user.is_authenticated:
        raise PermissionDenied

    if user.is_superuser:
        groups = Group.objects.select_related("profile").exclude(name__iexact="logistics").order_by("name")
        if not groups.exists():
            groups = Group.objects.select_related("profile").all().order_by("name")
        return groups

    has_logistics_role = (
        user.groups.filter(name__iexact="logistics").exists()
        or user.groups.filter(profile__isnull=False).exists()
    )
    if not has_logistics_role:
        raise PermissionDenied("You must belong to an authorized group to access Courier and Logistics Hub.")

    groups = user.groups.select_related("profile").exclude(name__iexact="logistics").order_by("name")
    if not groups.exists():
        groups = user.groups.select_related("profile").all().order_by("name")
    return groups


def _clean_recipient_name(raw_name):
    return raw_name.split(" - ")[0].strip().title()


def _format_print_recipient_name(clean_name, bill_no):
    digits_only = re.sub(r'\D', '', bill_no or '').lstrip('0')
    if clean_name and digits_only:
        return f"{clean_name} - {digits_only}"
    return clean_name


@login_required
def logistics_entry(request):
    """
    Entry point at /logistics/:
    - 1 group -> redirects directly to /logistics/<group-slug>/
    - Multiple groups (or superuser) -> renders group selector
    """
    groups = _get_authorized_logistics_groups(request.user)

    if not groups.exists():
        raise PermissionDenied("No logistics groups are configured for your account.")

    if groups.count() == 1 and not request.user.is_superuser:
        only_group = groups.first()
        return redirect("logistics_hub", group_name=slugify(only_group.name))

    return render(request, "logistics/select_group.html", {
        "groups": groups,
    })


@login_required
def logistics_hub(request, group_name):
    # Ensure user passes overall logistics access check
    _get_authorized_logistics_groups(request.user)

    # Match /logistics/fpg-mercantile/ -> Group(name__iexact="fpg mercantile")
    clean_group_name = group_name.replace("-", " ")
    group = get_object_or_404(Group.objects.select_related("profile"), name__iexact=clean_group_name)

    # Strict per-group isolation: user must belong to THIS specific group (unless superuser)
    if not (request.user.is_superuser or request.user.groups.filter(id=group.id).exists()):
        raise PermissionDenied("You do not have permission to access this group's logistics hub.")

    # Check if user has an active Courier + Archive pass
    now = timezone.now()
    access = UserProductAccess.objects.filter(
        user=request.user,
        service_slug="courier-archive",
    ).first()
    has_access = request.user.is_superuser or bool(
        access and (access.expires_at is None or access.expires_at > now)
    )

    # Auto-fill Sender Name & Address strictly from THIS group's GroupProfile
    profile = getattr(group, "profile", None)
    default_sender_name = (profile.company_name.strip() if profile and profile.company_name else "") or DEFAULT_SENDER_NAME
    default_sender_address = (profile.address.strip() if profile and profile.address else "") or DEFAULT_SENDER_ADDRESS

    # Link Open Document Archive directly to THIS group's archive
    group_slug = slugify(group.name)
    archive_url = f"/archive/{group_slug}/"

    # Strictly scope Recipients and Dispatches to THIS group only
    recipients = Recipient.objects.filter(group=group).order_by("name")
    dispatches_qs = CourierDispatch.objects.filter(group=group)

    search_q = request.GET.get("q", "").strip()
    if search_q:
        dispatches_qs = dispatches_qs.filter(
            Q(dispatch_code__icontains=search_q)
            | Q(recipient_name_snapshot__icontains=search_q)
            | Q(bill_no__icontains=search_q)
            | Q(policy_no__icontains=search_q)
            | Q(courier_partner__icontains=search_q)
            | Q(courier_waybill_no__icontains=search_q)
        )

    recipients_json = json.dumps({
        str(r.id): {
            "name": r.name,
            "contact_number": r.contact_number,
            "address": r.address,
        }
        for r in recipients
    })

    if request.method == "POST":
        if not has_access:
            plans_url = reverse("service_plans", kwargs={"service_slug": "courier-archive"})
            return redirect(f"{plans_url}?next={request.path}")


        sender_name = request.POST.get("sender_name", default_sender_name).strip() or default_sender_name
        sender_address = request.POST.get("sender_address", default_sender_address).strip() or default_sender_address

        selected_recipient_id = request.POST.get("saved_recipient", "").strip()
        raw_recipient_name = request.POST.get("recipient_name", "").strip()
        contact_number = request.POST.get("contact_number", "").strip()
        recipient_address = request.POST.get("recipient_address", "").strip()
        bill_no = request.POST.get("bill_no", "").strip()
        policy_no = request.POST.get("policy_no", "").strip()
        courier_partner = request.POST.get("courier_partner", "JRS Express").strip()
        dt_raw = request.POST.get("dispatch_datetime", "").strip()

        clean_name = _clean_recipient_name(raw_recipient_name)
        formatted_print_name = _format_print_recipient_name(clean_name, bill_no)

        if not (clean_name and recipient_address and bill_no and policy_no):
            messages.error(request, "Please complete Recipient Name, Address, Bill No., and Policy No.")
            return redirect("logistics_hub", group_name=group_slug)

        if contact_number:
            try:
                validate_ph_contact_number(contact_number)
            except ValidationError as e:
                messages.error(request, e.message)
                return render(request, "logistics/hub.html", {
                    "group": group,
                    "group_slug": group_slug,
                    "recipients": recipients,
                    "recipients_json": recipients_json,
                    "dispatches": dispatches_qs[:50],
                    "courier_choices": CourierDispatch.COURIER_CHOICES,
                    "default_sender_name": sender_name,
                    "default_sender_address": sender_address,
                    "archive_url": archive_url,
                    "search_q": search_q,
                    "form_data": request.POST,
                    "now_local": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
                    "has_access": has_access,
                })

        if selected_recipient_id and selected_recipient_id.isdigit():
            recipient = get_object_or_404(recipients, id=int(selected_recipient_id))
            recipient.name = clean_name
            recipient.contact_number = contact_number
            recipient.address = recipient_address
            recipient.save()
        else:
            recipient, _ = Recipient.objects.update_or_create(
                group=group,
                name__iexact=clean_name,
                defaults={
                    "name": clean_name,
                    "contact_number": contact_number,
                    "address": recipient_address,
                },
            )

        parsed_dt = parse_datetime(dt_raw) if dt_raw else timezone.now()
        if parsed_dt and timezone.is_naive(parsed_dt):
            parsed_dt = timezone.make_aware(parsed_dt)

        dispatch = CourierDispatch.objects.create(
            group=group,
            created_by=request.user,
            sender_name=sender_name,
            sender_address=sender_address,
            recipient=recipient,
            recipient_name_snapshot=formatted_print_name,
            recipient_contact_snapshot=contact_number,
            bill_no=bill_no,
            policy_no=policy_no,
            courier_partner=courier_partner,
            dispatch_datetime=parsed_dt or timezone.now(),
        )

        return redirect("dispatch_pdf_viewer", dispatch_id=dispatch.id)

    return render(request, "logistics/hub.html", {
        "group": group,
        "group_slug": group_slug,
        "recipients": recipients,
        "recipients_json": recipients_json,
        "dispatches": dispatches_qs[:50],
        "courier_choices": CourierDispatch.COURIER_CHOICES,
        "default_sender_name": default_sender_name,
        "default_sender_address": default_sender_address,
        "archive_url": archive_url,
        "search_q": search_q,
        "now_local": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        "has_access": has_access,
    })

@login_required
def dispatch_pdf_viewer(request, dispatch_id):
    _get_authorized_logistics_groups(request.user)
    if request.user.is_superuser:
        dispatch = get_object_or_404(CourierDispatch, id=dispatch_id)
    else:
        dispatch = get_object_or_404(
            CourierDispatch,
            id=dispatch_id,
            group__in=request.user.groups.all(),
        )
    group_slug = slugify(dispatch.group.name) if dispatch.group else ""
    return render(request, "logistics/pdf_print_viewer.html", {
        "dispatch": dispatch,
        "group": dispatch.group,
        "group_slug": group_slug,
        "back_to_hub_url": f"/logistics/{group_slug}/" if group_slug else "/logistics/",
        "archive_url": f"/archive/{group_slug}/" if group_slug else "/archive/",
    })


@login_required
@xframe_options_sameorigin
def dispatch_pdf_file(request, dispatch_id):
    _get_authorized_logistics_groups(request.user)
    if request.user.is_superuser:
        dispatch = get_object_or_404(CourierDispatch, id=dispatch_id)
    else:
        dispatch = get_object_or_404(
            CourierDispatch,
            id=dispatch_id,
            group__in=request.user.groups.all(),
        )
    pdf_buffer = generate_dispatch_pdf(dispatch)
    response = HttpResponse(pdf_buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{dispatch.dispatch_code}.pdf"'
    return response

