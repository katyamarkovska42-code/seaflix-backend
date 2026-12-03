from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.emails import send_screening_reminder
from screenings.models import Registration, Screening


class Command(BaseCommand):
    help = 'Send email reminders for screenings that start within the next hours.'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=24)

    def handle(self, *args, **options):
        now = timezone.now()
        screenings = Screening.objects.filter(
            status=Screening.Status.SCHEDULED,
            reminder_sent=False,
            starts_at__gt=now,
            starts_at__lte=now + timedelta(hours=options['hours']),
        ).select_related('film', 'auditorium')

        sent_count = 0
        for screening in screenings:
            registrations = screening.registrations.filter(
                status=Registration.Status.REGISTERED,
            ).select_related('user')
            for registration in registrations:
                send_screening_reminder(registration)
                sent_count += 1
            screening.reminder_sent = True
            screening.save(update_fields=['reminder_sent'])

        self.stdout.write(self.style.SUCCESS(f'Sent {sent_count} reminder(s).'))
