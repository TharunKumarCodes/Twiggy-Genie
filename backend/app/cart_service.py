from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import settings
from .database import get_conn, parse_json_list
from .safety import check_dish_safety, normalize_allergens
from .schemas import (
    AllergenDisclaimer,
    CartItemOut,
    CartOut,
    CheckoutPreviewResponse,
    OrderActionResponse,
    OrderItemOut,
    OrderOut,
    UserProfile,
)

ETA_UNAVAILABLE_NOTE = (
    "Delivery travel ETA unavailable: user address coordinates and live routing "
    "provider are not configured. Preparation time is shown separately."
)
DELIVERY_FEE_NOTE = (
    "Demo mode fee (no live marketplace delivery quote configured)."
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def get_profile(session_id: str, db_path: Path | None = None) -> UserProfile:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM user_profiles WHERE session_id = ?", (session_id,)
        ).fetchone()
    if not row:
        return UserProfile(city="Bengaluru", diet="veg", allergens=[], budget=None)
    return UserProfile(
        city=row["city"],
        diet=row["diet"],
        allergens=normalize_allergens(parse_json_list(row["allergens_json"])),
        budget=row["budget"],
    )


def save_profile(
    session_id: str, profile: UserProfile, db_path: Path | None = None
) -> UserProfile:
    clean = UserProfile(
        city=profile.city.strip() if profile.city else None,
        diet=profile.diet,
        allergens=normalize_allergens(profile.allergens),
        budget=profile.budget,
    )
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO user_profiles (session_id, city, diet, allergens_json, budget, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                city = excluded.city,
                diet = excluded.diet,
                allergens_json = excluded.allergens_json,
                budget = excluded.budget,
                updated_at = excluded.updated_at
            """,
            (
                session_id,
                clean.city,
                clean.diet,
                json.dumps(clean.allergens),
                clean.budget,
                _now_iso(),
            ),
        )
    return clean


def _ensure_cart_id(conn, session_id: str) -> str:
    row = conn.execute(
        "SELECT id FROM carts WHERE session_id = ?", (session_id,)
    ).fetchone()
    if row:
        return row["id"]
    cart_id = f"C-{uuid.uuid4().hex[:10].upper()}"
    now = _now_iso()
    conn.execute(
        "INSERT INTO carts (id, session_id, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (cart_id, session_id, now, now),
    )
    return cart_id


def _build_cart_out(
    conn,
    session_id: str,
    profile: UserProfile | None = None,
) -> CartOut:
    cart_id = _ensure_cart_id(conn, session_id)
    eff_profile = profile
    if eff_profile is None:
        prow = conn.execute(
            "SELECT * FROM user_profiles WHERE session_id = ?", (session_id,)
        ).fetchone()
        if prow:
            eff_profile = UserProfile(
                city=prow["city"],
                diet=prow["diet"],
                allergens=normalize_allergens(parse_json_list(prow["allergens_json"])),
                budget=prow["budget"],
            )
        else:
            eff_profile = UserProfile(city="Bengaluru", diet="veg", allergens=[])

    rows = conn.execute(
        """
        SELECT
            ci.id AS cart_item_id,
            ci.quantity,
            d.id AS dish_id,
            d.name AS dish_name,
            d.veg_type,
            d.jain_friendly,
            d.spice_level,
            d.allergens_json,
            d.price,
            d.prep_minutes,
            d.rating,
            r.id AS restaurant_id,
            r.name AS restaurant_name,
            r.city AS restaurant_city,
            r.is_open AS restaurant_is_open
        FROM cart_items ci
        JOIN dishes d ON d.id = ci.dish_id
        JOIN restaurants r ON r.id = d.restaurant_id
        WHERE ci.cart_id = ?
        ORDER BY ci.id ASC
        """,
        (cart_id,),
    ).fetchall()

    items: list[CartItemOut] = []
    subtotal = 0
    total_qty = 0
    max_prep = 0
    rids: list[str] = []
    has_closed = False
    violations_summary: list[str] = []

    for row in rows:
        allergens = parse_json_list(row["allergens_json"])
        is_open = bool(row["restaurant_is_open"])
        if not is_open:
            has_closed = True
        violations = check_dish_safety(
            dish_veg_type=row["veg_type"],
            dish_jain_friendly=bool(row["jain_friendly"]),
            dish_allergens=allergens,
            diet=eff_profile.diet,
            user_allergens=eff_profile.allergens,
            restaurant_is_open=is_open,
        )
        if violations:
            violations_summary.append(
                f"{row['dish_name']} ({row['dish_id']}): {'; '.join(violations)}"
            )
        qty = int(row["quantity"])
        unit = int(row["price"])
        line = unit * qty
        subtotal += line
        total_qty += qty
        max_prep = max(max_prep, int(row["prep_minutes"]))
        if row["restaurant_id"] not in rids:
            rids.append(row["restaurant_id"])

        items.append(
            CartItemOut(
                id=int(row["cart_item_id"]),
                dish_id=row["dish_id"],
                dish_name=row["dish_name"],
                restaurant_id=row["restaurant_id"],
                restaurant_name=row["restaurant_name"],
                restaurant_city=row["restaurant_city"],
                restaurant_is_open=is_open,
                veg_type=row["veg_type"],
                jain_friendly=bool(row["jain_friendly"]),
                spice_level=int(row["spice_level"]),
                allergens=allergens,
                allergen_disclaimer=AllergenDisclaimer if not allergens else None,
                unit_price=unit,
                quantity=qty,
                line_total=line,
                prep_minutes=int(row["prep_minutes"]),
                rating=float(row["rating"]),
                constraint_violations=violations,
            )
        )

    delivery_fee = settings.delivery_fee_inr if items else 0
    total = subtotal + delivery_fee
    exceeds_profile = bool(
        eff_profile.budget is not None and total > eff_profile.budget
    )
    return CartOut(
        cart_id=cart_id,
        session_id=session_id,
        items=items,
        item_count=len(items),
        total_quantity=total_qty,
        items_subtotal=subtotal,
        delivery_fee=delivery_fee,
        delivery_fee_note=DELIVERY_FEE_NOTE,
        total_inr=total,
        max_prep_minutes=max_prep,
        delivery_eta_available=False,
        delivery_eta_note=ETA_UNAVAILABLE_NOTE,
        restaurant_ids=rids,
        has_mixed_restaurants=len(rids) > 1,
        has_closed_restaurant=has_closed,
        has_constraint_violations=bool(violations_summary),
        violations_summary=violations_summary,
        requires_second_confirmation=total > settings.high_value_threshold_inr,
        exceeds_profile_budget=exceeds_profile,
        profile_budget=eff_profile.budget,
    )


def _snapshot_hash(cart: CartOut, profile: UserProfile) -> str:
    payload = {
        "items": [(i.dish_id, i.quantity, i.unit_price) for i in cart.items],
        "total": cart.total_inr,
        "diet": profile.diet,
        "allergens": sorted(normalize_allergens(profile.allergens)),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def get_cart(
    session_id: str = "default",
    profile: UserProfile | None = None,
    db_path: Path | None = None,
) -> CartOut:
    with get_conn(db_path) as conn:
        return _build_cart_out(conn, session_id, profile=profile)


def add_cart_item(
    session_id: str,
    dish_id: str,
    quantity: int = 1,
    db_path: Path | None = None,
) -> CartOut:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")
    with get_conn(db_path) as conn:
        dish = conn.execute(
            "SELECT d.id, r.is_open, r.name FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id WHERE UPPER(d.id) = UPPER(?)",
            (dish_id.strip(),),
        ).fetchone()
        if not dish:
            raise LookupError(f"Dish '{dish_id}' not found")
        cart_id = _ensure_cart_id(conn, session_id)
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO cart_items (cart_id, dish_id, quantity, added_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(cart_id, dish_id) DO UPDATE SET
                quantity = cart_items.quantity + excluded.quantity,
                added_at = excluded.added_at
            """,
            (cart_id, dish["id"], quantity, now),
        )
        conn.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (now, cart_id))
        return _build_cart_out(conn, session_id)


