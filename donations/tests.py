from decimal import Decimal

import base64
import json
from unittest.mock import patch

from django.test import override_settings

from donations.liqpay import (
    generate_payment_data,
    generate_signature,
)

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


    def test_user_cannot_create_donation_above_maximum_amount(self):
        response = self.client.post(
            self.url,
            {
                'amount': '100001.00',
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



@override_settings(
    LIQPAY_PUBLIC_KEY='test_public_key',
    LIQPAY_PRIVATE_KEY='test_private_key',
    LIQPAY_SERVER_URL='https://example.com/callback/',
    LIQPAY_SANDBOX=True,
)
class DonationPaymentTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='payment_user',
            email='payment_user@example.com',
            password='testpassword123',
        )

        self.other_user = User.objects.create_user(
            username='other_payment_user',
            email='other_payment_user@example.com',
            password='testpassword123',
        )

        self.client.force_authenticate(user=self.user)

        self.donation = Donation.objects.create(
            user=self.user,
            amount=Decimal('150.00'),
            currency='UAH',
        )

        self.url = f'/api/donations/{self.donation.pk}/pay/'

    def test_user_can_generate_payment_data(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('data', response.data)
        self.assertIn('signature', response.data)
        self.assertIn('checkout_url', response.data)

        decoded = json.loads(
            base64.b64decode(response.data['data']).decode('utf-8')
        )

        self.assertEqual(decoded['amount'], '150.00')
        self.assertEqual(decoded['currency'], 'UAH')
        self.assertEqual(decoded['action'], 'paydonate')
        self.assertEqual(decoded['sandbox'], 1)

    def test_user_cannot_pay_another_users_donation(self):
        other_donation = Donation.objects.create(
            user=self.other_user,
            amount=Decimal('100.00'),
            currency='UAH',
        )

        response = self.client.post(
            f'/api/donations/{other_donation.pk}/pay/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_user_cannot_pay_completed_donation(self):
        self.donation.status = Donation.Status.COMPLETED
        self.donation.save()

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_payment_data_requires_server_url(self):
        with override_settings(LIQPAY_SERVER_URL=''):
            response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    def test_generate_signature_is_deterministic(self):
        first_signature = generate_signature('test_data')
        second_signature = generate_signature('test_data')

        self.assertEqual(first_signature, second_signature)



@override_settings(
    LIQPAY_PUBLIC_KEY='test_public_key',
    LIQPAY_PRIVATE_KEY='test_private_key',
    LIQPAY_SERVER_URL='https://example.com/callback/',
    LIQPAY_SANDBOX=True,
)
class LiqPayCallbackTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='callback_user',
            email='callback_user@example.com',
            password='testpassword123',
        )

        self.donation = Donation.objects.create(
            user=self.user,
            amount=Decimal('150.00'),
            currency='UAH',
        )

        self.url = '/api/donations/liqpay/callback/'

    def create_callback(self, payment_status='success', amount='150.00'):
        payment_data = {
            'public_key': 'test_public_key',
            'action': 'paydonate',
            'version': 7,
            'order_id': f'seatflix-donation-{self.donation.pk}',
            'amount': amount,
            'currency': 'UAH',
            'status': payment_status,
            'payment_id': '123456789',
        }

        encoded_data = base64.b64encode(
            json.dumps(payment_data).encode('utf-8')
        ).decode('utf-8')

        signature = generate_signature(encoded_data)

        return {
            'data': encoded_data,
            'signature': signature,
        }

    def test_successful_callback_completes_donation(self):
        callback = self.create_callback()

        response = self.client.post(
            self.url,
            callback,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.donation.refresh_from_db()

        self.assertEqual(
            self.donation.status,
            Donation.Status.COMPLETED,
        )
        self.assertEqual(
            self.donation.payment_reference,
            '123456789',
        )

    def test_failure_callback_marks_donation_as_failed(self):
        callback = self.create_callback(payment_status='failure')

        response = self.client.post(
            self.url,
            callback,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.donation.refresh_from_db()

        self.assertEqual(
            self.donation.status,
            Donation.Status.FAILED,
        )

    def test_callback_rejects_invalid_signature(self):
        callback = self.create_callback()
        callback['signature'] = 'invalid_signature'

        response = self.client.post(
            self.url,
            callback,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.donation.refresh_from_db()

        self.assertEqual(
            self.donation.status,
            Donation.Status.PENDING,
        )

    def test_callback_rejects_incorrect_amount(self):
        callback = self.create_callback(amount='999.00')

        response = self.client.post(
            self.url,
            callback,
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.donation.refresh_from_db()

        self.assertEqual(
            self.donation.status,
            Donation.Status.PENDING,
        )

    def test_callback_rejects_missing_data(self):
        response = self.client.post(
            self.url,
            {},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_callback_does_not_complete_donation_twice(self):
        self.donation.status = Donation.Status.COMPLETED
        self.donation.payment_reference = 'first_payment'
        self.donation.save()

        callback = self.create_callback()

        response = self.client.post(
            self.url,
            callback,
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.donation.refresh_from_db()

        self.assertEqual(
            self.donation.payment_reference,
            'first_payment',
        )


    def test_user_cannot_create_donation_above_maximum_amount(self):
        response = self.client.post(
            self.url,
            {
                'amount': '100001.00',
                'currency': 'UAH',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
