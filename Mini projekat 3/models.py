"""Ulazni i izlazni modeli API-ja. Sva validacija unosa je ovdje."""

import re
from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_NIGHTS = 30
MAX_PRICE_PER_NIGHT = 10_000
MAX_ROOM = 999
NAME_PATTERN = r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$"  # slova, razmak, apostrof, crtica
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class ReservationIn(BaseModel):
    """Tijelo POST zahtjeva. Nepoznata polja se odbijaju."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    gost: str = Field(min_length=2, max_length=100, pattern=NAME_PATTERN)
    soba: int = Field(strict=True, ge=1, le=MAX_ROOM)
    dolazak: date
    odlazak: date
    cijena_noci: float = Field(strict=True, gt=0, le=MAX_PRICE_PER_NIGHT, allow_inf_nan=False)

    @field_validator("dolazak", "odlazak", mode="before")
    @classmethod
    def only_iso_date(cls, value: object) -> object:
        # Bez ovoga Pydantic prihvata i Unix timestamp (broj) kao datum.
        if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
            raise ValueError("datum mora biti u formatu YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def check_stay_length(self) -> Self:
        nights = (self.odlazak - self.dolazak).days
        if nights < 1:
            raise ValueError("odlazak mora biti poslije dolaska")
        if nights > MAX_NIGHTS:
            raise ValueError(f"boravak moze trajati najvise {MAX_NIGHTS} noci")
        return self


class ReservationOut(BaseModel):
    """Sacuvana rezervacija sa izracunatom cijenom."""

    id: int
    gost: str
    soba: int
    dolazak: date
    odlazak: date
    noci: int
    ukupno: float
