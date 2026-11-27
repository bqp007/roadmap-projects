import logging
from datetime import UTC, datetime, timedelta

import stripe

from app.core.config import settings
from app.core.errors import InvalidWebhookError, PaymentProviderError
from app.models.order import Order

logger = logging.getLogger(__name__)

# Stripe accepts 30 minutes to 24 hours. Stripe counts from when the request arrives,
# so exactly 30 minutes by our clock can land a moment short: we will add one minute.
CHECKOUT_SESSION_LIFETIME = timedelta(minutes=31)

stripe_client = stripe.StripeClient(settings.stripe_secret_key.get_secret_value())


def create_checkout_session(order: Order) -> stripe.checkout.Session:
    """
    Create Stripe's payment page for a pending order.
    Raises PaymentProviderError if Stripe cannot be reached or refused.
    """
    params = {
        "mode": "payment",
        # Cards are paid at once. Some other methods (bank debits) complete first and pay
        # days later, which would need two more webhook events.
        "allowed_payment_method_types": ["card"],
        "line_items": [
            {
                "price_data": {
                    "currency": order.currency,
                    "unit_amount": item.unit_price_cents,
                    "product_data": {"name": item.product_name},
                },
                "quantity": item.quantity,
            }
            for item in order.items
        ],
        # Stripe sends this back in every event about the session: the webhook
        "metadata": {"order_id": str(order.id)},
        # An unpaid session expires then, and the expiry webhook gives the stock back.
        "expires_at": int((datetime.now(UTC) + CHECKOUT_SESSION_LIFETIME).timestamp()),
        # Where Stripe sends the browser afterwards. The step 9 frontend build these pages.
        "success_url": f"{settings.client_url}/orders/{order.id}?checkout=success",
        "cancel_url": f"{settings.client_url}/cart",
    }

    try:
        return send_checkout_session(params)
    except stripe.StripeError as error:
        logger.exception(f"Stripe could not create a Checkout Session for order {order.id}")
        raise PaymentProviderError(
            "The payment provider is unavailable. Try again later."
        ) from error


def send_checkout_session(params: dict) -> stripe.checkout.Session:
    """The network call to Stripe. Tests replace this function with a fake."""
    return stripe_client.v1.checkout.sessions.create(params)


def verify_webhook(payload: bytes, signature: str | None) -> dict:
    """
    Check that a webhook request really comes from Stripe, and return its event as a dict.
    Raises InvalidWebhookError if the signature is missing, wrong, or more than 5 minutes old.
    """
    if signature is None:
        raise InvalidWebhookError("Missing Stripe-Signature header.")

    try:
        event = stripe_client.construct_event(
            payload, signature, settings.stripe_webhook_secret.get_secret_value()
        )
    except (ValueError, stripe.SignatureVerificationError) as error:
        raise InvalidWebhookError("Invalid Stripe signature.") from error

    return event.to_dict()
