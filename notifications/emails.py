import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


def format_screening(screening):
    starts_at = timezone.localtime(screening.starts_at)
    return (
        f'{screening.film.title}\n'
        f'{starts_at:%d.%m.%Y %H:%M}\n'
        f'{screening.auditorium.name}, {screening.auditorium.building}'
    )


def send_email(user, subject, message):
    if not user.email:
        return False
    try:
        send_mail(
            subject=f'Seatflix: {subject}',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )
    except Exception:
        logger.exception('Failed to send email to user_id=%s', user.id)
        return False
    return True


def send_registration_confirmed(registration):
    screening = registration.screening
    if registration.status == registration.Status.WAITLISTED:
        subject = 'You are on the waitlist'
        text = 'No seats are left, so you have been added to the waitlist. We will email you if a seat becomes available.'
    else:
        subject = 'Registration confirmed'
        text = 'You are registered for the screening.'
    send_email(registration.user, subject, f'{text}\n\n{format_screening(screening)}')


def send_registration_cancelled(user, screening):
    send_email(
        user,
        'Registration cancelled',
        f'Your registration has been cancelled.\n\n{format_screening(screening)}',
    )


def send_seat_available(registration):
    send_email(
        registration.user,
        'A seat is available for you',
        'A seat became available and you have been moved from the waitlist to the participants.'
        f'\n\n{format_screening(registration.screening)}',
    )


def send_screening_changed(screening, users):
    for user in users:
        send_email(
            user,
            'Screening details changed',
            f'The time or auditorium of the screening has changed. New details:\n\n{format_screening(screening)}',
        )


def send_screening_cancelled(screening, users):
    for user in users:
        send_email(
            user,
            'Screening cancelled',
            f'Unfortunately, the screening has been cancelled.\n\n{format_screening(screening)}',
        )


def send_screening_reminder(registration):
    return send_email(
        registration.user,
        'Screening reminder',
        f'Reminder: the screening starts soon.\n\n{format_screening(registration.screening)}',
    )
