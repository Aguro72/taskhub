from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from pypdf import PdfReader
from django.utils.http import url_has_allowed_host_and_scheme
from .decorators import require_product
from .forms import MonthlyDocumentUploadForm
from .gateways import create_checkout_session, verify_and_parse_webhook
from .models import DocumentPage, MonthlyDocument, Product, UserProductAccess, GroupProfile
from django.conf import settings
from datetime import timedelta
from django.utils import timezone
from sms_inbox.models import ReceivedSMS
from sms_inbox.signals import extract_reference_number, extract_amount
from .models import DocumentPage, MonthlyDocument, Product, UserProductAccess, QRPaymentClaim
import re

User = get_user_model()

def _extract_sms_amount(text):
    match = re.search(r'(?:PHP|₱)\s*([\d,]+\.\d{2})', text)
    return float(match.group(1).replace(',', '')) if match else None

def superuser_required(user):
    if user.is_authenticated and user.is_superuser:
        return True
    raise PermissionDenied

@login_required
@user_passes_test(superuser_required)
def archive_dashboard(request):
    groups = Group.objects.all().order_by('name')
    total_documents = MonthlyDocument.objects.count()
    return render(request, 'archive_dashboard.html', {
        'groups': groups,
        'total_documents': total_documents,
    })


@login_required
def document_list(request, group_name):
    # Convert hyphens in URL to spaces so 'fpg-mercantile' matches 'fpg mercantile'
    clean_name = group_name.replace('-', ' ')
    group = get_object_or_404(Group, name__iexact=clean_name)

    # Check access: superuser, member of this group, or user who uploaded a document to this group
    is_member = request.user.groups.filter(id=group.id).exists()
    is_uploader = MonthlyDocument.objects.filter(group=group, user=request.user).exists()

    if not (request.user.is_superuser or is_member or is_uploader):
        raise PermissionDenied

    # Check subscription / free trial access for this user across all plans for 'document-archive'
    plans = Product.objects.filter(service_slug="courier-archive")
    product = plans.first()
    access = UserProductAccess.objects.filter(
        user=request.user,
        service_slug="courier-archive",
    ).first()
    has_archive_access = request.user.is_superuser or bool(access and access.has_active_access)

    # Fetch all members belonging to this group
    members = group.user_set.all()

    query = request.GET.get('q', '').strip()
    selected_year = request.GET.get('year', '').strip()
    selected_month = request.GET.get('month', '').strip()

    # Filter documents so only files belonging to this specific group are shown
    documents = MonthlyDocument.objects.filter(group=group)

    if selected_year.isdigit():
        documents = documents.filter(year=int(selected_year))

    if selected_month.isdigit():
        documents = documents.filter(month=int(selected_month))

    matching_pages = None
    if query:
        matching_pages = (
            DocumentPage.objects.select_related('document')
            .filter(document__group=group)
            .filter(
                Q(keywords__icontains=query) | Q(document__title__icontains=query)
            )
            .order_by('-document__year', '-document__month', 'page_number')
        )

        if selected_year.isdigit():
            matching_pages = matching_pages.filter(document__year=int(selected_year))

        if selected_month.isdigit():
            matching_pages = matching_pages.filter(document__month=int(selected_month))

    context = {
        'group': group,
        'members': members,
        'documents': documents,
        'matching_pages': matching_pages,
        'query': query,
        'selected_year': int(selected_year) if selected_year.isdigit() else '',
        'selected_month': int(selected_month) if selected_month.isdigit() else '',
        'year_choices': MonthlyDocument.YEAR_CHOICES,
        'month_choices': MonthlyDocument.MONTH_CHOICES,
        'has_archive_access': has_archive_access,
        'product': product,
        'plans': plans,
        'access': access,
    }
    return render(request, 'document_list.html', context)



@require_product("courier-archive")
def open_document_pdf(request, doc_id):
    doc = get_object_or_404(MonthlyDocument, id=doc_id)

    # Keep your existing group security intact
    is_member = doc.group and request.user.groups.filter(id=doc.group.id).exists()
    is_uploader = (doc.user == request.user)
    if not (request.user.is_superuser or is_member or is_uploader):
        raise PermissionDenied

    page_num = request.GET.get("page", "")
    search_query = request.GET.get("search", "")

    return render(request, "archive/pdf_viewer.html", {
        "document": doc,
        "page_num": page_num,
        "search_query": search_query,
    })

