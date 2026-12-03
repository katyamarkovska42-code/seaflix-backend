from django.db.models import Count, ProtectedError, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from screenings.exceptions import ConflictError
from screenings.filters import ScreeningFilter
from screenings.models import Auditorium, Registration, Screening
from screenings.permissions import IsAdminOrReadOnly
from screenings.serializers import (
    AuditoriumSerializer,
    RegistrationSerializer,
    ScreeningSerializer,
)
from screenings.services import cancel_registration, register_user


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