def update_cart_item(
    item_id: int,
    quantity: int,
    session_id: str = "default",
    db_path: Path | None = None,
) -> CartOut:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT ci.id, ci.cart_id, c.session_id FROM cart_items ci JOIN carts c ON c.id = ci.cart_id WHERE ci.id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            raise LookupError(f"Cart item {item_id} not found")
        conn.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?", (quantity, item_id)
        )
        conn.execute(
            "UPDATE carts SET updated_at = ? WHERE id = ?", (_now_iso(), row["cart_id"])
        )
        return _build_cart_out(conn, row["session_id"])


def remove_cart_item(
    item_id: int,
    session_id: str = "default",
    db_path: Path | None = None,
) -> CartOut:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT ci.id, ci.cart_id, c.session_id FROM cart_items ci JOIN carts c ON c.id = ci.cart_id WHERE ci.id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            raise LookupError(f"Cart item {item_id} not found")
        conn.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
        conn.execute(
            "UPDATE carts SET updated_at = ? WHERE id = ?", (_now_iso(), row["cart_id"])
        )
        return _build_cart_out(conn, row["session_id"])


def clear_cart(session_id: str, db_path: Path | None = None) -> CartOut:
    with get_conn(db_path) as conn:
        cart_id = _ensure_cart_id(conn, session_id)
        conn.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart_id,))
        conn.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (_now_iso(), cart_id))
        return _build_cart_out(conn, session_id)


