from unittest.mock import patch, Mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from rest_framework.test import APIClient

from google_calendar.models import GoogleCalendarConnection
from google_calendar.services import get_google_calendar_service


User = get_user_model()
class GoogleCalendarConnectTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='calendar_test_user',
            password='test-password-123',
        )
        self.url = reverse('google-calendar-connect')

    @patch('google_calendar.views.create_google_oauth_flow')
    def test_authenticated_user_gets_authorization_url(self, mock_flow):
        self.client.force_authenticate(user=self.user)

        flow = Mock()
        flow.code_verifier = "test-verifier"
        flow.authorization_url.return_value = (
            'https://accounts.google.com/o/oauth2/auth',
            'test-state',
        )

        mock_flow.return_value = flow

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data['authorization_url'],
            'https://accounts.google.com/o/oauth2/auth',
        )
        mock_flow.assert_called_once()


class GoogleCalendarCallbackTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse('google-calendar-callback')

    def test_callback_returns_400_when_authorization_cancelled(self):
        response = self.client.get(
            self.url,
            {'error': 'access_denied'},
        )

        self.assertEqual(response.status_code, 400)

    def test_callback_returns_400_for_invalid_state(self):
        response = self.client.get(
            self.url,
            {'state': 'invalid-state'},
        )

        self.assertEqual(response.status_code, 400)

    @patch('google_calendar.views.create_google_oauth_flow')
    def test_callback_saves_credentials_as_dictionary(self, mock_flow):
        from django.core import signing
        from google_calendar.models import GoogleCalendarConnection

        user = User.objects.create_user(
            username='oauth_callback_user',
            password='test-password-123',
        )

        state = signing.dumps(
            {
                'user_id': user.pk,
                'nonce': 'test-nonce',
            },
            salt='google-calendar-oauth',
        )

        credentials = Mock()
        credentials.to_json.return_value = (
            '{"token": "test-token", "refresh_token": "test-refresh"}'
        )

        flow = Mock()
        flow.credentials = credentials
        mock_flow.return_value = flow

        cache.set(f"google_oauth_verifier_{state}", "test-verifier")

        response = self.client.get(
            self.url,
            {'state': state, 'code': 'test-code'},
        )

        self.assertEqual(response.status_code, 200)

        connection = GoogleCalendarConnection.objects.get(user=user)

        self.assertIsInstance(connection.credentials, dict)
        self.assertEqual(
            connection.credentials['token'],
            'test-token',
        )

        flow.fetch_token.assert_called_once()


class GoogleCalendarServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='calendar_service_user',
            password='test-password-123',
        )

        self.connection = GoogleCalendarConnection.objects.create(
            user=self.user,
            credentials={
                'token': 'old-token',
                'refresh_token': 'test-refresh-token',
                'token_uri': 'https://oauth2.googleapis.com/token',
                'client_id': 'test-client-id',
                'client_secret': 'test-client-secret',
                'scopes': settings.GOOGLE_CALENDAR_SCOPES,
                'expiry': '2020-01-01T00:00:00Z',
            },
        )

    @patch('google_calendar.services.build')
    @patch('google_calendar.services.Request')
    @patch('google_calendar.services.Credentials.from_authorized_user_info')
    def test_expired_credentials_are_refreshed_and_saved(
        self,
        mock_credentials_factory,
        mock_request,
        mock_build,
    ):
        credentials = Mock()
        credentials.expired = True
        credentials.refresh_token = 'test-refresh-token'
        credentials.valid = True
        credentials.to_json.return_value = (
            '{"token": "new-token", "refresh_token": "test-refresh-token"}'
        )

        mock_credentials_factory.return_value = credentials
        mock_build.return_value = 'calendar-service'

        result = get_google_calendar_service(self.user)

        credentials.refresh.assert_called_once()
        self.connection.refresh_from_db()

        self.assertEqual(
            self.connection.credentials['token'],
            'new-token',
        )
        self.assertEqual(result, 'calendar-service')
        mock_build.assert_called_once()
