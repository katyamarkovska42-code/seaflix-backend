from rest_framework.routers import DefaultRouter

from film_lists.views import UserFilmListViewSet


router = DefaultRouter()
router.register('my-films', UserFilmListViewSet, basename='my-films')

urlpatterns = router.urls
