"""
Test suite for the Tour Booking Widget API.

Every test runs against its own throwaway SQLite file, so the suite never
touches your real booking database.
"""
import pytest
from fastapi.testclient import TestClient

import app.config as config
from app.database import SQLiteDatabase
from main import app


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def client(tmp_path, monkeypatch):
    """TestClient wired to an isolated database."""
    monkeypatch.setattr(config.settings, "sqlite_path", str(tmp_path / "tour_booking.db"))
    SQLiteDatabase.disconnect()

    with TestClient(app) as test_client:
        yield test_client

    SQLiteDatabase.disconnect()


@pytest.fixture()
def admin(client):
    """Auth headers for the default admin account."""
    response = client.post(
        "/api/admin/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_program(client, admin, **overrides):
    payload = {
        "name": "Alps Adventure",
        "slug": "alps-adventure",
        "description": "7 days in the Alps",
        "duration_days": 7,
        "duration_nights": 6,
        "base_price": 1000.0,
        "insurance_price": 50.0,
        "passenger_price": 100.0,
        **overrides,
    }
    response = client.post("/api/admin/programs", json=payload, headers=admin)
    assert response.status_code in (200, 201), response.text
    return response.json()


# ---------------------------------------------------------------------------
# System
# ---------------------------------------------------------------------------

def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert body["timestamp"]


def test_root_lists_entry_points(client):
    body = client.get("/").json()
    assert body["docs"] == "/docs"
    assert body["health"] == "/health"
    assert "/admin/login" in body["admin"]


def test_api_health_aliases(client):
    for path in ("/api/health", "/api/admin/health", "/api/public/health"):
        assert client.get(path).json()["status"] == "healthy"


def test_admin_panel_is_served(client):
    response = client.get("/admin-panel")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def test_login_with_default_credentials(client):
    response = client.post(
        "/api/admin/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["username"] == "admin"
    assert body["access_token"]


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/admin/login", json={"username": "admin", "password": "nope"}
    )
    assert response.status_code == 401


def test_admin_endpoints_require_a_token(client):
    assert client.get("/api/admin/programs").status_code == 401
    assert client.get("/api/admin/me").status_code == 401

    bad = client.get("/api/admin/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401


def test_me_returns_the_logged_in_admin(client, admin):
    body = client.get("/api/admin/me", headers=admin).json()
    assert body["username"] == "admin"
    assert body["id"] >= 1


# ---------------------------------------------------------------------------
# Program CRUD
# ---------------------------------------------------------------------------

def test_create_list_get_update_delete_program(client, admin):
    created = make_program(client, admin)
    assert created["slug"] == "alps-adventure"
    assert created["base_price"] == 1000.0
    assert created["active"] is True

    listing = client.get("/api/admin/programs", headers=admin).json()
    assert listing["total"] == 1
    assert listing["programs"][0]["id"] == created["id"]

    fetched = client.get(f"/api/admin/programs/{created['id']}", headers=admin).json()
    assert fetched["name"] == "Alps Adventure"

    # PUT replaces the whole document, it is not a partial patch
    updated = client.put(
        f"/api/admin/programs/{created['id']}",
        json={
            "name": created["name"],
            "slug": created["slug"],
            "description": created["description"],
            "duration_days": created["duration_days"],
            "duration_nights": created["duration_nights"],
            "base_price": 1250.0,
            "insurance_price": created["insurance_price"],
            "passenger_price": created["passenger_price"],
            "active": created["active"],
        },
        headers=admin,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["base_price"] == 1250.0

    assert client.delete(f"/api/admin/programs/{created['id']}", headers=admin).status_code == 200
    assert client.get(f"/api/admin/programs/{created['id']}", headers=admin).status_code == 404
    assert client.get("/api/admin/programs", headers=admin).json()["total"] == 0


def test_missing_program_is_404(client, admin):
    assert client.get("/api/admin/programs/9999", headers=admin).status_code == 404
    assert client.delete("/api/admin/programs/9999", headers=admin).status_code == 404


def test_program_payload_is_validated(client, admin):
    response = client.post("/api/admin/programs", json={"slug": "x"}, headers=admin)
    assert response.status_code == 422


def test_duplicate_slug_is_rejected(client, admin):
    make_program(client, admin)
    response = client.post(
        "/api/admin/programs",
        json={"name": "Other", "slug": "alps-adventure"},
        headers=admin,
    )
    assert response.status_code >= 400


# ---------------------------------------------------------------------------
# Public widget API
# ---------------------------------------------------------------------------

def test_public_program_list(client, admin):
    make_program(client, admin)
    make_program(client, admin, name="Desert Run", slug="desert-run", active=False)

    body = client.get("/api/public/widget/programs").json()
    assert body["total"] == 1  # inactive programs are hidden
    assert body["programs"][0]["slug"] == "alps-adventure"


def test_legacy_route_aliases_still_work(client, admin):
    make_program(client, admin)
    for path in ("/widget/programs", "/api/widget/programs"):
        assert client.get(path).json()["total"] == 1


def test_program_detail_includes_related_collections(client, admin):
    program = make_program(client, admin)

    body = client.get(f"/api/public/widget/programs/{program['slug']}").json()
    assert body["program"]["slug"] == "alps-adventure"
    for key in ("dates", "motorcycles", "top_cases", "valises", "helmets", "stops", "activities"):
        assert key in body
        assert isinstance(body[key], list)


def test_program_detail_accepts_package_code(client, admin):
    make_program(client, admin, package_code="MT-100")
    body = client.get("/api/public/widget/programs/MT-100").json()
    assert body["program"]["slug"] == "alps-adventure"


def test_unknown_program_detail_is_404(client):
    assert client.get("/api/public/widget/programs/nope").status_code == 404


def test_embed_widget_page(client, admin):
    make_program(client, admin)
    response = client.get("/api/public/embed/widget", params={"program_slug": "alps-adventure"})
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Tour Booking Widget" in response.text


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

def _seed_program_with_options(client, admin):
    program = make_program(client, admin)

    date = client.post(
        "/api/admin/dates",
        json={
            "program_id": program["id"],
            "start_date": "2026-06-01",
            "end_date": "2026-06-08",
            "available_spots": 5,
        },
        headers=admin,
    ).json()

    motorcycle = client.post(
        "/api/admin/motorcycles",
        json={
            "program_id": program["id"],
            "brand": "BMW",
            "model": "R1250GS",
            "price_per_day": 100.0,
        },
        headers=admin,
    ).json()

    activity = client.post(
        "/api/admin/activities",
        json={
            "program_id": program["id"],
            "name": "Track day",
            "included": False,
            "extra_price": 20.0,
        },
        headers=admin,
    ).json()

    return program, date, motorcycle, activity


def test_booking_price_is_calculated_correctly(client, admin):
    program, date, motorcycle, activity = _seed_program_with_options(client, admin)

    response = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "date_id": date["id"],
            "motorcycle_id": motorcycle["id"],
            "activity_ids": [activity["id"]],
            "insurance_accepted": True,
            "participants": 2,
            "passenger_count": 1,
            "customer_name": "Claire Martin",
            "customer_email": "claire@example.com",
        },
    )
    assert response.status_code in (200, 201), response.text
    body = response.json()

    # 1000 base + 50 insurance + (100/day * 7 days) + 100 passenger + 20 activity
    assert body["total_price"] == 1870.0
    assert body["status"] == "pending"
    assert body["customer_name"] == "Claire Martin"
    assert body["insurance_accepted"] is True


def test_booking_reserves_the_date_spots(client, admin):
    program, date, _, _ = _seed_program_with_options(client, admin)

    client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "date_id": date["id"],
            "insurance_accepted": True,
            "participants": 2,
            "customer_name": "A",
            "customer_email": "a@example.com",
        },
    )

    detail = client.get(f"/api/public/widget/programs/{program['slug']}").json()
    assert detail["dates"][0]["available_spots"] == 3  # 5 - 2


