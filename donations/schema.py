from drf_spectacular.utils import (
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers


DONATIONS_TAG = 'Donations'

ERROR_RESPONSE = inline_serializer(
    name='DonationError',
    fields={'error': serializers.CharField()},
)


donation_list_schema = extend_schema_view(
    get=extend_schema(
        tags=[DONATIONS_TAG],
        summary='List my donations',
    ),
    post=extend_schema(
        tags=[DONATIONS_TAG],
        summary='Create a donation',
    ),
)

donation_payment_schema = extend_schema(
    tags=[DONATIONS_TAG],
    summary='Get LiqPay payment data',
    description=(
        'Returns data and signature for the LiqPay checkout form. '
        'Only pending donations of the current user can be paid.'
    ),
    request=None,
    responses={
        200: inline_serializer(
            name='LiqPayPaymentData',
            fields={
                'data': serializers.CharField(),
                'signature': serializers.CharField(),
                'checkout_url': serializers.URLField(),
            },
        ),
        400: ERROR_RESPONSE,
        404: ERROR_RESPONSE,
        503: OpenApiResponse(
            response=ERROR_RESPONSE,
            description='LiqPay is not configured.',
        ),
    },
)

liqpay_callback_schema = extend_schema(
    tags=[DONATIONS_TAG],
    summary='LiqPay callback',
    description='Called by LiqPay after payment. Updates the donation status.',
    request=inline_serializer(
        name='LiqPayCallback',
        fields={
            'data': serializers.CharField(),
            'signature': serializers.CharField(),
        },
    ),
    responses={
        200: inline_serializer(
            name='LiqPayCallbackResult',
            fields={'message': serializers.CharField()},
        ),
        400: ERROR_RESPONSE,
    },
)
