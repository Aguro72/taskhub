from django.contrib import admin
from pypdf import PdfReader
from .models import MonthlyDocument, DocumentPage


class DocumentPageInline(admin.TabularInline):
    model = DocumentPage
    extra = 0
    fields = ('page_number', 'keywords')


@admin.register(MonthlyDocument)
class MonthlyDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'group', 'year', 'month', 'user', 'uploaded_at')
    list_filter = ('group', 'year', 'month')
    search_fields = ('title', 'pages__keywords')
    exclude = ('user',)
    inlines = [DocumentPageInline]

    def save_model(self, request, obj, form, change):
        if not obj.user:
            obj.user = request.user
        super().save_model(request, obj, form, change)

        if 'pdf_file' in form.changed_data and obj.pdf_file:
            obj.pages.all().delete()
            with obj.pdf_file.open('rb') as pdf_stream:
                reader = PdfReader(pdf_stream)
                pages_to_create = [
                    DocumentPage(
                        document=obj,
                        page_number=idx,
                        keywords=(page.extract_text() or '').strip(),
                    )
                    for idx, page in enumerate(reader.pages, start=1)
                ]
                DocumentPage.objects.bulk_create(pages_to_create)
