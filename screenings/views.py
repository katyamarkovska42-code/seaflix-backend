from django.db.models import ProtectedError
from rest_framework import viewsets

from screenings.exceptions import ConflictError
from screenings.filters import ScreeningFilter
from screenings.models import Auditorium, Screening
from screenings.permissions import IsAdminOrReadOnly
from screenings.serializers import AuditoriumSerializer, ScreeningSerializer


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
    queryset = Screening.objects.select_related('film', 'auditorium')
    serializer_class = ScreeningSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_class = ScreeningFilter

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
