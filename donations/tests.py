from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from donations.models import Donation


User = get_user_model()


class DonationAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='donation_user',
            email='donation_user@example.com',
            password='testpassword123',
        )

        self.other_user = User.objects.create_user(
            username='other_user',
            email='other_user@example.com',
            password='testpassword123',
        )

        self.client.force_authenticate(user=self.user)

        self.url = '/api/donations/'

    def test_user_can_create_donation(self):
        response = self.client.post(
            self.url,
            {
                'amount': '150.00',
                'currency': 'UAH',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['amount'], '150.00')
        self.assertEqual(response.data['status'], Donation.Status.PENDING)

        self.assertTrue(
            Donation.objects.filter(user=self.user).exists()
        )

    def test_user_cannot_create_donation_with_negative_amount(self):
        response = self.client.post(
            self.url,
            {
                'amount': '-50.00',
                'currency': 'UAH',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_cannot_set_donation_status(self):
        response = self.client.post(
            self.url,
            {
                'amount': '200.00',
                'currency': 'UAH',
                'status': 'completed',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], Donation.Status.PENDING)

    def test_user_sees_only_own_donations(self):
        Donation.objects.create(
            user=self.user,
            amount=Decimal('100.00'),
            currency='UAH',
        )

        Donation.objects.create(
            user=self.other_user,
            amount=Decimal('250.00'),
            currency='UAH',
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['amount'], '100.00')

    def test_unauthenticated_user_cannot_access_donations(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_cannot_create_donation_with_invalid_currency(self):
        response = self.client.post(
            self.url,
            {
                'amount': '100.00',
                'currency': 'XYZ',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)