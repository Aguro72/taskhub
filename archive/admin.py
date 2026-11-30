from django.contrib import admin
from pypdf import PdfReader
from django.utils import timezone
from .models import MonthlyDocument, DocumentPage, Product, UserProductAccess, QRPaymentClaim

from django.contrib import admin
from .models import GroupProfile

@admin.register(GroupProfile)
class GroupProfileAdmin(admin.ModelAdmin):
    list_display = ('group', 'company_name', 'address', 'created_by', 'created_at')
    search_fields = ('group__name', 'company_name', 'address', 'created_by__username')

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

@admin.action(description="Manually verify & unlock selected QR claims")
def approve_qr_claims(modeladmin, request, queryset):
    for claim in queryset.filter(status='PENDING'):
        claim.status = 'VERIFIED'
        claim.verified_at = timezone.now()
        claim.save()

        access, _ = UserProductAccess.objects.get_or_create(
            user=claim.user,
            product=claim.product,
        )
        access.grant_access(payment_reference=claim.reference_number)

@admin.register(QRPaymentClaim)
class QRPaymentClaimAdmin(admin.ModelAdmin):
    list_display = ('reference_number', 'user', 'product', 'status', 'created_at', 'verified_at')
    list_filter = ('status', 'product', 'created_at')
    search_fields = ('reference_number', 'user__username', 'user__email')
    readonly_fields = ('created_at', 'verified_at')
    actions = [approve_qr_claims]


# ==========================================
# UNIVERSAL SUBSCRIPTION & ACCESS DASHBOARD
# ==========================================

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'billing_type', 'price', 'duration_days', 'trial_days', 'has_qr')
    list_filter = ('billing_type',)
    search_fields = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}

    @admin.display(boolean=True, description="QR Uploaded")
    def has_qr(self, obj):
        return bool(obj.qr_code)

@admin.register(UserProductAccess)
class UserProductAccessAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'is_paid', 'trial_used', 'has_active_access', 'expires_at', 'updated_at')
    list_filter = ('product', 'is_paid', 'trial_used')
    search_fields = ('user__username', 'user__email', 'payment_reference')
    readonly_fields = ('user', 'product', 'is_paid', 'has_active_access', 'payment_reference', 'updated_at')

    def has_active_access(self, obj):
        return obj.has_active_access
    has_active_access.boolean = True
