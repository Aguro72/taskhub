from django import forms
from django.contrib import admin
from django.utils import timezone
from pypdf import PdfReader
from django.utils.safestring import mark_safe
from .models import (
    MonthlyDocument,
    DocumentPage,
    Product,
    UserProductAccess,
    QRPaymentClaim,
    GroupProfile,
)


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
            service_slug=claim.product.service_slug,
        )
        access.grant_access(
            paid_product=claim.product,
            payment_reference=claim.reference_number,
        )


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

class DatalistTextInput(forms.TextInput):
    def __init__(self, datalist_options=(), *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.datalist_options = datalist_options

    def render(self, name, value, attrs=None, renderer=None):
        list_id = f"id_{name}_datalist"
        attrs = attrs or {}
        attrs['list'] = list_id
        text_html = super().render(name, value, attrs, renderer)
        options_html = "".join(f'<option value="{opt}">' for opt in self.datalist_options)
        return mark_safe(f'{text_html}<datalist id="{list_id}">{options_html}</datalist>')

class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        existing_names = (
            Product.objects.values_list('name', flat=True)
            .distinct()
            .order_by('name')
        )
        self.fields['name'].widget = DatalistTextInput(datalist_options=existing_names)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ('name', 'service_slug', 'plan_name', 'billing_type', 'duration_days', 'trial_days', 'price', 'has_qr')
    list_filter = ('service_slug', 'billing_type')
    search_fields = ('name', 'service_slug', 'plan_name')
    prepopulated_fields = {'service_slug': ('name',)}

    @admin.display(boolean=True, description="QR Uploaded")
    def has_qr(self, obj):
        return bool(obj.qr_code)


@admin.register(UserProductAccess)
class UserProductAccessAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'service_slug',
        'product',
        'is_paid',
        'trial_used',
        'has_active_access',
        'expires_at',
        'updated_at',
    )
    list_filter = ('service_slug', 'is_paid', 'trial_used')
    search_fields = ('user__username', 'user__email', 'payment_reference')
    readonly_fields = (
        'user',
        'service_slug',
        'product',
        'is_paid',
        'trial_used',
        'has_active_access',
        'expires_at',
        'payment_reference',
        'created_at',
        'updated_at',
    )

    @admin.display(boolean=True, description="Has Active Access")
    def has_active_access(self, obj):
        return obj.has_active_access

    def has_add_permission(self, request):
        return False
