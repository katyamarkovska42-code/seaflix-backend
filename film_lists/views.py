from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from film_lists.models import UserFilmList
from film_lists.serializers import UserFilmListSerializer


class UserFilmListViewSet(viewsets.ModelViewSet):
    serializer_class = UserFilmListSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return UserFilmList.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
