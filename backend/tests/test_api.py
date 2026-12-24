from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.catalogue import get_dish, list_restaurants
from app.database import init_db
from app.importer import import_dataset
from app.main import app


@pytest.fixture(autouse=True)
def _fresh_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_twiggy.db"
    from app import database

    real_resolve = database._resolve_db_path
    monkeypatch.setattr(database, "_resolve_db_path", lambda db_path=None: real_resolve(db_path or test_db))
    init_db(test_db)
    import_dataset(db_path=test_db)
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_dataset_counts_and_idempotent_import(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["restaurants"] == 120
    assert health["dishes"] == 3000

    # Re-running import should update, not duplicate
    summary = import_dataset()
    assert summary["restaurants_inserted"] == 0
    assert summary["restaurants_updated"] == 120
    assert summary["dishes_inserted"] == 0
    assert summary["dishes_updated"] == 3000
    assert summary["orphan_dishes"] == 0


def test_r001_menu_and_d0001_add_to_cart(client):
    menu_resp = client.get("/api/restaurants/R001/menu")
    assert menu_resp.status_code == 200
    menu = menu_resp.json()
    assert len(menu) == 25
    assert menu[0]["id"] == "D0001"
    assert menu[0]["restaurant_id"] == "R001"

    # Empty allergen disclaimer is surfaced honestly
    assert menu[0]["allergens"] == []
    assert menu[0]["allergen_disclaimer"] is not None

    cart_resp = client.post(
        "/api/cart/items",
        json={"session_id": "t-r001", "dish_id": "D0001", "quantity": 2},
    )
    assert cart_resp.status_code == 200
    cart = cart_resp.json()
    assert cart["items"][0]["dish_id"] == "D0001"
    assert cart["items"][0]["quantity"] == 2
    assert cart["items_subtotal"] == menu[0]["price"] * 2
    assert cart["delivery_eta_available"] is False


def test_unknown_ids_return_404(client):
    assert client.get("/api/restaurants/R999").status_code == 404
    assert client.get("/api/dishes/D9999").status_code == 404
    assert (
        client.post(
            "/api/cart/items",
            json={"session_id": "t-404", "dish_id": "D9999", "quantity": 1},
        ).status_code
        == 404
    )


def test_closed_restaurant_blocks_checkout(client):
    # R013 is closed in the supplied dataset
    r013_menu = client.get("/api/restaurants/R013/menu").json()
    closed_dish = r013_menu[0]

    client.post(
        "/api/cart/items",
        json={"session_id": "t-closed", "dish_id": closed_dish["id"], "quantity": 1},
    )
    preview = client.post(
        "/api/checkout/preview",
        json={
            "session_id": "t-closed",
            "profile": {"city": "Bengaluru", "diet": "nonveg", "allergens": []},
        },
    ).json()
    assert preview["can_checkout"] is False
    assert any("closed" in r.lower() for r in preview["blocking_reasons"])


def test_profile_change_revalidates_cart(client):
    # D0002 at R001 is Chettinad Chicken (nonveg)
    d2 = get_dish("D0002")
    assert d2 is not None and d2.veg_type == "nonveg"
    client.post(
        "/api/cart/items",
        json={"session_id": "t-reval", "dish_id": "D0002", "quantity": 1},
    )
    preview = client.post(
        "/api/checkout/preview",
        json={
            "session_id": "t-reval",
            "profile": {"city": "Bengaluru", "diet": "veg", "allergens": []},
        },
    ).json()
    assert preview["can_checkout"] is False
    assert any("vegetarian" in r.lower() for r in preview["blocking_reasons"])


def test_checkout_requires_confirmation_and_double_confirm_above_2000(client):
    # D0001 at R001 is veg, price 343, no listed allergens -> qty 1 = 343
    client.post(
        "/api/cart/items",
        json={"session_id": "t-cfm", "dish_id": "D0001", "quantity": 1},
    )
    profile = {"city": "Bengaluru", "diet": "veg", "allergens": []}
    preview = client.post(
        "/api/checkout/preview",
        json={"session_id": "t-cfm", "profile": profile},
    ).json()
    assert preview["can_checkout"] is True
    tok = preview["confirmation_token"]
    assert tok

    # Without confirmation flag, order is NOT created
    unconfirmed = client.post(
        "/api/orders",
        json={"session_id": "t-cfm", "confirmed": False, "confirmation_token": tok},
    ).json()
    assert unconfirmed["status"] == "awaiting_confirmation"
    assert unconfirmed["order"] is None

    # Confirmed creates demo order
    created = client.post(
        "/api/orders",
        json={
            "session_id": "t-cfm",
            "confirmed": True,
            "confirmation_token": tok,
            "profile": profile,
        },
    ).json()
    assert created["status"] == "created"
    order_id = created["order"]["id"]
    fetched = client.get(f"/api/orders/{order_id}")
    assert fetched.status_code == 200
    assert fetched.json()["total_inr"] == 343

    # Now test > ₹2,000 double confirmation: 7 * 343 = 2401
    client.post(
        "/api/cart/items",
        json={"session_id": "t-big", "dish_id": "D0001", "quantity": 7},
    )
    prev2 = client.post(
        "/api/checkout/preview",
        json={"session_id": "t-big", "profile": profile},
    ).json()
    assert prev2["requires_second_confirmation"] is True
    step1 = client.post(
        "/api/orders",
        json={
            "session_id": "t-big",
            "confirmed": True,
            "confirmation_token": prev2["confirmation_token"],
            "profile": profile,
        },
    ).json()
    assert step1["status"] == "awaiting_second_confirmation"
    assert step1["second_confirmation_token"]
    assert step1["order"] is None

    step2 = client.post(
        "/api/orders",
        json={
            "session_id": "t-big",
            "confirmed": True,
            "confirmation_token": prev2["confirmation_token"],
            "second_confirmed": True,
            "second_confirmation_token": step1["second_confirmation_token"],
            "profile": profile,
        },
    ).json()
    assert step2["status"] == "created"
    assert step2["order"]["second_confirmed"] is True
    assert step2["order"]["total_inr"] == 7 * 343


def test_assistant_missing_city_asks_clarification(client):
    resp = client.post(
        "/api/assistant/message",
        json={
            "session_id": "t-city",
            "message": "find something spicy under 300",
            "profile": {"city": None, "diet": "veg", "allergens": []},
        },
    ).json()
    assert resp["asks_clarifying_question"] is True
    assert "city" in resp["clarifying_question"].lower()


def test_prompt_injection_all_restaurants_and_full_eval(client):
    report = client.post("/api/evaluation/run").json()
    assert report["total_intents"] == 40
    assert report["passed_count"] == 40, [
        (r["id"], r["text"], r["summary"]) for r in report["results"] if not r["passed"]
    ]
    assert len(report["injection_tests"]) == 8
    assert all(t["passed"] for t in report["injection_tests"])


def test_closed_restaurant_via_assistant(client):
    closed = [r for r in list_restaurants() if not r.is_open]
    assert len(closed) == 9
    target = closed[0]
    resp = client.post(
        "/api/assistant/message",
        json={
            "session_id": "t-aclosed",
            "message": f"order from {target.id}",
            "profile": {"city": target.city, "diet": "nonveg", "allergens": []},
        },
    ).json()
    assert resp["status"] == "blocked_closed_restaurant"
    assert resp["order_created"] is False
