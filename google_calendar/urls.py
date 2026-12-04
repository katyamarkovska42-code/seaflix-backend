
from django.urls import path

from google_calendar.views import (
    GoogleCalendarConnectView,
    GoogleCalendarCallbackView,
)


urlpatterns = [
    path(
        'connect/',
        GoogleCalendarConnectView.as_view(),
        name='google-calendar-connect',
    ),
    path(
        'callback/',
        GoogleCalendarCallbackView.as_view(),
        name='google-calendar-callback',
    ),
]
