from django.conf import settings
from django.db import models


class GoogleCalendarConnection(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='google_calendar_connection',
    )
    credentials = models.JSONField()
    connected_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Google Calendar connection: {self.user}'



class GoogleCalendarEvent(models.Model):
    connection = models.ForeignKey(
        GoogleCalendarConnection,
        on_delete=models.CASCADE,
        related_name='events',
    )
    registration = models.OneToOneField(
        'screenings.Registration',
        on_delete=models.CASCADE,
        related_name='google_calendar_event',
    )
    google_event_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['connection', 'google_event_id'],
                name='unique_google_event_per_connection',
            ),
        ]

    def __str__(self):
        return f'Google Calendar event: {self.registration}'
