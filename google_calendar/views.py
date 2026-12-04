import json
import logging
import secrets

from django.core import signing
from django.core.cache import cache
from django.core.signing import BadSignature, SignatureExpired
from django.contrib.auth import get_user_model
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from google_calendar.models import GoogleCalendarConnection
from google_calendar.schema import (
    google_calendar_callback_schema,
    google_calendar_connect_schema,
)
from google_calendar.services import create_google_oauth_flow


logger = logging.getLogger(__name__)

class GoogleCalendarConnectView(APIView):
    permission_classes = [IsAuthenticated]

    @google_calendar_connect_schema
    def get(self, request):
        state_data = {
            'user_id': request.user.pk,
            'nonce': secrets.token_urlsafe(32),
        }

        state = signing.dumps(
            state_data,
            salt='google-calendar-oauth',
        )

        flow = create_google_oauth_flow(state=state)

        authorization_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent',
        )

        cache.set(
            f'google_oauth_verifier_{state}',
            flow.code_verifier,
            timeout=600,
        )

        return Response({
            'authorization_url': authorization_url,
        })


class GoogleCalendarCallbackView(APIView):
    permission_classes = []

    @google_calendar_callback_schema
    def get(self, request):
        state = request.query_params.get('state')

        if not state or 'error' in request.query_params:
            return Response(
                {'error': 'Google authorization was cancelled or failed.'},
                status=400,
            )

        try:
            state_data = signing.loads(
                state,
                salt='google-calendar-oauth',
                max_age=600,
            )
        except (BadSignature, SignatureExpired):
            return Response(
                {'error': 'Invalid or expired OAuth state.'},
                status=400,
            )

        user_id = state_data.get('user_id')

        User = get_user_model()

        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=404,
            )

        code_verifier = cache.get(
            f'google_oauth_verifier_{state}'
        )

        if not code_verifier:
            return Response(
                {'error': 'OAuth verification session expired. Please try again.'},
                status=400,
            )

        flow = create_google_oauth_flow(
            state=state,
            code_verifier=code_verifier,
        )

        try:
            flow.fetch_token(
                authorization_response=request.build_absolute_uri()
            )
        except Exception:
            logger.exception("Google OAuth token exchange failed")
            return Response(
                {'error': 'Could not complete Google authorization.'},
                status=400,
            )
        finally:
            cache.delete(f'google_oauth_verifier_{state}')

        credentials = flow.credentials

        GoogleCalendarConnection.objects.update_or_create(
            user=user,
            defaults={
                'credentials': json.loads(credentials.to_json()),
            },
        )

        return Response({
            'message': 'Google Calendar connected successfully.'
        })