@login_required
def create_group(request):
    if request.method == 'POST':
        group_name = request.POST.get('group_name', '').strip().lower()
        company_name = request.POST.get('company_name', '').strip()
        address = request.POST.get('address', '').strip()

        if not group_name or not company_name or not address:
            messages.error(request, "All fields (Group Slug, Complete Company Name, and Address) are required.")
            return redirect('create_group')

        if Group.objects.filter(name__iexact=group_name).exists():
            messages.error(request, f"A group named '{group_name}' already exists.")
            return redirect('create_group')

        # 1. Create the Django Group
        group = Group.objects.create(name=group_name)

        # 2. Save Company Name, Address, and Creator
        GroupProfile.objects.create(
            group=group,
            company_name=company_name,
            address=address,
            created_by=request.user
        )

        # 3. Automatically add the creator as a member of this group
        request.user.groups.add(group)

        messages.success(request, f"Group '{company_name}' created successfully!")
        return redirect('create_group')

    # --- Filtering Existing Groups ---
    search_query = request.GET.get('q', '').strip()

    if request.user.is_superuser:
        # Superuser sees ALL groups + search filter
        groups = Group.objects.select_related('profile', 'profile__created_by').all().order_by('-id')
        if search_query:
            groups = groups.filter(
                Q(name__icontains=search_query) |
                Q(profile__company_name__icontains=search_query) |
                Q(profile__address__icontains=search_query) |
                Q(profile__created_by__username__icontains=search_query)
            )
    else:
        # Regular users ONLY see groups they created
        groups = Group.objects.select_related('profile').filter(
            profile__created_by=request.user
        ).order_by('-id')

    return render(request, 'create_group.html', {
        'groups': groups,
        'search_query': search_query,
    })

@login_required
@user_passes_test(superuser_required)
def upload_document(request):
    if request.method == 'POST':
        form = MonthlyDocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.user = request.user
            doc.save()

            # Extract PDF pages and keywords automatically
            if doc.pdf_file:
                with doc.pdf_file.open('rb') as pdf_stream:
                    reader = PdfReader(pdf_stream)
                    pages_to_create = [
                        DocumentPage(
                            document=doc,
                            page_number=idx,
                            keywords=(page.extract_text() or '').strip(),
                        )
                        for idx, page in enumerate(reader.pages, start=1)
                    ]
                    DocumentPage.objects.bulk_create(pages_to_create)

            messages.success(request, f"'{doc.title}' was uploaded ({len(pages_to_create)} pages extracted)!")
            return redirect('archive_dashboard')
    else:
        form = MonthlyDocumentUploadForm()

    return render(request, 'upload_document.html', {'form': form})

