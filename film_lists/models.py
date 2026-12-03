from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from films.models import Film


class UserFilmList(models.Model):
    class Status(models.TextChoices):
        WANT_TO_WATCH = 'want_to_watch', 'Want to watch'
        WATCHED = 'watched', 'Watched'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='film_lists',
    )
    film = models.ForeignKey(
        Film,
        on_delete=models.CASCADE,
        related_name='user_lists',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.WANT_TO_WATCH,
    )
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'User film list'
        verbose_name_plural = 'User film lists'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'film'],
                name='unique_user_film',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.film.title}'
