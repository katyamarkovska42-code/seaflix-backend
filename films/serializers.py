
from rest_framework import serializers

from films.models import Film


class FilmSerializer(serializers.ModelSerializer):
    class Meta:
        model = Film
        fields = [
            'id',
            'title',
            'original_title',
            'release_year',
            'description',
            'duration_minutes',
            'country',
            'poster_url',
        ]
