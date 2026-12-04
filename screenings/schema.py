from drf_spectacular.utils import (
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers

from screenings.serializers import (
    AdminParticipantSerializer,
    AttendanceSerializer,
    ParticipantSerializer,
    RegistrationSerializer,
)

AUDITORIUMS_TAG = 'Auditoriums'
SCREENINGS_TAG = 'Screenings'
REGISTRATIONS_TAG = 'Registrations'
ATTENDANCE_TAG = 'Attendance'

ERROR_RESPONSE = OpenApiResponse(description='Validation error or the action is not allowed.')
NOT_FOUND_RESPONSE = OpenApiResponse(description='Not found.')
CONFLICT_RESPONSE = OpenApiResponse(description='Conflict.')

SCREENING_STATS = inline_serializer(
    name='ScreeningStats',
    fields={
        'capacity': serializers.IntegerField(),
        'registered_count': serializers.IntegerField(),
        'waitlisted_count': serializers.IntegerField(),
        'attended_count': serializers.IntegerField(),
        'attendance_rate': serializers.FloatField(),
    },
)

OVERALL_STATS = inline_serializer(
    name='OverallAttendanceStats',
    fields={
        'screenings_count': serializers.IntegerField(),
        'registered_count': serializers.IntegerField(),
        'attended_count': serializers.IntegerField(),
        'attendance_rate': serializers.FloatField(),
    },
)

auditorium_schema = extend_schema_view(
    list=extend_schema(tags=[AUDITORIUMS_TAG], summary='List auditoriums'),
    retrieve=extend_schema(tags=[AUDITORIUMS_TAG], summary='Get an auditorium'),
    create=extend_schema(tags=[AUDITORIUMS_TAG], summary='Create an auditorium (admin)'),
    update=extend_schema(tags=[AUDITORIUMS_TAG], summary='Update an auditorium (admin)'),
    partial_update=extend_schema(tags=[AUDITORIUMS_TAG], summary='Partially update an auditorium (admin)'),
    destroy=extend_schema(
        tags=[AUDITORIUMS_TAG],
        summary='Delete an auditorium (admin)',
        responses={204: None, 409: CONFLICT_RESPONSE},
        description='Returns 409 if the auditorium has screenings.',
    ),
)

screening_schema = extend_schema_view(
    list=extend_schema(
        tags=[SCREENINGS_TAG],
        summary='List screenings',
        description='Filters: date (YYYY-MM-DD), film, auditorium, status.',
    ),
    retrieve=extend_schema(tags=[SCREENINGS_TAG], summary='Get a screening'),
    create=extend_schema(
        tags=[SCREENINGS_TAG],
        summary='Create a screening (admin)',
        description='Returns 409 if the auditorium is already booked for this time.',
    ),
    update=extend_schema(tags=[SCREENINGS_TAG], summary='Update a screening (admin)'),
    partial_update=extend_schema(
        tags=[SCREENINGS_TAG],
        summary='Partially update a screening (admin)',
        description=(
            'Changing the time or auditorium notifies participants by email. '
            'Set status to cancelled to cancel the screening.'
        ),
    ),
    destroy=extend_schema(tags=[SCREENINGS_TAG], summary='Delete a screening (admin)'),
)

register_schema = extend_schema(
    methods=['POST'],
    tags=[REGISTRATIONS_TAG],
    summary='Register for a screening',
    description='Status registered, or waitlisted if there are no free seats.',
    request=None,
    responses={
        201: RegistrationSerializer,
        400: ERROR_RESPONSE,
        404: NOT_FOUND_RESPONSE,
        409: CONFLICT_RESPONSE,
    },
)

cancel_registration_schema = extend_schema(
    methods=['DELETE'],
    tags=[REGISTRATIONS_TAG],
    summary='Cancel registration',
    description='The first user from the waitlist is moved to the participants.',
    request=None,
    responses={204: None, 400: ERROR_RESPONSE, 404: NOT_FOUND_RESPONSE},
)

participants_schema = extend_schema(
    tags=[REGISTRATIONS_TAG],
    summary='List screening participants',
    description=(
        'Users see only participants with show_participation enabled. '
        'Admins see all registered participants with email and attendance.'
    ),
    responses={200: ParticipantSerializer(many=True)},
)

mark_attendance_schema = extend_schema(
    methods=['POST'],
    tags=[ATTENDANCE_TAG],
    summary='Mark attendance (admin)',
    description='Allowed only after the screening has started and not for cancelled screenings.',
    request=AttendanceSerializer,
    responses={
        200: AdminParticipantSerializer,
        400: ERROR_RESPONSE,
        404: NOT_FOUND_RESPONSE,
    },
)

screening_attendance_get_schema = extend_schema(
    methods=['GET'],
    tags=[ATTENDANCE_TAG],
    summary='Screening attendance stats (admin)',
    request=None,
    responses={200: SCREENING_STATS},
)

my_registrations_schema = extend_schema(
    tags=[REGISTRATIONS_TAG],
    summary='My active registrations',
)

attendance_stats_schema = extend_schema(
    tags=[ATTENDANCE_TAG],
    summary='Overall attendance stats (admin)',
    description='Counts only past screenings that were not cancelled.',
    responses={200: OVERALL_STATS},
)
