from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from films.models import Film
from screenings.models import Auditorium, Screening


class AuditoriumModelTest(TestCase):
    def test_str_shows_name_and_building(self):
        auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=40,
        )
        self.assertEqual(str(auditorium), '1-225 (Корпус 1)')

    def test_is_active_by_default(self):
        auditorium = Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=40,
        )
        self.assertTrue(auditorium.is_active)

    def test_capacity_must_be_positive(self):
        auditorium = Auditorium(
            name='1-225',
            building='Корпус 1',
            capacity=0,
        )
        with self.assertRaises(ValidationError):
            auditorium.full_clean()

    def test_same_name_in_same_building_is_not_allowed(self):
        Auditorium.objects.create(
            name='1-225',
            building='Корпус 1',
            capacity=40,
        )
        with self.assertRaises(IntegrityError):
            Auditorium.objects.create(
                name='1-225',
                building='Корпус 1',
                capacity=30,
            )

    def test_same_name_in_different_building_is_allowed(self):
        Auditorium.objects.create(
            name='225',
            building='Корпус 1',
            capacity=40,
        )
        other = Auditorium.objects.create(
            name='225',
            building='Корпус 3',
            capacity=30,
        )
        self.assertEqual(other.building, 'Корпус 3')


class ScreeningModelTest(TestCase):
    def setUp(self):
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

    def make_screening(self, starts_at, auditorium=None, status=Screening.Status.SCHEDULED):
        return Screening(
            film=self.film,
            auditorium=auditorium or self.auditorium,
            starts_at=starts_at,
            status=status,
        )

    def create_screening(self, starts_at, **kwargs):
        screening = self.make_screening(starts_at, **kwargs)
        screening.full_clean()
        screening.save()
        return screening

    def test_ends_at_is_calculated_from_film_duration(self):
        screening = self.create_screening(self.start)
        self.assertEqual(screening.ends_at, self.start + timedelta(minutes=120))

    def test_default_status_is_scheduled(self):
        screening = self.create_screening(self.start)
        self.assertEqual(screening.status, Screening.Status.SCHEDULED)

    def test_overlapping_screening_in_same_auditorium_is_not_allowed(self):
        self.create_screening(self.start)
        second = self.make_screening(self.start + timedelta(minutes=60))
        with self.assertRaises(ValidationError):
            second.full_clean()

    def test_screening_right_after_previous_one_is_allowed(self):
        self.create_screening(self.start)
        second = self.make_screening(self.start + timedelta(minutes=120))
        second.full_clean()

    def test_same_time_in_different_auditorium_is_allowed(self):
        self.create_screening(self.start)
        other_auditorium = Auditorium.objects.create(
            name='3-301',
            building='Корпус 3',
            capacity=30,
        )
        second = self.make_screening(self.start, auditorium=other_auditorium)
        second.full_clean()

    def test_cancelled_screening_does_not_block_time(self):
        self.create_screening(self.start, status=Screening.Status.CANCELLED)
        second = self.make_screening(self.start)
        second.full_clean()

    def test_editing_screening_does_not_conflict_with_itself(self):
        screening = self.create_screening(self.start)
        screening.description = 'Обговорення після показу'
        screening.full_clean()

    def test_inactive_auditorium_is_not_allowed(self):
        self.auditorium.is_active = False
        self.auditorium.save()
        screening = self.make_screening(self.start)
        with self.assertRaises(ValidationError):
            screening.full_clean()

    def test_film_with_screenings_cannot_be_deleted(self):
        self.create_screening(self.start)
        with self.assertRaises(ProtectedError):
            self.film.delete()

    def test_create_without_full_clean_still_checks_conflicts(self):
        Screening.objects.create(
            film=self.film,
            auditorium=self.auditorium,
            starts_at=self.start,
        )
        with self.assertRaises(ValidationError):
            Screening.objects.create(
                film=self.film,
                auditorium=self.auditorium,
                starts_at=self.start + timedelta(minutes=30),
            )

    def test_create_without_full_clean_checks_inactive_auditorium(self):
        self.auditorium.is_active = False
        self.auditorium.save()
        with self.assertRaises(ValidationError):
            Screening.objects.create(
                film=self.film,
                auditorium=self.auditorium,
                starts_at=self.start,
            )
