from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from films.models import Film


class Auditorium(models.Model):
    name = models.CharField(max_length=100)
    building = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['building', 'name']
        verbose_name = 'Auditorium'
        verbose_name_plural = 'Auditoriums'
        constraints = [
            models.UniqueConstraint(
                fields=['building', 'name'],
                name='unique_auditorium_in_building',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.building})'


class Screening(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'Scheduled'
        CANCELLED = 'cancelled', 'Cancelled'
        COMPLETED = 'completed', 'Completed'

    film = models.ForeignKey(
        Film,
        on_delete=models.PROTECT,
        related_name='screenings',
    )
    auditorium = models.ForeignKey(
        Auditorium,
        on_delete=models.PROTECT,
        related_name='screenings',
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(editable=False)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_screenings',
    )
    reminder_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['starts_at']
        verbose_name = 'Screening'
        verbose_name_plural = 'Screenings'
        indexes = [
            models.Index(fields=['auditorium', 'starts_at']),
        ]

    def __str__(self):
        return f'{self.film.title} | {self.auditorium} | {self.starts_at:%d.%m.%Y %H:%M}'

    def calculate_ends_at(self):
        return self.starts_at + timedelta(minutes=self.film.duration_minutes)

    def get_overlapping_screenings(self):
        return (
            Screening.objects
            .filter(
                auditorium=self.auditorium,
                starts_at__lt=self.ends_at,
                ends_at__gt=self.starts_at,
            )
            .exclude(status=self.Status.CANCELLED)
            .exclude(pk=self.pk)
        )

    def clean(self):
        if not self.starts_at or not self.film_id or not self.auditorium_id:
            return

        self.ends_at = self.calculate_ends_at()

        if not self.auditorium.is_active:
            raise ValidationError(
                {'auditorium': 'This auditorium is not available.'}
            )

        if self.status == self.Status.CANCELLED:
            return

        if self.get_overlapping_screenings().exists():
            raise ValidationError(
                {'starts_at': 'The auditorium is already booked for this time.'}
            )

    def save(self, *args, **kwargs):
        self.ends_at = self.calculate_ends_at()
        self.full_clean()
        super().save(*args, **kwargs)


class Registration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = 'registered', 'Registered'
        WAITLISTED = 'waitlisted', 'Waitlisted'
        CANCELLED = 'cancelled', 'Cancelled'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='registrations',
    )
    screening = models.ForeignKey(
        Screening,
        on_delete=models.CASCADE,
        related_name='registrations',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REGISTERED,
    )
    attended = models.BooleanField(default=False)
    waitlisted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Registration'
        verbose_name_plural = 'Registrations'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'screening'],
                name='unique_user_screening_registration',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.screening} ({self.status})'
