from rest_framework import serializers

from film_lists.models import UserFilmList


class UserFilmListSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(
        default=serializers.CurrentUserDefault()
    )

    class Meta:
        model = UserFilmList
        fields = [
            'id',
            'user',
            'film',
            'status',
            'rating',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate(self, attrs):
        status = attrs.get(
            'status',
            getattr(
                self.instance,
                'status',
                UserFilmList.Status.WANT_TO_WATCH,
            ),
        )

        rating = attrs.get(
            'rating',
            getattr(self.instance, 'rating', None),
        )

        if status == UserFilmList.Status.WANT_TO_WATCH and rating is not None:
            raise serializers.ValidationError({
                'rating': 'Only watched films can have a rating.'
            })

        return attrs
