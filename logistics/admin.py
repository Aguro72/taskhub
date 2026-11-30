from django.contrib import admin
from .models import CourierDispatch, Recipient


@admin.register(Recipient)
class RecipientAdmin(admin.ModelAdmin):
    list_display = ('name', 'group', 'address', 'updated_at')
    list_filter = ('group',)
    search_fields = ('name', 'address')


@admin.register(CourierDispatch)
class CourierDispatchAdmin(admin.ModelAdmin):
    list_display = (
        'dispatch_code',
        'recipient_name_snapshot',
        'bill_no',
        'policy_no',
        'courier_partner',
        'courier_waybill_no',
        'dispatch_datetime',
        'group',
    )
    list_filter = ('courier_partner', 'group', 'dispatch_datetime')
    search_fields = ('dispatch_code', 'recipient_name_snapshot', 'bill_no', 'policy_no', 'courier_waybill_no')
    readonly_fields = ('dispatch_code', 'created_at')
