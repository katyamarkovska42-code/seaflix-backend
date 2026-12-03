from unittest.mock import patch

from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from films.models import Film
from suggestions.models import FilmSuggestion, Vote
from users.models import User


class SuggestionApiTestCase(APITestCase):
    def setUp(self):
        self.admin = self.create_user('admin', is_staff=True)
        self.author = self.create_user('author')
        self.voter = self.create_user('voter')
        self.film = Film.objects.create(
            title='Інтерстеллар',
            release_year=2014,
            duration_minutes=169,
        )
        self.other_film = Film.objects.create(
            title='Початок',
            release_year=2010,
            duration_minutes=148,
        )
        self.list_url = reverse('suggestion-list')

    def create_user(self, username, is_staff=False):
        return User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            password='StrongPass!9274',
            is_staff=is_staff,
        )

    def create_suggestion(self, film=None, status_value=FilmSuggestion.Status.OPEN):
        return FilmSuggestion.objects.create(
            film=film or self.film,
            suggested_by=self.author,
            status=status_value,
        )

    def vote_url(self, suggestion):
        return reverse('suggestion-vote', args=[suggestion.id])


class CreateSuggestionTests(SuggestionApiTestCase):
    def test_user_can_suggest_film(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.post(
            self.list_url,
            {'film': self.film.id, 'comment': 'Класика'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        suggestion = FilmSuggestion.objects.get(id=response.data['id'])
        self.assertEqual(suggestion.suggested_by, self.author)
        self.assertEqual(suggestion.status, FilmSuggestion.Status.OPEN)

    def test_anonymous_cannot_suggest(self):
        response = self.client.post(self.list_url, {'film': self.film.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cannot_suggest_film_that_is_already_open(self):
        self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        response = self.client.post(self.list_url, {'film': self.film.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_can_suggest_again_after_rejection(self):
        self.create_suggestion(status_value=FilmSuggestion.Status.REJECTED)
        self.client.force_authenticate(user=self.voter)
        response = self.client.post(self.list_url, {'film': self.film.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_database_forbids_two_open_suggestions_for_same_film(self):
        self.create_suggestion()
        with self.assertRaises(IntegrityError):
            self.create_suggestion()

    def test_database_allows_closed_duplicates(self):
        self.create_suggestion(status_value=FilmSuggestion.Status.REJECTED)
        self.create_suggestion(status_value=FilmSuggestion.Status.REJECTED)
        self.create_suggestion()
        self.assertEqual(FilmSuggestion.objects.count(), 3)

    def test_parallel_duplicate_returns_400(self):
        self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        with patch(
            'suggestions.serializers.FilmSuggestionSerializer.validate_film',
            side_effect=lambda film: film,
        ):
            response = self.client.post(self.list_url, {'film': self.film.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(FilmSuggestion.objects.filter(film=self.film).count(), 1)

    def test_user_cannot_set_status_on_create(self):
        self.client.force_authenticate(user=self.author)
        response = self.client.post(
            self.list_url,
            {'film': self.film.id, 'status': 'accepted'},
            format='json',
        )
        self.assertEqual(response.data['status'], 'open')


class VoteTests(SuggestionApiTestCase):
    def test_user_can_vote(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        response = self.client.post(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Vote.objects.count(), 1)

    def test_repeat_vote_returns_409(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        self.client.post(self.vote_url(suggestion))
        response = self.client.post(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Vote.objects.count(), 1)

    def test_user_can_remove_vote(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        self.client.post(self.vote_url(suggestion))
        response = self.client.delete(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Vote.objects.count(), 0)

    def test_remove_missing_vote_returns_404(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        response = self.client.delete(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_vote_for_closed_suggestion(self):
        suggestion = self.create_suggestion(status_value=FilmSuggestion.Status.ACCEPTED)
        self.client.force_authenticate(user=self.voter)
        response = self.client.post(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anonymous_cannot_vote(self):
        suggestion = self.create_suggestion()
        response = self.client.post(self.vote_url(suggestion))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ListSuggestionTests(SuggestionApiTestCase):
    def test_anyone_can_see_suggestions_with_votes_count(self):
        suggestion = self.create_suggestion()
        Vote.objects.create(user=self.voter, suggestion=suggestion)
        Vote.objects.create(user=self.author, suggestion=suggestion)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['results'][0]['votes_count'], 2)
        self.assertFalse(response.data['results'][0]['has_voted'])

    def test_has_voted_is_true_for_voter(self):
        suggestion = self.create_suggestion()
        Vote.objects.create(user=self.voter, suggestion=suggestion)
        self.client.force_authenticate(user=self.voter)
        response = self.client.get(self.list_url)
        self.assertTrue(response.data['results'][0]['has_voted'])

    def test_popular_ordering(self):
        less_popular = self.create_suggestion()
        more_popular = self.create_suggestion(film=self.other_film)
        Vote.objects.create(user=self.voter, suggestion=more_popular)
        Vote.objects.create(user=self.author, suggestion=more_popular)
        Vote.objects.create(user=self.voter, suggestion=less_popular)
        response = self.client.get(self.list_url, {'ordering': 'popular'})
        ids = [item['id'] for item in response.data['results']]
        self.assertEqual(ids, [more_popular.id, less_popular.id])

    def test_filter_by_status(self):
        self.create_suggestion()
        self.create_suggestion(film=self.other_film, status_value=FilmSuggestion.Status.ACCEPTED)
        response = self.client.get(self.list_url, {'status': 'open'})
        self.assertEqual(response.data['count'], 1)


class ManageSuggestionTests(SuggestionApiTestCase):
    def test_admin_can_accept_suggestion(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            reverse('suggestion-change-status', args=[suggestion.id]),
            {'status': 'accepted'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        suggestion.refresh_from_db()
        self.assertEqual(suggestion.status, FilmSuggestion.Status.ACCEPTED)

    def test_user_cannot_change_status(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.author)
        response = self.client.patch(
            reverse('suggestion-change-status', args=[suggestion.id]),
            {'status': 'accepted'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_status_returns_400(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            reverse('suggestion-change-status', args=[suggestion.id]),
            {'status': 'unknown'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_author_can_delete_own_suggestion(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.author)
        response = self.client.delete(reverse('suggestion-detail', args=[suggestion.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_user_cannot_delete_others_suggestion(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.voter)
        response = self.client.delete(reverse('suggestion-detail', args=[suggestion.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(FilmSuggestion.objects.filter(id=suggestion.id).exists())

    def test_suggestion_cannot_be_edited_directly(self):
        suggestion = self.create_suggestion()
        self.client.force_authenticate(user=self.author)
        response = self.client.patch(
            reverse('suggestion-detail', args=[suggestion.id]),
            {'status': 'accepted'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_cannot_reopen_when_film_has_open_suggestion(self):
        rejected = self.create_suggestion(status_value=FilmSuggestion.Status.REJECTED)
        self.create_suggestion()
        self.client.force_authenticate(user=self.admin)
        response = self.client.patch(
            reverse('suggestion-change-status', args=[rejected.id]),
            {'status': 'open'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        rejected.refresh_from_db()
        self.assertEqual(rejected.status, FilmSuggestion.Status.REJECTED)
