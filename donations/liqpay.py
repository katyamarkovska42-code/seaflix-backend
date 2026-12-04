import base64
import hashlib
import json
import hmac

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


LIQPAY_CHECKOUT_URL = 'https://www.liqpay.ua/api/3/checkout'


def generate_signature(data):
    """
    Generates a LiqPay signature for encoded data.
    """
    if not settings.LIQPAY_PRIVATE_KEY:
        raise ImproperlyConfigured(
            'LIQPAY_PRIVATE_KEY is not configured.'
        )

    sign_string = (
        settings.LIQPAY_PRIVATE_KEY + data
        + settings.LIQPAY_PRIVATE_KEY
    )

    signature = hashlib.sha3_256(
        sign_string.encode('utf-8')
    ).digest()

    return base64.b64encode(signature).decode('utf-8')



def verify_callback_signature(data, received_signature):
    """
    Verifies the signature received from LiqPay.
    """
    if not settings.LIQPAY_PRIVATE_KEY:
        raise ImproperlyConfigured(
            'LIQPAY_PRIVATE_KEY is not configured.'
        )

    expected_signature = generate_signature(data)

    return hmac.compare_digest(
        expected_signature,
        received_signature,
    )


def decode_callback_data(data):
    """
    Decodes callback data after its signature has been verified.
    """
    try:
        decoded_data = base64.b64decode(
            data,
            validate=True,
        ).decode('utf-8')

        return json.loads(decoded_data)

    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError('Invalid LiqPay callback data.')



def generate_payment_data(donation):
    """
    Generates data and signature for a donation payment.
    """
    if not settings.LIQPAY_PUBLIC_KEY:
        raise ImproperlyConfigured(
            'LIQPAY_PUBLIC_KEY is not configured.'
        )

    if not settings.LIQPAY_PRIVATE_KEY:
        raise ImproperlyConfigured(
            'LIQPAY_PRIVATE_KEY is not configured.'
        )

    if not settings.LIQPAY_SERVER_URL:
        raise ImproperlyConfigured(
            'LIQPAY_SERVER_URL is not configured.'
        )

    payment_params = {
        'version': 7,
        'public_key': settings.LIQPAY_PUBLIC_KEY,
        'action': 'paydonate',
        'amount': str(donation.amount),
        'currency': donation.currency,
        'description': 'Seatflix donation',
        'order_id': f'seatflix-donation-{donation.pk}',
        'server_url': settings.LIQPAY_SERVER_URL,
        'sandbox': 1,
    }

    json_data = json.dumps(
        payment_params,
        ensure_ascii=False,
        separators=(',', ':'),
    )

    data = base64.b64encode(
        json_data.encode('utf-8')
    ).decode('utf-8')

    signature = generate_signature(data)

    return {
        'data': data,
        'signature': signature,
        'checkout_url': LIQPAY_CHECKOUT_URL,
    }
