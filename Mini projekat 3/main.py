"""API za rezervacije sa dva endpointa.

Pokretanje (PowerShell):
    $env:API_KEY = "<tajni kljuc>"
    python main.py        # ili: uvicorn main:app
"""

import os
import threading
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from models import ReservationIn, ReservationOut
from security import RateLimiter, key_matches

MIN_KEY_LENGTH = 16
DISCOUNT_MIN_NIGHTS = 7
DISCOUNT_FACTOR = 0.9  # popust 10%

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class ReservationStore:
    """Cuvanje u memoriji, sa gornjom granicom broja zapisa."""

    def __init__(self, capacity: int) -> None:
        self._capacity = capacity
        self._items: dict[int, ReservationOut] = {}
        self._lock = threading.Lock()

    def add(self, data: ReservationIn) -> ReservationOut:
        nights = (data.odlazak - data.dolazak).days
        total = nights * data.cijena_noci
        if nights >= DISCOUNT_MIN_NIGHTS:
            total *= DISCOUNT_FACTOR

        # Provjera i upis moraju biti pod istim lock-om (inace dupla rezervacija).
        with self._lock:
            if len(self._items) >= self._capacity:
                raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "skladiste je puno")
            for other in self._items.values():
                if (
                    other.soba == data.soba
                    and data.dolazak < other.odlazak
                    and other.dolazak < data.odlazak
                ):
                    raise HTTPException(status.HTTP_409_CONFLICT, "soba je zauzeta u tom terminu")
            reservation = ReservationOut(
                id=len(self._items) + 1,
                gost=data.gost,
                soba=data.soba,
                dolazak=data.dolazak,
                odlazak=data.odlazak,
                noci=nights,
                ukupno=round(total, 2),
            )
            self._items[reservation.id] = reservation
            return reservation

    def get(self, reservation_id: int) -> ReservationOut | None:
        return self._items.get(reservation_id)


def create_app(
    api_key: str | None = None,
    rate_limit: int = 60,
    capacity: int = 1000,
) -> FastAPI:
    """Pravi aplikaciju sa sopstvenim stanjem (svaki test dobija svjezu)."""
    key = api_key if api_key is not None else os.environ.get("API_KEY", "")
    store = ReservationStore(capacity)
    limiter = RateLimiter(rate_limit)
    app = FastAPI(title="Rezervacije API")

    @app.middleware("http")
    async def limit_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        client = request.client.host if request.client else "unknown"
        if not limiter.allow(client):
            return JSONResponse(
                {"detail": "previse zahtjeva"},
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": "60"},
            )
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Ne vracamo poslati unos: otkriva podatke, a za NaN/Infinity rusi odgovor (500).
        errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    def require_api_key(provided: Annotated[str | None, Depends(api_key_header)]) -> None:
        if len(key) < MIN_KEY_LENGTH:
            # Fail closed: bez ispravno podesenog kljuca niko nema pristup.
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "server nije konfigurisan")
        if provided is None or not key_matches(provided, key):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "neispravan API kljuc")

    protected = [Depends(require_api_key)]

    @app.post("/rezervacije", status_code=status.HTTP_201_CREATED, dependencies=protected)
    def create_reservation(data: ReservationIn) -> ReservationOut:
        return store.add(data)

    @app.get("/rezervacije/{reservation_id}", dependencies=protected)
    def get_reservation(reservation_id: Annotated[int, Path(ge=1)]) -> ReservationOut:
        reservation = store.get(reservation_id)
        if reservation is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "rezervacija ne postoji")
        return reservation

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    if len(os.environ.get("API_KEY", "")) < MIN_KEY_LENGTH:
        print(f"Upozorenje: API_KEY nije postavljen ili ima manje od {MIN_KEY_LENGTH} znakova,")
        print('pa ce svi zahtjevi dobiti 503. Postavi ga: $env:API_KEY = "..."')
    uvicorn.run(app, host="127.0.0.1", port=8000)
