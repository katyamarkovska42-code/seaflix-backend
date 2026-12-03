from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from films.models import Film
from screenings.models import Auditorium, Screening
from users.models import User


class NotificationTestCase(APITestCase):
    def setUp(self):
        self.admin = self.create_user('admin', is_staff=True)
        self.first = self.create_user('first')
        self.second = self.create_user('second')
        self.film = Film.objects.create(
            title='Інтерстеллар',
            release_year=2014,
            duration_minutes=120,
        )
        self.auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=1,
        )
        self.screening = Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=timezone.now() + timedelta(days=2),
        )
        self.registration_url = reverse('screening-registration', args=[self.screening.id])
        self.detail_url = reverse('screening-detail', args=[self.screening.id])

    def create_user(self, username, is_staff=False):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            password='StrongPass!9274',
            is_staff=is_staff,
        )

    def register(self, user):
        self.client.force_authenticate(user=user)
        return self.client.post(self.registration_url)

    def cancel(self, user):
        self.client.force_authenticate(user=user)
        return self.client.delete(self.registration_url)


class RegistrationEmailTests(NotificationTestCase):
    def test_registration_sends_confirmation(self):
        self.register(self.first)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['first@example.com'])
        self.assertIn('Registration confirmed', mail.outbox[0].subject)
        self.assertIn('Інтерстеллар', mail.outbox[0].body)

    def test_waitlist_registration_sends_waitlist_email(self):
        self.register(self.first)
        self.register(self.second)
        self.assertIn('waitlist', mail.outbox[1].subject)
        self.assertEqual(mail.outbox[1].to, ['second@example.com'])

    def test_cancel_sends_cancellation_email(self):
        self.register(self.first)
        mail.outbox.clear()
        self.cancel(self.first)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Registration cancelled', mail.outbox[0].subject)

    def test_promoted_user_gets_seat_available_email(self):
        self.register(self.first)
        self.register(self.second)
        mail.outbox.clear()
        self.cancel(self.first)
        recipients = {message.to[0]: message.subject for message in mail.outbox}
        self.assertIn('A seat is available', recipients['second@example.com'])

    def test_failed_registration_sends_no_email(self):
        self.register(self.first)
        mail.outbox.clear()
        self.register(self.first)
        self.assertEqual(len(mail.outbox), 0)


class ScreeningChangeEmailTests(NotificationTestCase):
    def setUp(self):
        super().setUp()
        self.register(self.first)
        self.register(self.second)
        mail.outbox.clear()
        self.client.force_authenticate(user=self.admin)

    def test_time_change_notifies_participants_and_waitlist(self):
        new_time = self.screening.starts_at + timedelta(hours=3)
        self.client.patch(self.detail_url, {'starts_at': new_time.isoformat()}, format='json')
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('changed', mail.outbox[0].subject)

    def test_auditorium_change_notifies_participants(self):
        other = Auditorium.objects.create(name='3-301', building='Корпус 3', capacity=30)
        self.client.patch(self.detail_url, {'auditorium': other.id}, format='json')
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('3-301', mail.outbox[0].body)

    def test_cancelling_screening_notifies_participants(self):
        self.client.patch(self.detail_url, {'status': 'cancelled'}, format='json')
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('cancelled', mail.outbox[0].subject)

    def test_description_change_sends_no_email(self):
        self.client.patch(self.detail_url, {'description': 'Обговорення після показу'}, format='json')
        self.assertEqual(len(mail.outbox), 0)

    def test_cancelled_user_is_not_notified(self):
        self.client.force_authenticate(user=self.second)
        self.client.delete(self.registration_url)
        mail.outbox.clear()
        self.client.force_authenticate(user=self.admin)
        self.client.patch(self.detail_url, {'status': 'cancelled'}, format='json')
        self.assertEqual([message.to[0] for message in mail.outbox], ['first@example.com'])


class ReminderCommandTests(NotificationTestCase):
    def run_command(self):
        call_command('send_screening_reminders', stdout=StringIO())

    def move_screening_soon(self, **extra):
        Screening.objects.filter(id=self.screening.id).update(
            starts_at=timezone.now() + timedelta(hours=5),
            **extra,
        )

    def test_reminder_sent_for_screening_within_24_hours(self):
        self.register(self.first)
        self.move_screening_soon()
        mail.outbox.clear()
        self.run_command()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('reminder', mail.outbox[0].subject)

    def test_reminder_is_sent_only_once(self):
        self.register(self.first)
        self.move_screening_soon()
        mail.outbox.clear()
        self.run_command()
        self.run_command()
        self.assertEqual(len(mail.outbox), 1)

    def test_no_reminder_for_far_screening(self):
        self.register(self.first)
        mail.outbox.clear()
        self.run_command()
        self.assertEqual(len(mail.outbox), 0)

    def test_waitlisted_user_gets_no_reminder(self):
        self.register(self.first)
        self.register(self.second)
        self.move_screening_soon()
        mail.outbox.clear()
        self.run_command()
        self.assertEqual([message.to[0] for message in mail.outbox], ['first@example.com'])

    def test_no_reminder_for_cancelled_screening(self):
        self.register(self.first)
        self.move_screening_soon(status=Screening.Status.CANCELLED)
        mail.outbox.clear()
        self.run_command()
        self.assertEqual(len(mail.outbox), 0)

    def test_moved_screening_gets_reminder_again(self):
        self.register(self.first)
        self.move_screening_soon(reminder_sent=True)
        self.client.force_authenticate(user=self.admin)
        self.client.patch(
            self.detail_url,
            {'starts_at': (timezone.now() + timedelta(hours=8)).isoformat()},
            format='json',
        )
        mail.outbox.clear()
        self.run_command()
        self.assertEqual(len(mail.outbox), 1)

    def test_reminder_is_retried_after_send_failure(self):
        self.register(self.first)
        self.move_screening_soon()
        mail.outbox.clear()
        with patch('notifications.emails.send_mail', side_effect=OSError('SMTP error')):
            with self.assertLogs('notifications.emails', level='ERROR'):
                self.run_command()
        self.screening.refresh_from_db()
        self.assertFalse(self.screening.reminder_sent)

        self.run_command()
        self.screening.refresh_from_db()
        self.assertTrue(self.screening.reminder_sent)
        self.assertEqual(len(mail.outbox), 1)

    def test_reopened_screening_gets_reminder_again(self):
        self.register(self.first)
        self.move_screening_soon(status=Screening.Status.CANCELLED, reminder_sent=True)
        self.client.force_authenticate(user=self.admin)
        self.client.patch(self.detail_url, {'status': 'scheduled'}, format='json')
        mail.outbox.clear()
        self.run_command()
        self.assertEqual(len(mail.outbox), 1)
