from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from suggestions.models import FilmSuggestion, Vote
from suggestions.schema import (
    add_vote_schema,
    change_status_schema,
    remove_vote_schema,
    suggestion_schema,
)
from suggestions.serializers import FilmSuggestionSerializer, SuggestionStatusSerializer
from suggestions.services import add_vote, remove_vote


@suggestion_schema
class FilmSuggestionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = FilmSuggestionSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filterset_fields = ['status', 'film']

    def get_queryset(self):
        queryset = (
            FilmSuggestion.objects
            .select_related('film', 'suggested_by')
            .annotate(votes_count=Count('votes'))
        )
        user = self.request.user
        if user.is_authenticated:
            queryset = queryset.annotate(
                has_voted=Exists(Vote.objects.filter(suggestion=OuterRef('pk'), user=user)),
            )
        ordering = self.request.query_params.get('ordering')
        if ordering == 'popular':
            return queryset.order_by('-votes_count', 'created_at')
        return queryset.order_by('-created_at')

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(suggested_by=self.request.user)
        except IntegrityError:
            raise ValidationError({'film': ['This film has already been suggested.']})

    def destroy(self, request, *args, **kwargs):
        suggestion = self.get_object()
        if not request.user.is_staff and suggestion.suggested_by != request.user:
            return Response(
                {'detail': 'You can delete only your own suggestions.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        suggestion.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @add_vote_schema
    @remove_vote_schema
    @action(
        detail=True,
        methods=['post', 'delete'],
        permission_classes=[IsAuthenticated],
    )
    def vote(self, request, pk=None):
        suggestion = self.get_object()

        if request.method == 'POST':
            add_vote(request.user, suggestion)
            return Response(status=status.HTTP_201_CREATED)

        remove_vote(request.user, suggestion)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @change_status_schema
    @action(
        detail=True,
        methods=['patch'],
        permission_classes=[IsAdminUser],
        url_path='status',
    )
    def change_status(self, request, pk=None):
        suggestion = self.get_object()
        serializer = SuggestionStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        suggestion.status = serializer.validated_data['status']
        try:
            with transaction.atomic():
                suggestion.save()
        except IntegrityError:
            raise ValidationError({'status': ['This film already has an open suggestion.']})
        return Response(self.get_serializer(self.get_queryset().get(pk=suggestion.pk)).data)
