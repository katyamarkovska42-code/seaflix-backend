from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from films.models import Film
from screenings.models import Auditorium, Registration, Screening
from users.models import User


class RegistrationApiTestCase(APITestCase):
    def setUp(self):
        self.film = Film.objects.create(
            title='Інтерстеллар',
            release_year=2014,
            duration_minutes=120,
        )
        self.auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=2,
        )
        self.screening = Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=timezone.now() + timedelta(days=1),
        )
        self.users = [
            User.objects.create_user(
                username=f'user{i}',
                email=f'user{i}@example.com',
                password='StrongPass!9274',
            )
            for i in range(4)
        ]
        self.url = reverse('screening-registration', args=[self.screening.id])

    def register(self, user):
        self.client.force_authenticate(user=user)
        return self.client.post(self.url)

    def cancel(self, user):
        self.client.force_authenticate(user=user)
        return self.client.delete(self.url)

    def get_status(self, user):
        return Registration.objects.get(user=user, screening=self.screening).status


class RegisterTests(RegistrationApiTestCase):
    def test_user_can_register(self):
        response = self.register(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'registered')

    def test_anonymous_cannot_register(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_repeat_registration_returns_409(self):
        self.register(self.users[0])
        response = self.register(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Registration.objects.count(), 1)

    def test_user_is_waitlisted_when_no_seats(self):
        self.register(self.users[0])
        self.register(self.users[1])
        response = self.register(self.users[2])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'waitlisted')

    def test_cannot_register_for_cancelled_screening(self):
        self.screening.status = Screening.Status.CANCELLED
        self.screening.save()
        response = self.register(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_register_for_past_screening(self):
        Screening.objects.filter(id=self.screening.id).update(
            starts_at=timezone.now() - timedelta(hours=1),
        )
        response = self.register(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_for_missing_screening_returns_404(self):
        self.client.force_authenticate(user=self.users[0])
        response = self.client.post(reverse('screening-registration', args=[999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_available_seats_in_screening(self):
        self.register(self.users[0])
        response = self.client.get(reverse('screening-detail', args=[self.screening.id]))
        self.assertEqual(response.data['available_seats'], 1)

    def test_available_seats_in_screening_list(self):
        self.register(self.users[0])
        self.register(self.users[1])
        self.register(self.users[2])
        response = self.client.get(reverse('screening-list'))
        self.assertEqual(response.data['results'][0]['available_seats'], 0)

    def test_screening_list_query_count_does_not_grow(self):
        for day in range(2, 6):
            Screening.objects.create(
                film=self.film,
                auditorium=self.auditorium,
                starts_at=timezone.now() + timedelta(days=day),
            )
        with self.assertNumQueries(2):
            self.client.get(reverse('screening-list'))


class CancelTests(RegistrationApiTestCase):
    def test_user_can_cancel_registration(self):
        self.register(self.users[0])
        response = self.cancel(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.get_status(self.users[0]), 'cancelled')

    def test_cancel_without_registration_returns_404(self):
        response = self.cancel(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_first_waitlisted_user_is_promoted_after_cancel(self):
        self.register(self.users[0])
        self.register(self.users[1])
        self.register(self.users[2])
        self.register(self.users[3])
        self.cancel(self.users[0])
        self.assertEqual(self.get_status(self.users[2]), 'registered')
        self.assertEqual(self.get_status(self.users[3]), 'waitlisted')

    def test_cancelling_waitlisted_does_not_promote_anyone(self):
        self.register(self.users[0])
        self.register(self.users[1])
        self.register(self.users[2])
        self.register(self.users[3])
        self.cancel(self.users[2])
        self.assertEqual(self.get_status(self.users[3]), 'waitlisted')

    def test_cannot_cancel_after_screening_started(self):
        self.register(self.users[0])
        Screening.objects.filter(id=self.screening.id).update(
            starts_at=timezone.now() - timedelta(minutes=10),
        )
        response = self.cancel(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.get_status(self.users[0]), 'registered')

    def test_waitlist_order_does_not_change_after_edit(self):
        self.register(self.users[0])
        self.register(self.users[1])
        self.register(self.users[2])
        self.register(self.users[3])
        first_in_queue = Registration.objects.get(user=self.users[2], screening=self.screening)
        first_in_queue.attended = False
        first_in_queue.save()
        self.cancel(self.users[0])
        self.assertEqual(self.get_status(self.users[2]), 'registered')
        self.assertEqual(self.get_status(self.users[3]), 'waitlisted')
        
    def test_user_can_register_again_after_cancel(self):
        self.register(self.users[0])
        self.cancel(self.users[0])
        response = self.register(self.users[0])
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Registration.objects.count(), 1)


class MyRegistrationsTests(RegistrationApiTestCase):
    def test_user_sees_only_own_active_registrations(self):
        self.register(self.users[0])
        self.register(self.users[1])
        self.client.force_authenticate(user=self.users[0])
        response = self.client.get(reverse('my-registrations'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_anonymous_cannot_see_registrations(self):
        response = self.client.get(reverse('my-registrations'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
