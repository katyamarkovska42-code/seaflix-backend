from django.db.models import Count, ProtectedError, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from screenings.exceptions import ConflictError
from screenings.filters import ScreeningFilter
from screenings.models import Auditorium, Registration, Screening
from screenings.permissions import IsAdminOrReadOnly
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

    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[IsAuthenticated],
    )
    def registration(self, request, pk=None):
        screening = self.get_object()

        if request.method == 'POST':
            registration = register_user(request.user, screening)
            serializer = RegistrationSerializer(registration)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        cancel_registration(request.user, screening)
        return Response(status=status.HTTP_204_NO_CONTENT)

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


class MyRegistrationListView(generics.ListAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Registration.objects
            .filter(user=self.request.user)
            .exclude(status=Registration.Status.CANCELLED)
            .select_related('screening__film', 'screening__auditorium')
        )


class AttendanceStatsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(get_overall_stats())
