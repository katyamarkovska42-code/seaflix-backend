from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from screenings.exceptions import ConflictError
from screenings.models import Registration, Screening


def get_registered_count(screening):
    return screening.registrations.filter(
        status=Registration.Status.REGISTERED,
    ).count()


def is_registration_open(screening):
    return (
        screening.status == Screening.Status.SCHEDULED
        and screening.starts_at > timezone.now()
    )


@transaction.atomic
def register_user(user, screening):
    screening = Screening.objects.select_for_update().get(pk=screening.pk)

    if not is_registration_open(screening):
        raise ValidationError({'screening': 'Registration for this screening is closed.'})

    registration = Registration.objects.filter(user=user, screening=screening).first()
    if registration and registration.status != Registration.Status.CANCELLED:
        raise ConflictError('You are already registered for this screening.')

    if get_registered_count(screening) < screening.auditorium.capacity:
        status = Registration.Status.REGISTERED
        waitlisted_at = None
    else:
        status = Registration.Status.WAITLISTED
        waitlisted_at = timezone.now()

    if registration:
        registration.status = status
        registration.waitlisted_at = waitlisted_at
        registration.save()
    else:
        registration = Registration.objects.create(
            user=user,
            screening=screening,
            status=status,
            waitlisted_at=waitlisted_at,
        )
    return registration


@transaction.atomic
def cancel_registration(user, screening):
    screening = Screening.objects.select_for_update().get(pk=screening.pk)

    registration = (
        Registration.objects
        .filter(user=user, screening=screening)
        .exclude(status=Registration.Status.CANCELLED)
        .first()
    )
    if registration is None:
        raise NotFound('You are not registered for this screening.')

    if screening.starts_at <= timezone.now():
        raise ValidationError(
            {'screening': 'Registration cannot be cancelled after the screening has started.'}
        )

    was_registered = registration.status == Registration.Status.REGISTERED
    registration.status = Registration.Status.CANCELLED
    registration.save()

    promoted = None
    if was_registered and is_registration_open(screening):
        promoted = (
            screening.registrations
            .filter(status=Registration.Status.WAITLISTED)
            .order_by('waitlisted_at', 'id')
            .first()
        )
        if promoted:
            promoted.status = Registration.Status.REGISTERED
            promoted.waitlisted_at = None
            promoted.save()
    return promoted
