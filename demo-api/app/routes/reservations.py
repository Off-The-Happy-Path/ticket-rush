from fastapi import APIRouter, Header

from app.booking import reserve_seat
from app.idempotency import run_idempotent
from app.models import ErrorResponse, Reservation, ReservationRequest

router = APIRouter(tags=["reservations"])


@router.post(
    "/reservations",
    response_model=Reservation,
    status_code=201,
    responses={
        403: {"model": ErrorResponse, "description": "Sale not open yet"},
        404: {"model": ErrorResponse, "description": "Event or seat not found"},
        409: {"model": ErrorResponse, "description": "Seat not available, or same Idempotency-Key still running"},
        422: {"model": ErrorResponse, "description": "Idempotency-Key reused with a different request"},
    },
)
async def create_reservation(request: ReservationRequest,
                             idempotency_key: str | None = Header(default=None, max_length=255)):
    return await run_idempotent("/reservations", idempotency_key, request.model_dump(),
                                lambda: reserve_seat(request))
