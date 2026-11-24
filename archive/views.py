from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from .models import MonthlyDocument, DocumentPage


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
