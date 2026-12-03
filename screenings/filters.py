import django_filters

from screenings.models import Screening


class ScreeningFilter(django_filters.FilterSet):
    date = django_filters.DateFilter(field_name='starts_at', lookup_expr='date')

    class Meta:
        model = Screening
        fields = ['film', 'auditorium', 'status', 'date']
