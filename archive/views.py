from django.db.models import Q
from django.shortcuts import render
from .models import MonthlyDocument, DocumentPage


def document_list(request):
    query = request.GET.get('q', '').strip()
    selected_year = request.GET.get('year', '').strip()
    selected_month = request.GET.get('month', '').strip()

    documents = MonthlyDocument.objects.all()

    if selected_year.isdigit():
        documents = documents.filter(year=int(selected_year))

    if selected_month.isdigit():
        documents = documents.filter(month=int(selected_month))

    matching_pages = None
    if query:
        matching_pages = (
            DocumentPage.objects.select_related('document')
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
        'documents': documents,
        'matching_pages': matching_pages,
        'query': query,
        'selected_year': int(selected_year) if selected_year.isdigit() else '',
        'selected_month': int(selected_month) if selected_month.isdigit() else '',
        'year_choices': MonthlyDocument.YEAR_CHOICES,
        'month_choices': MonthlyDocument.MONTH_CHOICES,
    }
    return render(request, 'document_list.html', context)
