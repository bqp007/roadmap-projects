from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool

from app.api.deps import DbSession
from app.services import payments
from app.services import webhooks as webhook_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/stripe")
async def stripe_webhook(request: Request, db: DbSession):
    """Stripe calls this function. No log-in required: the Stripe Signature already proves who sends it."""
    # The raw bytes, exactly as sent: the signature covers these bytes. A pydantic body
    # would parse the JSON, and turning it back into bytes would not give the same bytes.
    payload = await request.body()
    event = payments.verify_webhook(payload, request.headers.get("Stripe-Signature"))
    # The database code is synchronous. Run directly in an async route, it would block
    # every other request while it waits, so it runs in a worker thread instead.
    await run_in_threadpool(webhook_service.handle_event, db, event)

    return {"received": True}
