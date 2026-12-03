from django.urls import path

from donations.views import DonationListCreateView


urlpatterns = [
    path(
        'donations/',
        DonationListCreateView.as_view(),
        name='donation-list',
    ),
]
