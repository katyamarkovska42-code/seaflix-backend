from django.conf import settings
from django.db import models


class Donation(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Очікує оплати'
        COMPLETED = 'completed', 'Успішна'
        FAILED = 'failed', 'Неуспішна'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='donations',
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )
    currency = models.CharField(
        max_length=3,
        choices=[
            ('UAH', 'Українська гривня'),
            ('USD', 'Долар США'),
            ('EUR', 'Євро'),
        ],
        default='UAH',
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    payment_reference = models.CharField(
        max_length=255,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username}: {self.amount} {self.currency}'
