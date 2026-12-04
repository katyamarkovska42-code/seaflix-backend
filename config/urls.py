
from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    path('api/users/', include('users.urls')),
    path('api/', include('film_lists.urls')),
    path('api/films/', include('films.urls')),
    path('api/', include('screenings.urls')),
    path('api/', include('suggestions.urls')),
    path('api/', include('donations.urls')),
    path('api/google-calendar/',include('google_calendar.urls')),
]
