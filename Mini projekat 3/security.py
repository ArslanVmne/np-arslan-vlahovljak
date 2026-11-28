"""Provjera API kljuca i ogranicavanje broja zahtjeva."""

import secrets
import threading
import time
from collections.abc import Callable


def key_matches(provided: str, expected: str) -> bool:
    """Poredjenje u konstantnom vremenu (zastita od timing napada)."""
    # compare_digest nad str puca na ne-ASCII znakovima, zato poredimo bajtove.
    return secrets.compare_digest(provided.encode(), expected.encode())


class RateLimiter:
    """Najvise `limit` zahtjeva po klijentu u prozoru od `window` sekundi."""

    def __init__(
        self,
        limit: int,
        window: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._window_start = clock()
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def allow(self, client: str) -> bool:
        with self._lock:
            now = self._clock()
            if now - self._window_start >= self._window:
                # Brisanje cijelog rjecnika sprjecava da memorija raste bez kraja.
                self._counts.clear()
                self._window_start = now
            count = self._counts.get(client, 0)
            if count >= self._limit:
                return False
            self._counts[client] = count + 1
            return True
