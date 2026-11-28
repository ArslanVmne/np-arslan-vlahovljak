from typing import Any

import pytest
from fastapi.testclient import TestClient

from main import create_app
from security import RateLimiter

KEY = "test-kljuc-samo-za-testove"
AUTH = {"X-API-Key": KEY}


def payload(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "gost": "Marko Marković",
        "soba": 101,
        "dolazak": "2027-03-01",
        "odlazak": "2027-03-04",
        "cijena_noci": 50.0,
    }
    data.update(changes)
    return data


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(api_key=KEY))


# --- Uspjesni scenariji ---


def test_create_and_read_reservation(client: TestClient) -> None:
    created = client.post("/rezervacije", json=payload(), headers=AUTH)
    assert created.status_code == 201
    body = created.json()
    assert body["noci"] == 3
    assert body["ukupno"] == 150.0

    fetched = client.get(f"/rezervacije/{body['id']}", headers=AUTH)
    assert fetched.status_code == 200
    assert fetched.json() == body


# --- Granicni slucajevi ---


@pytest.mark.parametrize(
    ("departure", "nights", "total"),
    [
        ("2027-03-02", 1, 50.0),  # najkraci boravak
        ("2027-03-07", 6, 300.0),  # jos nema popusta
        ("2027-03-08", 7, 315.0),  # od 7 noci popust 10%
        ("2027-03-31", 30, 1350.0),  # najduzi dozvoljen
    ],
)
def test_stay_length_boundaries(
    client: TestClient, departure: str, nights: int, total: float
) -> None:
    response = client.post("/rezervacije", json=payload(odlazak=departure), headers=AUTH)
    assert response.status_code == 201
    assert response.json()["noci"] == nights
    assert response.json()["ukupno"] == total


@pytest.mark.parametrize(
    "departure",
    [
        "2027-03-01",  # isti dan (0 noci)
        "2027-02-28",  # prije dolaska
        "2027-04-01",  # 31 noc
    ],
)
def test_invalid_stay_length(client: TestClient, departure: str) -> None:
    response = client.post("/rezervacije", json=payload(odlazak=departure), headers=AUTH)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"soba": 1},
        {"soba": 999},
        {"cijena_noci": 0.01},
        {"cijena_noci": 10_000},
        {"gost": "Al"},
        {"gost": "a" * 100},
        {"gost": "Ana-Marija O'Neil"},
    ],
)
def test_accepted_edge_values(client: TestClient, changes: dict[str, Any]) -> None:
    response = client.post("/rezervacije", json=payload(**changes), headers=AUTH)
    assert response.status_code == 201


# --- Neispravni unosi ---


@pytest.mark.parametrize(
    "changes",
    [
        {"soba": 0},
        {"soba": 1000},
        {"soba": "101"},
        {"soba": True},
        {"cijena_noci": 0},
        {"cijena_noci": -5},
        {"cijena_noci": 10_000.01},
        {"cijena_noci": "50"},
        {"gost": ""},
        {"gost": "   "},
        {"gost": "a" * 101},
        {"gost": "<script>alert(1)</script>"},
        {"gost": "Robert'); DROP TABLE gosti;--"},
        {"dolazak": "01.03.2027"},
        {"dolazak": "2027-02-30"},
        {"dolazak": 1_800_000_000},
        {"dolazak": None},
        {"id": 999},  # nepoznato polje (mass assignment)
    ],
)
def test_rejected_input(client: TestClient, changes: dict[str, Any]) -> None:
    response = client.post("/rezervacije", json=payload(**changes), headers=AUTH)
    assert response.status_code == 422


def test_missing_field(client: TestClient) -> None:
    data = payload()
    del data["gost"]
    response = client.post("/rezervacije", json=data, headers=AUTH)
    assert response.status_code == 422


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e400"])
def test_non_finite_numbers_are_rejected(client: TestClient, number: str) -> None:
    raw = (
        '{"gost": "Ana", "soba": 1, "dolazak": "2027-03-01", '
        f'"odlazak": "2027-03-02", "cijena_noci": {number}}}'
    )
    headers = {**AUTH, "Content-Type": "application/json"}
    response = client.post("/rezervacije", content=raw, headers=headers)
    assert response.status_code == 422


