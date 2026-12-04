from django.db import transaction

from django.db.models import Count, ProtectedError, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.emails import (
    send_registration_cancelled,
    send_registration_confirmed,
    send_screening_cancelled,
    send_screening_changed,
    send_seat_available,
)
from screenings.exceptions import ConflictError
from screenings.filters import ScreeningFilter
from screenings.models import Auditorium, Registration, Screening
from screenings.permissions import IsAdminOrReadOnly
from screenings.schema import (
    attendance_stats_schema,
    auditorium_schema,
    cancel_registration_schema,
    mark_attendance_schema,
    my_registrations_schema,
    participants_schema,
    register_schema,
    screening_attendance_get_schema,
    screening_schema,
)
from screenings.serializers import (
    AdminParticipantSerializer,
    AttendanceSerializer,
    AuditoriumSerializer,
    ParticipantSerializer,
    RegistrationSerializer,
    ScreeningSerializer,
)
from screenings.services import (
    cancel_registration,
    get_overall_stats,
    get_screening_stats,
    mark_attendance,
    register_user,
)

from google_calendar.services import (
    safe_create_calendar_event,
    safe_delete_calendar_event,
    safe_update_calendar_event,
)

@auditorium_schema
class AuditoriumViewSet(viewsets.ModelViewSet):
    queryset = Auditorium.objects.all()
    serializer_class = AuditoriumSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ['building', 'is_active']

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ConflictError('Auditorium has screenings and cannot be deleted.')


@screening_schema
class ScreeningViewSet(viewsets.ModelViewSet):
    queryset = Screening.objects.select_related('film', 'auditorium').annotate(
        registered_count=Count(
            'registrations',
            filter=Q(registrations__status=Registration.Status.REGISTERED),
        ),
    ).order_by('starts_at')
    serializer_class = ScreeningSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_class = ScreeningFilter

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


    def perform_update(self, serializer):
        old = self.get_object()
        old_starts_at = old.starts_at
        old_auditorium_id = old.auditorium_id
        old_status = old.status

        screening = serializer.save()

        time_or_place_changed = (
            screening.starts_at != old_starts_at
            or screening.auditorium_id != old_auditorium_id
        )

        reopened = (
            old_status == Screening.Status.CANCELLED
            and screening.status == Screening.Status.SCHEDULED
        )

        if (
            screening.status != old_status
            or time_or_place_changed
        ):
            registrations = screening.registrations.filter(
                status=Registration.Status.REGISTERED,
            )

            for registration in registrations:
                transaction.on_commit(
                    lambda registration=registration: safe_update_calendar_event(
                        registration
                    )
                )

        users = [
            registration.user
            for registration in screening.registrations
            .exclude(status=Registration.Status.CANCELLED)
            .select_related('user')
        ]

        if (
            screening.status == Screening.Status.CANCELLED
            and old_status != Screening.Status.CANCELLED
        ):
            send_screening_cancelled(screening, users)

        elif screening.status != Screening.Status.CANCELLED and (
            time_or_place_changed or reopened
        ):
            screening.reminder_sent = False
            screening.save(update_fields=['reminder_sent'])

            if time_or_place_changed:
                send_screening_changed(screening, users)

    @register_schema
    @cancel_registration_schema
    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[IsAuthenticated],
    )
    def registration(self, request, pk=None):
        screening = self.get_object()

        if request.method == 'POST':
            registration = register_user(request.user, screening)

            transaction.on_commit(
                lambda: safe_create_calendar_event(registration)
            )

            send_registration_confirmed(registration)
            serializer = RegistrationSerializer(registration)

            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED,
            )

        cancelled_registration = Registration.objects.filter(
            user=request.user,
            screening=screening,
        ).first()

        promoted = cancel_registration(request.user, screening)

        if cancelled_registration:
            transaction.on_commit(
                lambda: safe_delete_calendar_event(cancelled_registration)
            )

        if promoted:
            transaction.on_commit(
                lambda: safe_create_calendar_event(promoted)
            )

        send_registration_cancelled(request.user, screening)

        if promoted:
            send_seat_available(promoted)

        return Response(status=status.HTTP_204_NO_CONTENT)

    @participants_schema
    @action(
        detail=True,
        methods=['get'],
        permission_classes=[IsAuthenticated],
    )
    def participants(self, request, pk=None):
        screening = self.get_object()
        registrations = (
            screening.registrations
            .filter(status=Registration.Status.REGISTERED)
            .select_related('user')
            .order_by('created_at')
        )

        if request.user.is_staff:
            serializer = AdminParticipantSerializer(registrations, many=True)
        else:
            registrations = registrations.filter(user__show_participation=True)
            serializer = ParticipantSerializer(registrations, many=True)
        return Response(serializer.data)

    @screening_attendance_get_schema
    @mark_attendance_schema
    @action(
        detail=True,
        methods=['get', 'post'],
        permission_classes=[IsAdminUser],
    )
    def attendance(self, request, pk=None):
        screening = self.get_object()

        if request.method == 'POST':
            serializer = AttendanceSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            registration = mark_attendance(
                screening,
                serializer.validated_data['user'],
                serializer.validated_data['attended'],
            )
            return Response(AdminParticipantSerializer(registration).data)

        return Response(get_screening_stats(screening))


@my_registrations_schema
class MyRegistrationListView(generics.ListAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Registration.objects.none()
        return (
            Registration.objects
            .filter(user=self.request.user)
            .exclude(status=Registration.Status.CANCELLED)
            .select_related('screening__film', 'screening__auditorium')
        )


@attendance_stats_schema
class AttendanceStatsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(get_overall_stats())
