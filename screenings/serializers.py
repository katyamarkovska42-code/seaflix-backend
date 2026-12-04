from django.utils import timezone
from rest_framework import serializers

from films.serializers import FilmSerializer
from screenings.exceptions import ConflictError
from screenings.models import Auditorium, Registration, Screening
from screenings.services import get_registered_count


class AuditoriumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Auditorium
        fields = ['id', 'name', 'building', 'capacity', 'is_active']


class ScreeningSerializer(serializers.ModelSerializer):
    film_details = FilmSerializer(source='film', read_only=True)
    auditorium_details = AuditoriumSerializer(source='auditorium', read_only=True)
    available_seats = serializers.SerializerMethodField()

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
            'available_seats',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'ends_at', 'created_at', 'updated_at']

    def get_available_seats(self, obj) -> int:
        registered_count = getattr(obj, 'registered_count', None)
        if registered_count is None:
            registered_count = get_registered_count(obj)
        return max(obj.auditorium.capacity - registered_count, 0)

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


class RegistrationSerializer(serializers.ModelSerializer):
    screening_details = ScreeningSerializer(source='screening', read_only=True)

    class Meta:
        model = Registration
        fields = [
            'id',
            'screening',
            'screening_details',
            'status',
            'attended',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


class ParticipantSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Registration
        fields = ['user_id', 'username']


class AdminParticipantSerializer(ParticipantSerializer):
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta(ParticipantSerializer.Meta):
        fields = ['user_id', 'username', 'email', 'status', 'attended']


class AttendanceSerializer(serializers.Serializer):
    user = serializers.IntegerField()
    attended = serializers.BooleanField()
