from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from donations.models import Donation
from donations.serializers import DonationSerializer


class DonationListCreateView(generics.ListCreateAPIView):
    serializer_class = DonationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Donation.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
