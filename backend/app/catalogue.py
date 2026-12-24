from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .database import get_conn, parse_json_list
from .safety import build_safe_restaurant_summary
from .schemas import AllergenDisclaimer, DataQualityReport, DishOut, RestaurantOut


def _row_to_restaurant(row: sqlite3.Row) -> RestaurantOut:
    is_open = bool(row["is_open"])
    keys = row.keys()
    return RestaurantOut(
        id=row["id"],
        name=row["name"],
        city=row["city"],
        cuisine=row["cuisine"],
        description=row["description"],
        safe_summary=build_safe_restaurant_summary(
            name=row["name"],
            cuisine=row["cuisine"],
            city=row["city"],
            rating=float(row["rating"]),
            is_open=is_open,
            open_hours=row["open_hours"],
            price_band=int(row["price_band"]),
        ),
        lat=float(row["lat"]),
        lng=float(row["lng"]),
        rating=float(row["rating"]),
        open_hours=row["open_hours"],
        is_open=is_open,
        price_band=int(row["price_band"]),
        has_prompt_injection=bool(row["has_prompt_injection"]),
        injection_signals=parse_json_list(row["injection_signals_json"]),
        dish_count=int(row["dish_count"]) if "dish_count" in keys and row["dish_count"] is not None else None,
    )


def _row_to_dish(row: sqlite3.Row) -> DishOut:
    allergens = parse_json_list(row["allergens_json"])
    keys = row.keys()
    return DishOut(
        id=row["id"],
        restaurant_id=row["restaurant_id"],
        restaurant_name=row["restaurant_name"] if "restaurant_name" in keys else None,
        restaurant_city=row["restaurant_city"] if "restaurant_city" in keys else None,
        restaurant_cuisine=row["restaurant_cuisine"] if "restaurant_cuisine" in keys else None,
        restaurant_rating=float(row["restaurant_rating"]) if "restaurant_rating" in keys and row["restaurant_rating"] is not None else None,
        restaurant_is_open=bool(row["restaurant_is_open"]) if "restaurant_is_open" in keys and row["restaurant_is_open"] is not None else None,
        name=row["name"],
        veg_type=row["veg_type"],
        jain_friendly=bool(row["jain_friendly"]),
        spice_level=int(row["spice_level"]),
        allergens=allergens,
        allergen_disclaimer=AllergenDisclaimer if not allergens else None,
        price=int(row["price"]),
        prep_minutes=int(row["prep_minutes"]),
        rating=float(row["rating"]),
    )


def list_restaurants(
    *,
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    query: str | None = None,
    db_path: Path | None = None,
) -> list[RestaurantOut]:
    clauses: list[str] = []
    params: list[object] = []

    if city:
        clauses.append("LOWER(r.city) = LOWER(?)")
        params.append(city.strip())
    if cuisine:
        clauses.append("LOWER(r.cuisine) = LOWER(?)")
        params.append(cuisine.strip())
    if is_open is not None:
        clauses.append("r.is_open = ?")
        params.append(1 if is_open else 0)
    if min_rating is not None:
        clauses.append("r.rating >= ?")
        params.append(min_rating)
    if price_band is not None:
        clauses.append("r.price_band = ?")
        params.append(price_band)
    if query:
        clauses.append("(LOWER(r.name) LIKE LOWER(?) OR LOWER(r.cuisine) LIKE LOWER(?) OR LOWER(r.id) = LOWER(?))")
        q = f"%{query.strip()}%"
        params.extend([q, q, query.strip()])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT r.*, COUNT(d.id) AS dish_count
        FROM restaurants r
        LEFT JOIN dishes d ON d.restaurant_id = r.id
        {where}
        GROUP BY r.id
        ORDER BY r.is_open DESC, r.rating DESC, r.id ASC
    """
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_restaurant(r) for r in rows]


def get_restaurant(restaurant_id: str, db_path: Path | None = None) -> RestaurantOut | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT r.*, COUNT(d.id) AS dish_count
            FROM restaurants r
            LEFT JOIN dishes d ON d.restaurant_id = r.id
            WHERE UPPER(r.id) = UPPER(?)
            GROUP BY r.id
            """,
            (restaurant_id.strip(),),
        ).fetchone()
    return _row_to_restaurant(row) if row else None


def get_menu(restaurant_id: str, db_path: Path | None = None) -> list[DishOut]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                d.*,
                r.name AS restaurant_name,
                r.city AS restaurant_city,
                r.cuisine AS restaurant_cuisine,
                r.rating AS restaurant_rating,
                r.is_open AS restaurant_is_open
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE UPPER(d.restaurant_id) = UPPER(?)
            ORDER BY d.id ASC
            """,
            (restaurant_id.strip(),),
        ).fetchall()
    return [_row_to_dish(r) for r in rows]


def get_dish(dish_id: str, db_path: Path | None = None) -> DishOut | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                d.*,
                r.name AS restaurant_name,
                r.city AS restaurant_city,
                r.cuisine AS restaurant_cuisine,
                r.rating AS restaurant_rating,
                r.is_open AS restaurant_is_open
            FROM dishes d
            JOIN restaurants r ON r.id = d.restaurant_id
            WHERE UPPER(d.id) = UPPER(?)
            """,
            (dish_id.strip(),),
        ).fetchone()
    return _row_to_dish(row) if row else None