def test_booking_requires_insurance(client, admin):
    program, _, _, _ = _seed_program_with_options(client, admin)
    response = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "customer_name": "X",
            "customer_email": "x@example.com",
        },
    )
    assert response.status_code == 400
    assert "insurance" in response.json()["detail"].lower()


def test_booking_unknown_program_is_404(client):
    response = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": 99999,
            "insurance_accepted": True,
            "customer_name": "X",
            "customer_email": "x@example.com",
        },
    )
    assert response.status_code == 404


def test_booking_without_spots_is_rejected(client, admin):
    program, date, _, _ = _seed_program_with_options(client, admin)
    client.put(
        f"/api/admin/dates/{date['id']}",
        json={
            "program_id": program["id"],
            "start_date": "2026-06-01",
            "end_date": "2026-06-08",
            "available_spots": 0,
        },
        headers=admin,
    )

    response = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "date_id": date["id"],
            "insurance_accepted": True,
            "customer_name": "X",
            "customer_email": "x@example.com",
        },
    )
    assert response.status_code == 400
    assert "spot" in response.json()["detail"].lower()


def test_booking_payload_is_validated(client):
    response = client.post("/api/public/widget/bookings", json={"program_id": 1})
    assert response.status_code == 422


def test_admin_can_list_and_update_bookings(client, admin):
    program, _, _, _ = _seed_program_with_options(client, admin)
    booking = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "insurance_accepted": True,
            "customer_name": "Claire",
            "customer_email": "claire@example.com",
        },
    ).json()

    listing = client.get("/api/admin/bookings", headers=admin).json()
    assert listing["total"] == 1
    assert listing["bookings"][0]["id"] == booking["id"]

    updated = client.put(
        f"/api/admin/bookings/{booking['id']}/status",
        params={"status_val": "confirmed"},
        headers=admin,
    )
    assert updated.status_code == 200
    assert updated.json()["success"] is True

    listing = client.get("/api/admin/bookings", headers=admin).json()
    assert listing["bookings"][0]["status"] == "confirmed"


