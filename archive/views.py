from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, render, redirect, render
from .models import MonthlyDocument, DocumentPage
from django.contrib import messages
from pypdf import PdfReader
from .forms import MonthlyDocumentUploadForm
from django.contrib.auth import get_user_model

User = get_user_model()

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
    }
    return render(request, 'document_list.html', context)


@login_required
@user_passes_test(superuser_required)
def create_group(request):
    if request.method == 'POST':
        group_name = request.POST.get('name', '').strip()

        if not group_name:
            messages.error(request, "Group name cannot be empty.")
        elif Group.objects.filter(name__iexact=group_name).exists():
            messages.warning(request, f"A group named '{group_name}' already exists.")
        else:
            Group.objects.create(name=group_name)
            messages.success(request, f"Group '{group_name}' was created successfully!")
            return redirect('create_group')

    groups = Group.objects.all().order_by('name')
    return render(request, 'create_group.html', {'groups': groups})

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

