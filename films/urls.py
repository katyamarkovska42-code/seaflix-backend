from django.urls import path

from films.views import FilmListView, FilmDetailView


urlpatterns = [
    path('', FilmListView.as_view(), name='film-list'),
    path('<int:pk>/', FilmDetailView.as_view(), name='film-detail'),
]
