from django.conf import settings
from django.db import models

from films.models import Film


class FilmSuggestion(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        ACCEPTED = 'accepted', 'Accepted'
        REJECTED = 'rejected', 'Rejected'

    film = models.ForeignKey(
        Film,
        on_delete=models.PROTECT,
        related_name='suggestions',
    )
    suggested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='film_suggestions',
    )
    comment = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Film suggestion'
        verbose_name_plural = 'Film suggestions'
        constraints = [
            models.UniqueConstraint(
                fields=['film'],
                condition=models.Q(status='open'),
                name='unique_open_suggestion_per_film',
            ),
        ]

    def __str__(self):
        return f'{self.film.title} ({self.status})'


class Vote(models.Model):
    suggestion = models.ForeignKey(
        FilmSuggestion,
        on_delete=models.CASCADE,
        related_name='votes',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='votes',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Vote'
        verbose_name_plural = 'Votes'
        constraints = [
            models.UniqueConstraint(
                fields=['suggestion', 'user'],
                name='unique_vote_per_user',
            ),
        ]

    def __str__(self):
        return f'{self.user} -> {self.suggestion}'