def test_booking_status_validation(client, admin):
    program, _, _, _ = _seed_program_with_options(client, admin)
    booking = client.post(
        "/api/public/widget/bookings",
        json={
            "program_id": program["id"],
            "insurance_accepted": True,
            "customer_name": "X",
            "customer_email": "x@example.com",
        },
    ).json()

    bad = client.put(
        f"/api/admin/bookings/{booking['id']}/status",
        params={"status_val": "banana"},
        headers=admin,
    )
    assert bad.status_code == 400

    missing = client.put(
        "/api/admin/bookings/99999/status",
        params={"status_val": "confirmed"},
        headers=admin,
    )
    assert missing.status_code == 404


# ---------------------------------------------------------------------------
# Other resources
# ---------------------------------------------------------------------------

def test_hotel_stop_and_activity_crud(client, admin):
    program = make_program(client, admin)

    stop = client.post(
        "/api/admin/stops",
        json={"program_id": program["id"], "location": "Lyon", "day_from": 1, "day_to": 3},
        headers=admin,
    ).json()
    assert stop["location"] == "Lyon"

    hotel = client.post(
        "/api/admin/hotels",
        json={
            "program_id": program["id"],
            "stop_id": stop["id"],
            "name": "Hotel Lumiere",
            "stars": 4,
            "price_per_night": 90.0,
        },
        headers=admin,
    ).json()
    assert hotel["stars"] == 4

    updated = client.put(
        f"/api/admin/hotels/{hotel['id']}",
        json={
            "program_id": program["id"],
            "stop_id": stop["id"],
            "name": "Hotel Lumiere",
            "stars": 5,
            "price_per_night": 95.0,
        },
        headers=admin,
    )
    assert updated.status_code == 200
    assert updated.json()["stars"] == 5

    assert client.delete(f"/api/admin/hotels/{hotel['id']}", headers=admin).status_code == 200
    assert client.get("/api/admin/hotels", headers=admin).json()["total"] == 0


def test_listing_endpoints_start_empty(client, admin):
    for path in (
        "/api/admin/motorcycles",
        "/api/admin/hotels",
        "/api/admin/stops",
        "/api/admin/activities",
        "/api/admin/dates",
        "/api/admin/bookings",
        "/api/admin/helmets",
        "/api/admin/valises",
        "/api/admin/top-cases",
    ):
        body = client.get(path, headers=admin).json()
        assert body["total"] == 0, f"{path} should start empty"
