from django.db import IntegrityError, transaction
from rest_framework.exceptions import NotFound, ValidationError

from screenings.exceptions import ConflictError
from suggestions.models import FilmSuggestion, Vote


def check_voting_open(suggestion):
    if suggestion.status != FilmSuggestion.Status.OPEN:
        raise ValidationError({'suggestion': 'Voting for this suggestion is closed.'})


def add_vote(user, suggestion):
    check_voting_open(suggestion)
    try:
        with transaction.atomic():
            return Vote.objects.create(user=user, suggestion=suggestion)
    except IntegrityError:
        raise ConflictError('You have already voted for this suggestion.')


def remove_vote(user, suggestion):
    check_voting_open(suggestion)
    deleted, _ = Vote.objects.filter(user=user, suggestion=suggestion).delete()
    if not deleted:
        raise NotFound('You have not voted for this suggestion.')
