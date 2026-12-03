from rest_framework.routers import SimpleRouter

from screenings.views import AuditoriumViewSet, ScreeningViewSet


router = SimpleRouter()
router.register('auditoriums', AuditoriumViewSet, basename='auditorium')
router.register('screenings', ScreeningViewSet, basename='screening')

urlpatterns = router.urls
