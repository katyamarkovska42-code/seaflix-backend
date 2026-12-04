
from django.contrib import admin

from google_calendar.models import (
    GoogleCalendarConnection,
    GoogleCalendarEvent,
)


@admin.register(GoogleCalendarConnection)
class GoogleCalendarConnectionAdmin(admin.ModelAdmin):
    list_display = ('user', 'connected_at', 'updated_at')
    search_fields = ('user__username', 'user__email')


@admin.register(GoogleCalendarEvent)
class GoogleCalendarEventAdmin(admin.ModelAdmin):
    list_display = (
        'registration',
        'connection',
        'google_event_id',
        'created_at',
    )
    search_fields = (
        'registration__user__username',
        'registration__screening__film__title',
        'google_event_id',
    )
