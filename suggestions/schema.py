from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

from suggestions.serializers import FilmSuggestionSerializer, SuggestionStatusSerializer

SUGGESTIONS_TAG = 'Suggestions'

suggestion_schema = extend_schema_view(
    list=extend_schema(
        tags=[SUGGESTIONS_TAG],
        summary='List film suggestions',
        parameters=[
            OpenApiParameter(
                'ordering',
                OpenApiTypes.STR,
                enum=['popular'],
                description='popular - sort by number of votes.',
            ),
        ],
    ),
    retrieve=extend_schema(tags=[SUGGESTIONS_TAG], summary='Get a suggestion'),
    create=extend_schema(
        tags=[SUGGESTIONS_TAG],
        summary='Suggest a film',
        description='Returns 400 if the film already has an open suggestion.',
    ),
    destroy=extend_schema(
        tags=[SUGGESTIONS_TAG],
        summary='Delete a suggestion (author or admin)',
    ),
)

add_vote_schema = extend_schema(
    methods=['POST'],
    tags=[SUGGESTIONS_TAG],
    summary='Vote for a suggestion',
    request=None,
    responses={
        201: None,
        400: OpenApiResponse(description='Voting is closed.'),
        409: OpenApiResponse(description='Already voted.'),
    },
)

remove_vote_schema = extend_schema(
    methods=['DELETE'],
    tags=[SUGGESTIONS_TAG],
    summary='Remove your vote',
    request=None,
    responses={204: None, 404: OpenApiResponse(description='No vote to remove.')},
)

change_status_schema = extend_schema(
    tags=[SUGGESTIONS_TAG],
    summary='Change suggestion status (admin)',
    request=SuggestionStatusSerializer,
    responses={200: FilmSuggestionSerializer, 400: OpenApiResponse(description='Invalid status.')},
)
