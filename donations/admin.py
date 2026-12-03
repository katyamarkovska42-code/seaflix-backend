from django.contrib import admin

from donations.models import Donation


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'amount',
        'currency',
        'status',
        'created_at',
    )
    list_filter = ('status', 'currency', 'created_at')
    search_fields = ('user__username', 'payment_reference')
    readonly_fields = (
        'user',
        'amount',
        'currency',
        'status',
        'payment_reference',
        'created_at',
        'updated_at',
    )
