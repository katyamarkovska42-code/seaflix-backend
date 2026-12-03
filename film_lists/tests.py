from rest_framework.test import APITestCase
from rest_framework import status

from films.models import Film
from users.models import User
from film_lists.models import UserFilmList


class UserFilmListTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='list_user',
            email='list_user@example.com',
            password='StrongPass!9274',
        )

        self.other_user = User.objects.create_user(
            username='other_user',
            email='other_user@example.com',
            password='AnotherStrongPass!9274',
        )

        self.film = Film.objects.create(
            title='Test Film',
            original_title='Test Film Original',
            release_year=2024,
            duration_minutes=120,
            description='Test description',
            country='Ukraine',
        )

        self.url = '/api/my-films/'
        self.client.force_authenticate(user=self.user)

    def test_user_can_add_film_to_personal_list(self):
        response = self.client.post(
            self.url,
            {
                'film': self.film.id,
                'status': 'want_to_watch',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            UserFilmList.objects.filter(
                user=self.user,
                film=self.film,
            ).exists()
        )

    def test_user_cannot_add_same_film_twice(self):
        UserFilmList.objects.create(
            user=self.user,
            film=self.film,
        )

        response = self.client.post(
            self.url,
            {
                'film': self.film.id,
                'status': 'want_to_watch',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_can_see_only_own_films(self):
        UserFilmList.objects.create(
            user=self.user,
            film=self.film,
        )

        other_film = Film.objects.create(
            title='Other Film',
            release_year=2023,
            duration_minutes=100,
        )

        UserFilmList.objects.create(
            user=self.other_user,
            film=other_film,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(
            response.data['results'][0]['film'],
            self.film.id,
        )

    def test_user_cannot_access_another_users_film_entry(self):
        other_entry = UserFilmList.objects.create(
            user=self.other_user,
            film=self.film,
        )

        response = self.client.get(
            f'{self.url}{other_entry.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_user_cannot_access_personal_list(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