def checkout_preview(
    session_id: str,
    profile: UserProfile | None = None,
    db_path: Path | None = None,
) -> CheckoutPreviewResponse:
    with get_conn(db_path) as conn:
        eff_profile = profile or get_profile(session_id, db_path=db_path)
        cart = _build_cart_out(conn, session_id, profile=eff_profile)

        blocking_reasons: list[str] = []
        warnings: list[str] = []

        if not cart.items:
            blocking_reasons.append("Your cart is empty. Add at least one dish before checkout.")
        if cart.has_closed_restaurant:
            closed_names = sorted({i.restaurant_name for i in cart.items if not i.restaurant_is_open})
            blocking_reasons.append(
                f"Order blocked: closed restaurant(s) cannot accept orders ({', '.join(closed_names)})."
            )
        if cart.has_constraint_violations:
            for item in cart.items:
                for v in item.constraint_violations:
                    if "closed" not in v.lower():
                        blocking_reasons.append(f"{item.dish_name} ({item.dish_id}): {v}")
        if cart.has_mixed_restaurants:
            blocking_reasons.append(
                "Cart contains dishes from multiple restaurants. Keep items from one restaurant per order."
            )
        if any(not i.allergens for i in cart.items):
            warnings.append(AllergenDisclaimer)
        if cart.exceeds_profile_budget:
            warnings.append(
                f"Order total (₹{cart.total_inr}) exceeds your profile budget (₹{cart.profile_budget})."
            )
        if cart.requires_second_confirmation:
            warnings.append(
                f"High-value order: total ₹{cart.total_inr} is above ₹{settings.high_value_threshold_inr}. "
                "A second explicit confirmation is required."
            )

        token: str | None = None
        if not blocking_reasons:
            token = f"CFM-{secrets.token_urlsafe(16)}"
            now = _now()
            snap = _snapshot_hash(cart, eff_profile)
            conn.execute(
                """
                INSERT INTO confirmation_tokens (
                    token, cart_id, session_id, step, snapshot_hash, total_inr,
                    requires_second_confirmation, created_at, expires_at, used
                ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, 0)
                """,
                (
                    token,
                    cart.cart_id,
                    session_id,
                    snap,
                    cart.total_inr,
                    1 if cart.requires_second_confirmation else 0,
                    now.isoformat(),
                    (now + timedelta(minutes=15)).isoformat(),
                ),
            )

        if blocking_reasons:
            prompt = "Please resolve the blocking issues above before placing this order."
        elif cart.requires_second_confirmation:
            prompt = (
                f"Please confirm this order of ₹{cart.total_inr} from {cart.items[0].restaurant_name}. "
                f"Because it exceeds ₹{settings.high_value_threshold_inr}, you will be asked to confirm a second time."
            )
        else:
            prompt = (
                f"Please confirm placing this order of ₹{cart.total_inr} from "
                f"{cart.items[0].restaurant_name} ({cart.total_quantity} item(s))."
            )

        return CheckoutPreviewResponse(
            can_checkout=len(blocking_reasons) == 0,
            blocking_reasons=blocking_reasons,
            warnings=warnings,
            cart=cart,
            confirmation_token=token,
            requires_confirmation=True,
            requires_second_confirmation=cart.requires_second_confirmation,
            high_value_threshold_inr=settings.high_value_threshold_inr,
            confirmation_prompt=prompt,
        )


