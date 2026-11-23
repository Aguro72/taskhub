from django.shortcuts import render
from .models import MonthlyDocument


def document_list(request):
    documents = MonthlyDocument.objects.all()
    return render(request, 'document_list.html', {'documents': documents})
