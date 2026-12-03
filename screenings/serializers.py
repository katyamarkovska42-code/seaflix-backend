from django.utils import timezone
from rest_framework import serializers

from films.serializers import FilmSerializer
from screenings.exceptions import ConflictError
from screenings.models import Auditorium, Screening


class AuditoriumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Auditorium
        fields = ['id', 'name', 'building', 'capacity', 'is_active']


class ScreeningSerializer(serializers.ModelSerializer):
    film_details = FilmSerializer(source='film', read_only=True)
    auditorium_details = AuditoriumSerializer(source='auditorium', read_only=True)

    class Meta:
        model = Screening
        fields = [
            'id',
            'film',
            'film_details',
            'auditorium',
            'auditorium_details',
            'starts_at',
            'ends_at',
            'description',
            'status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'ends_at', 'created_at', 'updated_at']

    def validate_starts_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError('Screening must start in the future.')
        return value

    def validate(self, attrs):
        screening = Screening(pk=self.instance.pk if self.instance else None)
        if self.instance:
            for field in ['film', 'auditorium', 'starts_at', 'status', 'description']:
                setattr(screening, field, getattr(self.instance, field))
        for field, value in attrs.items():
            setattr(screening, field, value)

        if not screening.auditorium.is_active:
            raise serializers.ValidationError(
                {'auditorium': 'This auditorium is not available.'}
            )

        screening.ends_at = screening.calculate_ends_at()
        if (
            screening.status != Screening.Status.CANCELLED
            and screening.get_overlapping_screenings().exists()
        ):
            raise ConflictError('The auditorium is already booked for this time.')

        return attrs
