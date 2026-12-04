from django.urls import path

from donations.views import (
    DonationListCreateView,
    DonationPaymentView,
    LiqPayCallbackView,
)

urlpatterns = [
    path(
        'donations/',
        DonationListCreateView.as_view(),
        name='donation-list',
    ),
    path(
        'donations/liqpay/callback/',
        LiqPayCallbackView.as_view(),
        name='liqpay-callback',
    ),
    path(
        'donations/<int:pk>/pay/',
        DonationPaymentView.as_view(),
        name='donation-payment',
    ),
]