def test_malformed_json(client: TestClient) -> None:
    headers = {**AUTH, "Content-Type": "application/json"}
    response = client.post("/rezervacije", content="{nije json", headers=headers)
    assert response.status_code == 422


def test_error_response_does_not_echo_input(client: TestClient) -> None:
    response = client.post("/rezervacije", json=payload(gost="<tajna123>"), headers=AUTH)
    assert response.status_code == 422
    assert "tajna123" not in response.text


@pytest.mark.parametrize(
    ("reservation_id", "expected"),
    [("999", 404), ("0", 422), ("-1", 422), ("abc", 422)],
)
def test_get_with_bad_id(client: TestClient, reservation_id: str, expected: int) -> None:
    response = client.get(f"/rezervacije/{reservation_id}", headers=AUTH)
    assert response.status_code == expected


# --- Preklapanje termina i kapacitet ---


def test_overlapping_reservation_is_refused(client: TestClient) -> None:
    assert client.post("/rezervacije", json=payload(), headers=AUTH).status_code == 201
    overlap = payload(dolazak="2027-03-03", odlazak="2027-03-05")
    assert client.post("/rezervacije", json=overlap, headers=AUTH).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"dolazak": "2027-03-04", "odlazak": "2027-03-06"},  # dolazak na dan odlaska
        {"dolazak": "2027-02-27", "odlazak": "2027-03-01"},  # odlazak na dan dolaska
        {"soba": 102},  # isti termin, druga soba
    ],
)
def test_non_overlapping_reservation_is_allowed(
    client: TestClient, changes: dict[str, Any]
) -> None:
    assert client.post("/rezervacije", json=payload(), headers=AUTH).status_code == 201
    response = client.post("/rezervacije", json=payload(**changes), headers=AUTH)
    assert response.status_code == 201


def test_full_store_refuses_new_reservations() -> None:
    client = TestClient(create_app(api_key=KEY, capacity=1))
    assert client.post("/rezervacije", json=payload(), headers=AUTH).status_code == 201
    response = client.post("/rezervacije", json=payload(soba=102), headers=AUTH)
    assert response.status_code == 503


# --- Autentifikacija i rate limit ---


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-API-Key": ""},
        {"X-API-Key": "pogresan-kljuc"},
        {"X-API-Key": "ključ".encode()},  # ne-ASCII ne smije izazvati 500
    ],
)
def test_both_endpoints_require_valid_key(
    client: TestClient, headers: dict[str, str | bytes]
) -> None:
    post = client.post("/rezervacije", json=payload(), headers=headers)
    get = client.get("/rezervacije/1", headers=headers)
    assert post.status_code == 401
    assert get.status_code == 401


@pytest.mark.parametrize("server_key", ["", "kratak"])
def test_missing_or_weak_server_key_fails_closed(server_key: str) -> None:
    client = TestClient(create_app(api_key=server_key))
    response = client.get("/rezervacije/1", headers={"X-API-Key": server_key})
    assert response.status_code == 503


def test_key_is_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_KEY", KEY)
    client = TestClient(create_app())
    assert client.get("/rezervacije/1", headers=AUTH).status_code == 404


def test_rate_limit_also_counts_failed_logins() -> None:
    client = TestClient(create_app(api_key=KEY, rate_limit=3))
    for _ in range(3):
        assert client.get("/rezervacije/1").status_code == 401
    response = client.get("/rezervacije/1", headers=AUTH)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_rate_limit_resets_after_window() -> None:
    now = [0.0]
    limiter = RateLimiter(limit=1, window=60, clock=lambda: now[0])
    assert limiter.allow("a")
    assert not limiter.allow("a")
    assert limiter.allow("b")  # drugi klijent ima svoj brojac
    now[0] = 59.9
    assert not limiter.allow("a")
    now[0] = 60.0
    assert limiter.allow("a")