@login_required
@user_passes_test(superuser_required)
def manage_members(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        group_id = request.POST.get('group_id')
        user_id = request.POST.get('user_id')

        group = get_object_or_404(Group, id=group_id)
        target_user = get_object_or_404(User, id=user_id)

        if action == 'add':
            target_user.groups.add(group)
            messages.success(request, f"Added '{target_user.username}' to '{group.name}'.")
        elif action == 'remove':
            target_user.groups.remove(group)
            messages.warning(request, f"Removed '{target_user.username}' from '{group.name}'.")

        return redirect('manage_members')

    groups = Group.objects.prefetch_related('user_set').all().order_by('name')
    users = User.objects.all().order_by('username')
    return render(request, 'manage_members.html', {
        'groups': groups,
        'users': users,
    })

# ==========================================
# UNIVERSAL CASHIER (CHECKOUT & WEBHOOKS)
# ==========================================

from django.utils.http import url_has_allowed_host_and_scheme


@login_required
def service_plans(request, service_slug):
    """Displays all available pricing cards for a given service (e.g., 1-Day Trial, 7-Day Pass, Monthly)."""
    next_param = request.GET.get("next", "")
    if next_param and url_has_allowed_host_and_scheme(next_param, allowed_hosts={request.get_host()}):
        request.session["post_checkout_next"] = next_param

    plans = Product.objects.filter(service_slug=service_slug)
    access = UserProductAccess.objects.filter(
        user=request.user,
        service_slug=service_slug,
    ).first()

    # Hide the free/trial plan once the user already has a trial/access record for this service
    if access and access.trial_used:
        plans = plans.exclude(price=0)

    service_title = plans.first().name if plans.exists() else service_slug.replace('-', ' ').title()

    return render(request, "archive/service_plans.html", {
        "service_slug": service_slug,
        "service_title": service_title,
        "plans": plans,
        "access": access,
    })

@login_required
def archive_checkout(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    # Instant 1-Click Free Trial Activation (bypasses payment gateways when price == 0 or trial_days > 0)
    if product.price == 0 or product.trial_days > 0:
        access, _ = UserProductAccess.objects.get_or_create(
            user=request.user,
            service_slug=product.service_slug,
        )
        if access.start_trial(trial_product=product):
            messages.success(request, f"Your {product.plan_name} for {product.name} is now active!")
            return redirect("archive_checkout_success", product_id=product.id)
        else:
            messages.warning(request, "You have already used your free trial for this service.")
            return redirect("service_plans", service_slug=product.service_slug)

    default_provider = getattr(settings, "DEFAULT_PAYMENT_GATEWAY", "qr_sms")
    active_gateways = getattr(settings, "ACTIVE_PAYMENT_GATEWAYS", ["qr_sms"])

    if request.method == "POST":
        provider = request.POST.get("provider", default_provider)
        success_url = request.build_absolute_uri(reverse("archive_checkout_success", args=[product.id]))
        cancel_url = request.build_absolute_uri(reverse("archive_checkout", args=[product.id]))
        checkout_url = create_checkout_session(provider, request.user, product, success_url, cancel_url)
        return redirect(checkout_url)

    return render(request, "archive/checkout.html", {
        "product": product,
        "default_provider": default_provider,
        "active_gateways": active_gateways,
    })


@login_required
def archive_checkout_success(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    access = UserProductAccess.objects.filter(
        user=request.user,
        service_slug=product.service_slug,
    ).first()

    # 1. Return to the exact page that sent them to service_plans (Archive OR Logistics)
    saved_next = request.session.pop("post_checkout_next", None)
    request.session.pop("post_checkout_url", None)

    if saved_next:
        next_url = saved_next
    elif getattr(product, "landing_url", None):
        next_url = product.landing_url
    else:
        default_url = "/"
        user_group = request.user.groups.first()
        if user_group:
            from django.utils.text import slugify
            default_url = reverse("document_list", args=[slugify(user_group.name)])
        next_url = default_url

    return render(request, "archive/checkout_success.html", {
        "product": product,
        "access": access,
        "next_url": next_url,
    })

@csrf_exempt
def archive_webhook(request, provider):
    if request.method != "POST":
        return HttpResponse(status=405)

    try:
        result = verify_and_parse_webhook(provider, request)
    except PermissionError:
        return HttpResponse(status=401)
    except Exception:
        return HttpResponse(status=400)

    if result.get("paid") and result.get("user_id") and result.get("product_id"):
        user = get_object_or_404(User, id=result["user_id"])
        product = get_object_or_404(Product, id=result["product_id"])
        access, _ = UserProductAccess.objects.get_or_create(
            user=user,
            service_slug=product.service_slug,
        )
        access.grant_access(paid_product=product, payment_reference=result.get("reference"))

    return JsonResponse({"status": "ok"})


@login_required
def archive_qr_checkout(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    claim = QRPaymentClaim.objects.filter(
        user=request.user, product=product, status='PENDING'
    ).first()

    if request.method == "POST":
        ref_num = request.POST.get("reference_number", "").strip()

        if not ref_num:
            messages.error(request, "Please enter your GCash or Maya Reference Number.")
            return redirect("archive_qr_checkout", product_id=product.id)

        existing_ref = QRPaymentClaim.objects.filter(reference_number__iexact=ref_num).first()
        if existing_ref:
            if existing_ref.status == 'VERIFIED' or existing_ref.user != request.user:
                messages.error(request, "This Reference Number has already been used.")
                return redirect("archive_qr_checkout", product_id=product.id)

        if claim:
            claim.reference_number = ref_num
            claim.save()
        else:
            claim = QRPaymentClaim.objects.create(
                user=request.user,
                product=product,
                reference_number=ref_num,
                status='PENDING',
            )

        # INSTANT CHECK: Did the GCash/Maya SMS arrive BEFORE the user clicked Submit?
        matching_sms = ReceivedSMS.objects.filter(
            message_text__icontains=ref_num,
            qr_claim__isnull=True,
        ).filter(
            Q(sender__icontains="GCash") | Q(sender__icontains="Maya") | Q(sender__icontains="PayMaya") | Q(sender__icontains="9677303627")
        ).first()

        if matching_sms:
            paid_amount = _extract_sms_amount(matching_sms.message_text)
            if paid_amount is None or paid_amount >= float(product.price):
                claim.status = 'VERIFIED'
                claim.matched_sms = matching_sms
                claim.verified_at = timezone.now()
                claim.save()

                access, _ = UserProductAccess.objects.get_or_create(
                    user=request.user,
                    service_slug=product.service_slug,
                )
                access.grant_access(paid_product=product, payment_reference=ref_num)
                return redirect("archive_checkout_success", product_id=product.id)
            else:
                messages.error(
                    request,
                    f"Amount received (₱{paid_amount:.2f}) is less than ₱{product.price:.2f}."
                )

    active_qr_url = product.qr_code.url if product.qr_code else None

    return render(request, "archive/qr_checkout.html", {
        "product": product,
        "claim": claim,
        "active_qr_url": active_qr_url,
    })


@login_required
def archive_qr_status(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    access = UserProductAccess.objects.filter(
        user=request.user,
        service_slug=product.service_slug,
    ).first()
    is_unlocked = bool(access and access.has_active_access)
    return JsonResponse({"is_unlocked": is_unlocked})
