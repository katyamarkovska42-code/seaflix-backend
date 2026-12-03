from django.urls import path
from rest_framework.routers import SimpleRouter

from screenings.views import (
    AuditoriumViewSet,
    MyRegistrationListView,
    ScreeningViewSet,
)


router = SimpleRouter()
router.register('auditoriums', AuditoriumViewSet, basename='auditorium')
router.register('screenings', ScreeningViewSet, basename='screening')

urlpatterns = [
    path(
        'my-registrations/',
        MyRegistrationListView.as_view(),
        name='my-registrations',
    ),
] + router.urls
