from fastapi import APIRouter, Header

from app.booking import get_order_or_404, place_order
from app.idempotency import run_idempotent
from app.models import ErrorResponse, Order, OrderRequest

router = APIRouter(tags=["orders"])


@router.post(
    "/orders",
    response_model=Order,
    status_code=201,
    responses={
        404: {"model": ErrorResponse, "description": "Reservation not found"},
        409: {"model": ErrorResponse, "description": "Reservation already paid, or same Idempotency-Key still running"},
        410: {"model": ErrorResponse, "description": "Reservation expired"},
        422: {"model": ErrorResponse, "description": "Idempotency-Key reused with a different request"},
    },
)
async def create_order(request: OrderRequest, idempotency_key: str | None = Header(default=None, max_length=255)):
    return await run_idempotent("/orders", idempotency_key, request.model_dump(), lambda: place_order(request))


@router.get("/orders/{order_id}", response_model=Order, responses={404: {"model": ErrorResponse}})
async def get_order(order_id: str) -> Order:
    return await get_order_or_404(order_id)
