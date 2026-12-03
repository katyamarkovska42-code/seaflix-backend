from rest_framework.routers import SimpleRouter

from suggestions.views import FilmSuggestionViewSet


router = SimpleRouter()
router.register('suggestions', FilmSuggestionViewSet, basename='suggestion')

urlpatterns = router.urls
