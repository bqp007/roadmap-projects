import logging

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.webhook_event import ProcessedWebhookEvent
from app.services import orders as order_service

logger = logging.getLogger(__name__)

HANDLED_EVENTS = {"checkout.session.completed", "checkout.session.expired"}


def handle_event(db: Session, event: dict) -> None:
    """
    Apply one verified Stripe event to its order, in one transaction, at most once.
    """
    if event["type"] not in HANDLED_EVENTS:
        return  # `stripe listen`` forwards every event type; we need only these two

    session = event["data"]["object"]
    order_id = _order_id(session)
    try:
        if _record_event(db, event["id"]) and order_id is not None:
            if event["type"] == "checkout.session.expired":
                order_service.cancel_order(db, order_id)
            elif session.get("payment_status") == "paid":
                order_service.mark_order_paid(db, order_id)

        db.commit()

    except Exception:
        # The event is not recorded either, so Stripe's next retry tries again.
        db.rollback()
        raise


def _record_event(db: Session, event_id: str) -> bool:
    """
    Remember the event.
    Returns False if it was processed before (a retry or a replay).
    If two deliveries of one event arrive at once, the second INSERT waits until the
    first transaction commits, then finds the id and inserts nothing.
    """

    inserted = db.scalar(
        insert(ProcessedWebhookEvent)
        .values(stripe_event_id=event_id)
        .on_conflict_do_nothing()
        .returning(ProcessedWebhookEvent.stripe_event_id)
    )

    return inserted is not None


def _order_id(session: dict) -> int | None:
    """
    The order a Checkout Session pays for. Our checkout puts it in the metadata;
    test sessions made by `stripe trigger` have none.
    """
    order_id = (session.get("metadata") or {}).get("order_id")
    if order_id is None:
        logger.warning(f"Stripe session {session.get('id')} has no order_id; ignored.")
        return None

    return int(order_id)
