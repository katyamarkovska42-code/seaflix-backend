from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from films.models import Film
from screenings.models import Auditorium, Screening
from users.models import User


class ScreeningApiTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            password='StrongPass!9274',
            is_staff=True,
        )
        self.user = User.objects.create_user(
            username='viewer',
            email='viewer@example.com',
            password='StrongPass!9274',
        )
        self.film = Film.objects.create(
            title='Інтерстеллар',
            release_year=2014,
            duration_minutes=120,
        )
        self.auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=40,
        )
        self.start = timezone.now() + timedelta(days=1)
        self.list_url = reverse('screening-list')

    def payload(self, starts_at=None, auditorium=None):
        return {
            'film': self.film.id,
            'auditorium': (auditorium or self.auditorium).id,
            'starts_at': (starts_at or self.start).isoformat(),
        }

    def create_screening(self, starts_at=None):
        return Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=starts_at or self.start,
        )


class AuditoriumApiTests(ScreeningApiTestCase):
    def test_anyone_can_list_auditoriums(self):
        response = self.client.get(reverse('auditorium-list'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_admin_can_create_auditorium(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse('auditorium-list'),
            {'name': '3-301', 'building': 'Корпус 3', 'capacity': 30},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_user_cannot_create_auditorium(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            reverse('auditorium-list'),
            {'name': '3-301', 'building': 'Корпус 3', 'capacity': 30},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_auditorium_with_screenings_cannot_be_deleted(self):
        self.create_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(
            reverse('auditorium-detail', args=[self.auditorium.id])
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Auditorium.objects.filter(id=self.auditorium.id).exists())


class ScreeningListApiTests(ScreeningApiTestCase):
    def test_anyone_can_list_screenings(self):
        self.create_screening()
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['film_details']['title'], 'Інтерстеллар')

    def test_filter_screenings_by_date(self):
        self.create_screening()
        self.create_screening(self.start + timedelta(days=3))
        response = self.client.get(self.list_url, {'date': timezone.localtime(self.start).date().isoformat()})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_get_screening_detail(self):
        screening = self.create_screening()
        response = self.client.get(reverse('screening-detail', args=[screening.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], screening.id)

    def test_get_missing_screening_returns_404(self):
        response = self.client.get(reverse('screening-detail', args=[999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ScreeningCreateApiTests(ScreeningApiTestCase):
    def test_admin_can_create_screening(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.list_url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        screening = Screening.objects.get(id=response.data['id'])
        self.assertEqual(screening.created_by, self.admin)
        self.assertEqual(screening.ends_at, screening.starts_at + timedelta(minutes=120))

    def test_anonymous_cannot_create_screening(self):
        response = self.client.post(self.list_url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_cannot_create_screening(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.list_url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_screening_in_past_returns_400(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.list_url,
            self.payload(starts_at=timezone.now() - timedelta(days=1)),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_overlapping_screening_returns_409(self):
        self.create_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.list_url,
            self.payload(starts_at=self.start + timedelta(minutes=30)),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Screening.objects.count(), 1)

    def test_inactive_auditorium_returns_400(self):
        self.auditorium.is_active = False
        self.auditorium.save()
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.list_url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('auditorium', response.data)


class ScreeningUpdateApiTests(ScreeningApiTestCase):
    def test_admin_can_cancel_screening(self):
        screening = self.create_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            reverse('screening-detail', args=[screening.id]),
            {'status': 'cancelled'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        screening.refresh_from_db()
        self.assertEqual(screening.status, Screening.Status.CANCELLED)

    def test_user_cannot_update_screening(self):
        screening = self.create_screening()
        self.client.force_authenticate(user=self.user)
        response = self.client.patch(
            reverse('screening-detail', args=[screening.id]),
            {'description': 'Змінено'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_moving_screening_into_busy_time_returns_409(self):
        self.create_screening()
        second = self.create_screening(self.start + timedelta(hours=3))
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            reverse('screening-detail', args=[second.id]),
            {'starts_at': (self.start + timedelta(minutes=60)).isoformat()},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_admin_can_delete_screening(self):
        screening = self.create_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.delete(reverse('screening-detail', args=[screening.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Screening.objects.filter(id=screening.id).exists())
