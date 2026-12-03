from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from films.models import Film
from screenings.models import Auditorium, Registration, Screening
from users.models import User


class AttendanceApiTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            password='StrongPass!9274',
            is_staff=True,
        )
        self.film = Film.objects.create(
            title='Інтерстеллар',
            release_year=2014,
            duration_minutes=120,
        )
        self.auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=3,
        )
        self.screening = Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=timezone.now() + timedelta(days=1),
        )
        self.public_user = self.create_user('public', show_participation=True)
        self.hidden_user = self.create_user('hidden', show_participation=False)
        self.other_user = self.create_user('other', show_participation=True)
        self.waitlisted_user = self.create_user('waiting', show_participation=True)

        for user in [self.public_user, self.hidden_user, self.other_user]:
            self.create_registration(user, Registration.Status.REGISTERED)
        self.create_registration(self.waitlisted_user, Registration.Status.WAITLISTED)

    def create_user(self, username, show_participation):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            password='StrongPass!9274',
            show_participation=show_participation,
        )

    def create_registration(self, user, registration_status):
        return Registration.objects.create(
            user=user,
            screening=self.screening,
            status=registration_status,
        )

    def start_screening(self):
        Screening.objects.filter(id=self.screening.id).update(
            starts_at=timezone.now() - timedelta(hours=1),
        )

    def participants_url(self):
        return reverse('screening-participants', args=[self.screening.id])

    def attendance_url(self):
        return reverse('screening-attendance', args=[self.screening.id])


class ParticipantsTests(AttendanceApiTestCase):
    def test_user_sees_only_public_participants(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.participants_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        usernames = [item['username'] for item in response.data]
        self.assertEqual(usernames, ['public', 'other'])

    def test_user_does_not_see_emails(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(self.participants_url())
        self.assertNotIn('email', response.data[0])

    def test_admin_sees_all_registered_participants(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.participants_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)
        self.assertIn('email', response.data[0])

    def test_anonymous_cannot_see_participants(self):
        response = self.client.get(self.participants_url())
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class MarkAttendanceTests(AttendanceApiTestCase):
    def test_admin_marks_attendance_after_start(self):
        self.start_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.attendance_url(),
            {'user': self.public_user.id, 'attended': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        registration = Registration.objects.get(user=self.public_user, screening=self.screening)
        self.assertTrue(registration.attended)

    def test_cannot_mark_attendance_before_start(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.attendance_url(),
            {'user': self.public_user.id, 'attended': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_mark_attendance_for_cancelled_screening(self):
        self.start_screening()
        Screening.objects.filter(id=self.screening.id).update(
            status=Screening.Status.CANCELLED,
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.attendance_url(),
            {'user': self.public_user.id, 'attended': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        registration = Registration.objects.get(user=self.public_user, screening=self.screening)
        self.assertFalse(registration.attended)
        
    def test_cannot_mark_waitlisted_user(self):
        self.start_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            self.attendance_url(),
            {'user': self.waitlisted_user.id, 'attended': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_invalid_data_returns_400(self):
        self.start_screening()
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.attendance_url(), {'user': 'abc'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_cannot_mark_attendance(self):
        self.start_screening()
        self.client.force_authenticate(user=self.public_user)
        response = self.client.post(
            self.attendance_url(),
            {'user': self.public_user.id, 'attended': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class AttendanceStatsTests(AttendanceApiTestCase):
    def test_screening_stats(self):
        self.start_screening()
        Registration.objects.filter(user=self.public_user).update(attended=True)
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(self.attendance_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['capacity'], 3)
        self.assertEqual(response.data['registered_count'], 3)
        self.assertEqual(response.data['waitlisted_count'], 1)
        self.assertEqual(response.data['attended_count'], 1)
        self.assertEqual(response.data['attendance_rate'], 33.3)

    def test_overall_stats_count_only_past_screenings(self):
        self.start_screening()
        Registration.objects.filter(
            user__in=[self.public_user, self.hidden_user],
        ).update(attended=True)
        future_screening = Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=timezone.now() + timedelta(days=3),
        )
        Registration.objects.create(
            user=self.public_user,
            screening=future_screening,
            status=Registration.Status.REGISTERED,
        )
        self.client.force_authenticate(user=self.admin)
        response = self.client.get(reverse('attendance-stats'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['screenings_count'], 1)
        self.assertEqual(response.data['registered_count'], 3)
        self.assertEqual(response.data['attended_count'], 2)
        self.assertEqual(response.data['attendance_rate'], 66.7)

    def test_user_cannot_see_stats(self):
        self.client.force_authenticate(user=self.public_user)
        response = self.client.get(reverse('attendance-stats'))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