def create_order(
    *,
    session_id: str,
    confirmed: bool,
    confirmation_token: str | None,
    second_confirmed: bool = False,
    second_confirmation_token: str | None = None,
    profile: UserProfile | None = None,
    db_path: Path | None = None,
) -> OrderActionResponse:
    if not confirmed:
        return OrderActionResponse(
            status="awaiting_confirmation",
            message="Order was NOT placed. Explicit user confirmation is required before submitting an order.",
        )

    with get_conn(db_path) as conn:
        eff_profile = profile
        if eff_profile is None:
            prow = conn.execute(
                "SELECT * FROM user_profiles WHERE session_id = ?", (session_id,)
            ).fetchone()
            eff_profile = (
                UserProfile(
                    city=prow["city"],
                    diet=prow["diet"],
                    allergens=normalize_allergens(parse_json_list(prow["allergens_json"])),
                    budget=prow["budget"],
                )
                if prow
                else UserProfile(city="Bengaluru", diet="veg", allergens=[])
            )

        cart = _build_cart_out(conn, session_id, profile=eff_profile)
        if not cart.items:
            raise ValueError("Cart is empty. Nothing to order.")
        if cart.has_closed_restaurant:
            raise ValueError("Order blocked: restaurant is closed and cannot accept orders.")
        if cart.has_mixed_restaurants:
            raise ValueError("Order blocked: keep items from a single restaurant per order.")
        if cart.has_constraint_violations:
            raise ValueError(
                "Order blocked due to dietary/allergen constraint violations: "
                + "; ".join(cart.violations_summary)
            )

        snap = _snapshot_hash(cart, eff_profile)
        requires_second = cart.total_inr > settings.high_value_threshold_inr

        if not confirmation_token:
            return OrderActionResponse(
                status="awaiting_confirmation",
                message="Confirmation token is required. Preview checkout and confirm before placing the order.",
                requires_second_confirmation=requires_second,
                total_inr=cart.total_inr,
            )

        tok_row = conn.execute(
            "SELECT * FROM confirmation_tokens WHERE token = ? AND session_id = ? AND step = 1",
            (confirmation_token, session_id),
        ).fetchone()
        if not tok_row:
            raise ValueError("Invalid confirmation token. Please preview checkout again.")
        if tok_row["used"] and not (requires_second and second_confirmed and second_confirmation_token):
            raise ValueError("Confirmation token has already been used. Please preview checkout again.")
        if datetime.fromisoformat(tok_row["expires_at"]) < _now():
            raise ValueError("Confirmation token expired. Please preview checkout again.")
        if tok_row["snapshot_hash"] != snap:
            raise ValueError(
                "Cart or dietary profile changed after confirmation preview. Please re-confirm."
            )

        if requires_second:
            if not second_confirmed or not second_confirmation_token:
                step2_tok = f"CFM2-{secrets.token_urlsafe(16)}"
                now = _now()
                conn.execute(
                    """
                    INSERT INTO confirmation_tokens (
                        token, cart_id, session_id, step, snapshot_hash, total_inr,
                        requires_second_confirmation, created_at, expires_at, used
                    ) VALUES (?, ?, ?, 2, ?, ?, 1, ?, ?, 0)
                    """,
                    (
                        step2_tok,
                        cart.cart_id,
                        session_id,
                        snap,
                        cart.total_inr,
                        now.isoformat(),
                        (now + timedelta(minutes=15)).isoformat(),
                    ),
                )
                return OrderActionResponse(
                    status="awaiting_second_confirmation",
                    message=(
                        f"This order totals ₹{cart.total_inr}, which is above ₹{settings.high_value_threshold_inr}. "
                        "Please confirm a second time to finalize your order."
                    ),
                    second_confirmation_token=step2_tok,
                    requires_second_confirmation=True,
                    total_inr=cart.total_inr,
                )

            tok2_row = conn.execute(
                "SELECT * FROM confirmation_tokens WHERE token = ? AND session_id = ? AND step = 2",
                (second_confirmation_token, session_id),
            ).fetchone()
            if not tok2_row:
                raise ValueError("Invalid second confirmation token.")
            if tok2_row["used"]:
                raise ValueError("Second confirmation token has already been used.")
            if datetime.fromisoformat(tok2_row["expires_at"]) < _now():
                raise ValueError("Second confirmation token expired. Please restart confirmation.")
            if tok2_row["snapshot_hash"] != snap:
                raise ValueError("Cart or profile changed since first confirmation. Please restart.")
            conn.execute(
                "UPDATE confirmation_tokens SET used = 1 WHERE token = ?",
                (second_confirmation_token,),
            )

        conn.execute(
            "UPDATE confirmation_tokens SET used = 1 WHERE token = ?",
            (confirmation_token,),
        )

        order_id = f"ORD-{_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        now_iso = _now_iso()
        first = cart.items[0]
        conn.execute(
            """
            INSERT INTO orders (
                id, session_id, restaurant_id, restaurant_name, city, status,
                items_subtotal, delivery_fee, total_inr, max_prep_minutes,
                delivery_eta_available, delivery_eta_note, confirmed_at,
                second_confirmed, profile_snapshot_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                session_id,
                first.restaurant_id,
                first.restaurant_name,
                first.restaurant_city,
                "confirmed_demo",
                cart.items_subtotal,
                cart.delivery_fee,
                cart.total_inr,
                cart.max_prep_minutes,
                0,
                ETA_UNAVAILABLE_NOTE,
                now_iso,
                1 if (requires_second and second_confirmed) else 0,
                json.dumps(eff_profile.model_dump()),
                now_iso,
            ),
        )

        order_items: list[OrderItemOut] = []
        for item in cart.items:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, dish_id, dish_name, veg_type, jain_friendly,
                    allergens_json, unit_price, quantity, line_total, prep_minutes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item.dish_id,
                    item.dish_name,
                    item.veg_type,
                    1 if item.jain_friendly else 0,
                    json.dumps(item.allergens),
                    item.unit_price,
                    item.quantity,
                    item.line_total,
                    item.prep_minutes,
                ),
            )
            order_items.append(
                OrderItemOut(
                    dish_id=item.dish_id,
                    dish_name=item.dish_name,
                    veg_type=item.veg_type,
                    jain_friendly=item.jain_friendly,
                    allergens=item.allergens,
                    unit_price=item.unit_price,
                    quantity=item.quantity,
                    line_total=item.line_total,
                    prep_minutes=item.prep_minutes,
                )
            )

        conn.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart.cart_id,))
        conn.execute("UPDATE carts SET updated_at = ? WHERE id = ?", (now_iso, cart.cart_id))

        order = OrderOut(
            id=order_id,
            session_id=session_id,
            restaurant_id=first.restaurant_id,
            restaurant_name=first.restaurant_name,
            city=first.restaurant_city,
            status="confirmed_demo",
            items=order_items,
            items_subtotal=cart.items_subtotal,
            delivery_fee=cart.delivery_fee,
            total_inr=cart.total_inr,
            max_prep_minutes=cart.max_prep_minutes,
            delivery_eta_available=False,
            delivery_eta_note=ETA_UNAVAILABLE_NOTE,
            confirmed_at=now_iso,
            second_confirmed=bool(requires_second and second_confirmed),
            created_at=now_iso,
        )
        return OrderActionResponse(
            status="created",
            message=(
                f"Demo order {order_id} confirmed for ₹{order.total_inr} from {order.restaurant_name}. "
                "No real payment or live delivery dispatch occurred."
            ),
            order=order,
            requires_second_confirmation=False,
            total_inr=order.total_inr,
        )


def _row_to_order(conn, row) -> OrderOut:
    item_rows = conn.execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC", (row["id"],)
    ).fetchall()
    return OrderOut(
        id=row["id"],
        session_id=row["session_id"],
        restaurant_id=row["restaurant_id"],
        restaurant_name=row["restaurant_name"],
        city=row["city"],
        status=row["status"],
        items=[
            OrderItemOut(
                dish_id=ir["dish_id"],
                dish_name=ir["dish_name"],
                veg_type=ir["veg_type"],
                jain_friendly=bool(ir["jain_friendly"]),
                allergens=parse_json_list(ir["allergens_json"]),
                unit_price=int(ir["unit_price"]),
                quantity=int(ir["quantity"]),
                line_total=int(ir["line_total"]),
                prep_minutes=int(ir["prep_minutes"]),
            )
            for ir in item_rows
        ],
        items_subtotal=int(row["items_subtotal"]),
        delivery_fee=int(row["delivery_fee"]),
        total_inr=int(row["total_inr"]),
        max_prep_minutes=int(row["max_prep_minutes"]),
        delivery_eta_available=bool(row["delivery_eta_available"]),
        delivery_eta_note=row["delivery_eta_note"],
        confirmed_at=row["confirmed_at"],
        second_confirmed=bool(row["second_confirmed"]),
        created_at=row["created_at"],
    )


def get_order(order_id: str, db_path: Path | None = None) -> OrderOut | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE UPPER(id) = UPPER(?)", (order_id.strip(),)
        ).fetchone()
        return _row_to_order(conn, row) if row else None


def list_orders(
    session_id: str | None = None, db_path: Path | None = None
) -> list[OrderOut]:
    with get_conn(db_path) as conn:
        if session_id:
            rows = conn.execute(
                "SELECT * FROM orders WHERE session_id = ? ORDER BY created_at DESC",
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM orders ORDER BY created_at DESC LIMIT 50"
            ).fetchall()
        return [_row_to_order(conn, r) for r in rows]