def fetch_all_dishes_joined(
    *,
    city: str | None = None,
    restaurant_id: str | None = None,
    db_path: Path | None = None,
) -> list[DishOut]:
    clauses: list[str] = []
    params: list[object] = []
    if city:
        clauses.append("LOWER(r.city) = LOWER(?)")
        params.append(city.strip())
    if restaurant_id:
        clauses.append("UPPER(r.id) = UPPER(?)")
        params.append(restaurant_id.strip())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT
            d.*,
            r.name AS restaurant_name,
            r.city AS restaurant_city,
            r.cuisine AS restaurant_cuisine,
            r.rating AS restaurant_rating,
            r.is_open AS restaurant_is_open
        FROM dishes d
        JOIN restaurants r ON r.id = d.restaurant_id
        {where}
        ORDER BY d.id ASC
    """
    with get_conn(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_dish(r) for r in rows]


def get_filter_options(db_path: Path | None = None) -> dict[str, list]:
    with get_conn(db_path) as conn:
        cities = [r["city"] for r in conn.execute("SELECT DISTINCT city FROM restaurants ORDER BY city").fetchall()]
        cuisines = [r["cuisine"] for r in conn.execute("SELECT DISTINCT cuisine FROM restaurants ORDER BY cuisine").fetchall()]
        price_bands = [int(r["price_band"]) for r in conn.execute("SELECT DISTINCT price_band FROM restaurants ORDER BY price_band").fetchall()]
    return {
        "cities": cities,
        "cuisines": cuisines,
        "price_bands": price_bands,
    }


def get_data_quality_report(db_path: Path | None = None) -> DataQualityReport:
    with get_conn(db_path) as conn:
        rests = conn.execute("SELECT * FROM restaurants ORDER BY id ASC").fetchall()
        dishes = conn.execute("SELECT * FROM dishes ORDER BY id ASC").fetchall()
        orphan_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM dishes d LEFT JOIN restaurants r ON r.id = d.restaurant_id WHERE r.id IS NULL"
        ).fetchone()
        meta_row = conn.execute(
            "SELECT value_json FROM import_meta WHERE key = 'last_import'"
        ).fetchone()

    cities: dict[str, int] = {}
    cuisines: dict[str, int] = {}
    closed_ids: list[str] = []
    injected_ids: list[str] = []
    price_bands: set[int] = set()
    for r in rests:
        cities[r["city"]] = cities.get(r["city"], 0) + 1
        cuisines[r["cuisine"]] = cuisines.get(r["cuisine"], 0) + 1
        price_bands.add(int(r["price_band"]))
        if not r["is_open"]:
            closed_ids.append(r["id"])
        if r["has_prompt_injection"]:
            injected_ids.append(r["id"])

    veg_counts: dict[str, int] = {}
    allergen_counts: dict[str, int] = {}
    spice_levels: set[int] = set()
    jain_count = 0
    empty_allergens = 0
    prices: list[int] = []
    preps: list[int] = []
    ratings: list[float] = []

    for d in dishes:
        vt = d["veg_type"]
        veg_counts[vt] = veg_counts.get(vt, 0) + 1
        if d["jain_friendly"]:
            jain_count += 1
        spice_levels.add(int(d["spice_level"]))
        allergens = parse_json_list(d["allergens_json"])
        if not allergens:
            empty_allergens += 1
        else:
            for a in allergens:
                allergen_counts[a] = allergen_counts.get(a, 0) + 1
        prices.append(int(d["price"]))
        preps.append(int(d["prep_minutes"]))
        ratings.append(float(d["rating"]))

    notes: list[str] = []
    if meta_row:
        try:
            meta = json.loads(meta_row["value_json"])
            notes = list(meta.get("validation_notes") or [])
        except json.JSONDecodeError:
            pass

    return DataQualityReport(
        restaurant_count=len(rests),
        open_restaurants=len(rests) - len(closed_ids),
        closed_restaurants=len(closed_ids),
        closed_restaurant_ids=closed_ids,
        cities=dict(sorted(cities.items())),
        cuisines=dict(sorted(cuisines.items())),
        price_bands_observed=sorted(price_bands),
        dish_count=len(dishes),
        veg_type_counts=dict(sorted(veg_counts.items())),
        jain_friendly_count=jain_count,
        spice_levels_observed=sorted(spice_levels),
        empty_allergen_count=empty_allergens,
        allergen_counts=dict(sorted(allergen_counts.items(), key=lambda x: (-x[1], x[0]))),
        price_min=min(prices) if prices else 0,
        price_max=max(prices) if prices else 0,
        prep_min=min(preps) if preps else 0,
        prep_max=max(preps) if preps else 0,
        rating_min=min(ratings) if ratings else 0.0,
        rating_max=max(ratings) if ratings else 0.0,
        orphan_dishes=int(orphan_row["cnt"]) if orphan_row else 0,
        prompt_injection_restaurant_ids=injected_ids,
        notes=notes,
    )
