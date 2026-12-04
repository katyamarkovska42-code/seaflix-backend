from rest_framework import serializers

from films.serializers import FilmSerializer
from suggestions.models import FilmSuggestion


class FilmSuggestionSerializer(serializers.ModelSerializer):
    film_details = FilmSerializer(source='film', read_only=True)
    suggested_by = serializers.CharField(source='suggested_by.username', read_only=True)
    votes_count = serializers.IntegerField(read_only=True)
    has_voted = serializers.SerializerMethodField()

    class Meta:
        model = FilmSuggestion
        fields = [
            'id',
            'film',
            'film_details',
            'suggested_by',
            'comment',
            'status',
            'votes_count',
            'has_voted',
            'created_at',
        ]
        read_only_fields = ['id', 'status', 'created_at']

    def get_has_voted(self, obj) -> bool:
        return bool(getattr(obj, 'has_voted', False))

    def validate_film(self, film):
        already_open = FilmSuggestion.objects.filter(
            film=film,
            status=FilmSuggestion.Status.OPEN,
        )
        if self.instance:
            already_open = already_open.exclude(pk=self.instance.pk)
        if already_open.exists():
            raise serializers.ValidationError('This film has already been suggested.')
        return film


class SuggestionStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=FilmSuggestion.Status.choices)
