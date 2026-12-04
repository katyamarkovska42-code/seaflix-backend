from drf_spectacular.utils import (
    OpenApiParameter,
    extend_schema,
    inline_serializer,
)
from rest_framework import serializers


GOOGLE_CALENDAR_TAG = 'Google Calendar'

ERROR_RESPONSE = inline_serializer(
    name='GoogleCalendarError',
    fields={'error': serializers.CharField()},
)


google_calendar_connect_schema = extend_schema(
    tags=[GOOGLE_CALENDAR_TAG],
    summary='Get Google authorization URL',
    description='Open the returned URL to connect Google Calendar.',
    responses={
        200: inline_serializer(
            name='GoogleCalendarConnect',
            fields={'authorization_url': serializers.URLField()},
        ),
    },
)

google_calendar_callback_schema = extend_schema(
    tags=[GOOGLE_CALENDAR_TAG],
    summary='Google OAuth callback',
    description='Google redirects here after the user allows access.',
    parameters=[
        OpenApiParameter('state', str, required=True),
        OpenApiParameter('code', str),
        OpenApiParameter('error', str),
    ],
    responses={
        200: inline_serializer(
            name='GoogleCalendarConnected',
            fields={'message': serializers.CharField()},
        ),
        400: ERROR_RESPONSE,
        404: ERROR_RESPONSE,
    },
)
