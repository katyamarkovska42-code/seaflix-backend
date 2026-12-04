
from google_auth_oauthlib.flow import Flow

from django.conf import settings

import json

import logging

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from google_calendar.models import GoogleCalendarConnection

from django.utils import timezone
from screenings.models import Registration
from google_calendar.models import GoogleCalendarEvent

logger = logging.getLogger(__name__)

def create_google_oauth_flow(state=None, code_verifier=None):
    client_config = {
        'web': {
            'client_id': settings.GOOGLE_CLIENT_ID,
            'client_secret': settings.GOOGLE_CLIENT_SECRET,
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'redirect_uris': [settings.GOOGLE_REDIRECT_URI],
        }
    }

    flow = Flow.from_client_config(
        client_config,
        scopes=settings.GOOGLE_CALENDAR_SCOPES,
        state=state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=(code_verifier is None),
    )

    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI

    return flow


def get_google_calendar_service(user):
    connection = GoogleCalendarConnection.objects.get(user=user)

    stored_credentials = connection.credentials

    # Support both old JSON strings and new dictionaries.
    if isinstance(stored_credentials, str):
        stored_credentials = json.loads(stored_credentials)

    credentials = Credentials.from_authorized_user_info(
        stored_credentials,
        scopes=settings.GOOGLE_CALENDAR_SCOPES,
    )

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        connection.credentials = json.loads(credentials.to_json())
        connection.save(update_fields=['credentials', 'updated_at'])

    if not credentials.valid:
        raise ValueError('Google Calendar credentials are invalid.')

    return build(
        'calendar',
        'v3',
        credentials=credentials,
        cache_discovery=False,
    )


def create_calendar_event(registration):
    if registration.status != Registration.Status.REGISTERED:
        return None

    if registration.screening.starts_at <= timezone.now():
        return None

    try:
        connection = GoogleCalendarConnection.objects.get(
            user=registration.user
        )
    except GoogleCalendarConnection.DoesNotExist:
        return None

    existing_event = GoogleCalendarEvent.objects.filter(
        registration=registration
    ).first()

    if existing_event:
        return existing_event

    service = get_google_calendar_service(registration.user)

    screening = registration.screening
    film = screening.film
    auditorium = screening.auditorium

    event = {
        'summary': f'Seatflix: {film.title}',
        'description': screening.description or (
            f'Your registration for the film screening: {film.title}'
        ),
        'location': f'{auditorium.name}, {auditorium.building}',
        'start': {
            'dateTime': screening.starts_at.isoformat(),
            'timeZone': settings.TIME_ZONE,
        },
        'end': {
            'dateTime': screening.ends_at.isoformat(),
            'timeZone': settings.TIME_ZONE,
        },
    }

    google_event = service.events().insert(
        calendarId='primary',
        body=event,
    ).execute()

    return GoogleCalendarEvent.objects.create(
        connection=connection,
        registration=registration,
        google_event_id=google_event['id'],
    )



def delete_calendar_event(registration):
    try:
        calendar_event = GoogleCalendarEvent.objects.select_related(
            'connection'
        ).get(registration=registration)
    except GoogleCalendarEvent.DoesNotExist:
        return

    service = get_google_calendar_service(registration.user)

    service.events().delete(
        calendarId='primary',
        eventId=calendar_event.google_event_id,
    ).execute()

    calendar_event.delete()



def update_calendar_event(registration):
    if registration.status != Registration.Status.REGISTERED:
        delete_calendar_event(registration)
        return None

    screening = registration.screening

    if screening.status != screening.Status.SCHEDULED:
        delete_calendar_event(registration)
        return None

    if screening.starts_at <= timezone.now():
        delete_calendar_event(registration)
        return None

    calendar_event = GoogleCalendarEvent.objects.filter(
        registration=registration
    ).first()

    if not calendar_event:
        return create_calendar_event(registration)

    service = get_google_calendar_service(registration.user)

    event = {
        'summary': f'Seatflix: {screening.film.title}',
        'description': screening.description or (
            f'Your registration for the film screening: {screening.film.title}'
        ),
        'location': (
            f'{screening.auditorium.name}, '
            f'{screening.auditorium.building}'
        ),
        'start': {
            'dateTime': screening.starts_at.isoformat(),
            'timeZone': settings.TIME_ZONE,
        },
        'end': {
            'dateTime': screening.ends_at.isoformat(),
            'timeZone': settings.TIME_ZONE,
        },
    }

    service.events().update(
        calendarId='primary',
        eventId=calendar_event.google_event_id,
        body=event,
    ).execute()

    return calendar_event


def safe_create_calendar_event(registration):
    try:
        create_calendar_event(registration)
    except Exception:
        logger.exception(
            'Failed to create Google Calendar event for registration %s',
            registration.pk,
        )

def safe_delete_calendar_event(registration):
    try:
        delete_calendar_event(registration)
    except Exception:
        logger.exception(
            'Failed to delete Google Calendar event for registration %s',
            registration.pk,
        )

def safe_update_calendar_event(registration):
    try:
        update_calendar_event(registration)
    except Exception:
        logger.exception(
            'Failed to update Google Calendar event for registration %s',
            registration.pk,
        )