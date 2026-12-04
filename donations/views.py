from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from donations.liqpay import (
    decode_callback_data,
    generate_payment_data,
    verify_callback_signature,
)
from donations.models import Donation
from donations.schema import (
    donation_list_schema,
    donation_payment_schema,
    liqpay_callback_schema,
)
from donations.serializers import DonationSerializer


@donation_list_schema
class DonationListCreateView(generics.ListCreateAPIView):
    serializer_class = DonationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Donation.objects.none()
        return Donation.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class DonationPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @donation_payment_schema
    def post(self, request, pk):
        try:
            donation = Donation.objects.get(
                pk=pk,
                user=request.user,
            )
        except Donation.DoesNotExist:
            return Response(
                {'error': 'Donation not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        if donation.status != Donation.Status.PENDING:
            return Response(
                {'error': 'Only pending donations can be paid.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment_data = generate_payment_data(donation)
        except ImproperlyConfigured:
            return Response(
                {'error': 'LiqPay is not configured.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(payment_data)


class LiqPayCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @liqpay_callback_schema
    def post(self, request):
        data = request.data.get('data')
        signature = request.data.get('signature')

        if not data or not signature:
            return Response(
                {'error': 'Missing callback data or signature.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not verify_callback_signature(data, signature):
            return Response(
                {'error': 'Invalid LiqPay signature.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment_data = decode_callback_data(data)
        except ValueError:
            return Response(
                {'error': 'Invalid callback data.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(payment_data, dict):
            return Response(
                {'error': 'Invalid payment data format.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if (
            payment_data.get('public_key') != settings.LIQPAY_PUBLIC_KEY
            or payment_data.get('action') != 'paydonate'
            or str(payment_data.get('version')) != '7'
        ):
            return Response(
                {'error': 'Invalid payment parameters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order_id = payment_data.get('order_id')
        prefix = 'seatflix-donation-'

        if not isinstance(order_id, str) or not order_id.startswith(prefix):
            return Response(
                {'error': 'Invalid order ID.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        donation_id = order_id.removeprefix(prefix)

        if not donation_id.isdigit():
            return Response(
                {'error': 'Invalid donation ID.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            amount = Decimal(str(payment_data.get('amount')))

            if not amount.is_finite() or amount <= 0:
                raise InvalidOperation

            with transaction.atomic():
                donation = Donation.objects.select_for_update().get(
                    pk=donation_id
                )

                if (
                    amount != donation.amount
                    or payment_data.get('currency') != donation.currency
                ):
                    return Response(
                        {'error': 'Payment details do not match.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                payment_status = payment_data.get('status')

                if (
                        payment_status == 'success'
                        or (
                        payment_status == 'sandbox'
                        and settings.LIQPAY_SANDBOX
                )
                ):
                    if donation.status == Donation.Status.PENDING:
                        donation.status = Donation.Status.COMPLETED
                        donation.payment_reference = str(
                            payment_data.get('payment_id', '')
                        )
                        donation.save(
                            update_fields=[
                                'status',
                                'payment_reference',
                                'updated_at',
                            ]
                        )

                elif payment_status in ('failure', 'error', 'reversed'):
                    if donation.status == Donation.Status.PENDING:
                        donation.status = Donation.Status.FAILED
                        donation.save(
                            update_fields=['status', 'updated_at']
                        )

        except (
            Donation.DoesNotExist,
            InvalidOperation,
            TypeError,
            ValueError,
        ):
            return Response(
                {'error': 'Donation not found or invalid payment amount.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({'message': 'Callback processed.'})
