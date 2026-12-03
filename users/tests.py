from rest_framework.test import APITestCase
from rest_framework import status

from users.models import User


class UserRegistrationTests(APITestCase):
    def setUp(self):
        self.url = '/api/users/register/'
        self.valid_data = {
            'username': 'new_user',
            'email': 'new_user@example.com',
            'password': 'StrongPass!9274',
            'first_name': 'New',
            'last_name': 'User',
        }

    def test_user_can_register(self):
        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            User.objects.filter(username='new_user').exists()
        )

    def test_registration_requires_email(self):
        data = self.valid_data.copy()
        data.pop('email')

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_registration_requires_unique_email(self):
        User.objects.create_user(
            username='existing_user',
            email='new_user@example.com',
            password='AnotherStrongPass!9274',
        )

        response = self.client.post(
            self.url,
            self.valid_data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_registration_rejects_weak_password(self):
        data = self.valid_data.copy()
        data['password'] = 'password'

        response = self.client.post(
            self.url,
            data,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class UserProfileTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='profile_user',
            email='profile@example.com',
            password='StrongPass!9274',
        )
        self.url = '/api/users/me/'

    def test_authenticated_user_can_view_profile(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'profile_user')

    def test_authenticated_user_can_update_profile(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.patch(
            self.url,
            {'first_name': 'Updated'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Updated')

    def test_anonymous_user_cannot_view_profile(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
