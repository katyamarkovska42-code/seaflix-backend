from django.contrib import admin

from screenings.models import Auditorium, Registration, Screening


@admin.register(Auditorium)
class AuditoriumAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'building',
        'capacity',
        'is_active',
    )
    search_fields = (
        'name',
        'building',
    )
    list_filter = (
        'building',
        'is_active',
    )
    ordering = ('building', 'name')


@admin.register(Screening)
class ScreeningAdmin(admin.ModelAdmin):
    list_display = (
        'film',
        'auditorium',
        'starts_at',
        'ends_at',
        'status',
    )
    list_filter = (
        'status',
        'auditorium',
    )
    search_fields = (
        'film__title',
        'auditorium__name',
    )
    readonly_fields = (
        'ends_at',
        'created_by',
        'created_at',
        'updated_at',
    )
    ordering = ('starts_at',)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'screening',
        'status',
        'attended',
        'created_at',
    )
    list_filter = (
        'status',
        'attended',
    )
    search_fields = (
        'user__username',
        'screening__film__title',
    )
    ordering = ('-created_at',)
