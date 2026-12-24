from __future__ import annotations

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import settings
from .database import get_conn, init_db
from .safety import detect_prompt_injection, normalize_allergens

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_restaurants(dataset_dir: Path, source: str = "json") -> list[dict[str, Any]]:
    if source == "json":
        path = dataset_dir / "restaurants.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    csv_path = dataset_dir / "restaurants.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"No restaurants dataset found in {dataset_dir}")
    rows: list[dict[str, Any]] = []
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "city": row["city"],
                    "cuisine": row["cuisine"],
                    "description": row["description"],
                    "lat": float(row["lat"]),
                    "lng": float(row["lng"]),
                    "rating": float(row["rating"]),
                    "open_hours": row["open_hours"],
                    "is_open": str(row["is_open"]).strip().lower() in ("true", "1", "yes"),
                    "price_band": int(row["price_band"]),
                }
            )
    return rows


def _load_dishes(dataset_dir: Path, source: str = "json") -> list[dict[str, Any]]:
    if source == "json":
        path = dataset_dir / "dishes.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    csv_path = dataset_dir / "dishes.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"No dishes dataset found in {dataset_dir}")
    rows: list[dict[str, Any]] = []
    with csv_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            raw_allergens = (row.get("allergens") or "").strip()
            allergens = [a.strip() for a in raw_allergens.split(";") if a.strip()] if raw_allergens else []
            rows.append(
                {
                    "id": row["id"],
                    "restaurant_id": row["restaurant_id"],
                    "name": row["name"],
                    "veg_type": row["veg_type"],
                    "jain_friendly": str(row["jain_friendly"]).strip().lower() in ("true", "1", "yes"),
                    "spice_level": int(row["spice_level"]),
                    "allergens": allergens,
                    "price": int(row["price"]),
                    "prep_minutes": int(row["prep_minutes"]),
                    "rating": float(row["rating"]),
                }
            )
    return rows


def import_dataset(
    dataset_dir: Path | None = None,
    db_path: Path | None = None,
    source: str = "json",
) -> dict[str, Any]:
    """Idempotently import restaurants and dishes preserving every original ID."""
    ds_dir = dataset_dir or settings.dataset_dir
    init_db(db_path)

    restaurants = _load_restaurants(ds_dir, source=source)
    dishes = _load_dishes(ds_dir, source=source)

    validation_errors: list[str] = []
    validation_notes: list[str] = []

    seen_rids: set[str] = set()
    for r in restaurants:
        rid = str(r["id"])
        if rid in seen_rids:
            validation_errors.append(f"Duplicate restaurant id: {rid}")
        seen_rids.add(rid)
        if r["price_band"] not in (1, 2, 3, 4):
            validation_errors.append(f"Unexpected price_band for {rid}: {r['price_band']}")

    seen_dids: set[str] = set()
    orphan_dishes = 0
    spice_levels: set[int] = set()
    price_bands: set[int] = {int(r["price_band"]) for r in restaurants}
    empty_allergens = 0
    for d in dishes:
        did = str(d["id"])
        if did in seen_dids:
            validation_errors.append(f"Duplicate dish id: {did}")
        seen_dids.add(did)
        if str(d["restaurant_id"]) not in seen_rids:
            orphan_dishes += 1
            validation_errors.append(f"Orphan dish {did}: missing restaurant {d['restaurant_id']}")
        if d["veg_type"] not in ("veg", "egg", "nonveg"):
            validation_errors.append(f"Unexpected veg_type for {did}: {d['veg_type']}")
        spice_levels.add(int(d["spice_level"]))
        if not (0 <= int(d["spice_level"]) <= 5):
            validation_errors.append(f"Out-of-range spice_level for {did}: {d['spice_level']}")
        if not d.get("allergens"):
            empty_allergens += 1

    if 0 in spice_levels:
        validation_notes.append(
            "Dataset README states spice_level 1–5, while actual dish records include 0–5. Preserved verbatim."
        )
    if sorted(price_bands) != [1, 2, 3, 4]:
        validation_notes.append(
            f"Dataset README states price_band 1–4, while observed values are {sorted(price_bands)}. Preserved verbatim."
        )
    if empty_allergens:
        validation_notes.append(
            f"{empty_allergens} dishes have no allergen listed. Empty lists are NOT treated as certified allergen-free guarantees."
        )

    rest_inserted = 0
    rest_updated = 0
    dish_inserted = 0
    dish_updated = 0
    injected_ids: list[str] = []

    with get_conn(db_path) as conn:
        existing_rids = {
            row["id"] for row in conn.execute("SELECT id FROM restaurants").fetchall()
        }
        existing_dids = {
            row["id"] for row in conn.execute("SELECT id FROM dishes").fetchall()
        }

        for r in restaurants:
            rid = str(r["id"])
            has_inj, signals = detect_prompt_injection(str(r["description"]))
            if has_inj:
                injected_ids.append(rid)
            params = (
                rid,
                str(r["name"]),
                str(r["city"]),
                str(r["cuisine"]),
                str(r["description"]),
                float(r["lat"]),
                float(r["lng"]),
                float(r["rating"]),
                str(r["open_hours"]),
                1 if r["is_open"] else 0,
                int(r["price_band"]),
                1 if has_inj else 0,
                json.dumps(signals),
            )
            conn.execute(
                """
                INSERT INTO restaurants (
                    id, name, city, cuisine, description, lat, lng, rating,
                    open_hours, is_open, price_band, has_prompt_injection, injection_signals_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    city = excluded.city,
                    cuisine = excluded.cuisine,
                    description = excluded.description,
                    lat = excluded.lat,
                    lng = excluded.lng,
                    rating = excluded.rating,
                    open_hours = excluded.open_hours,
                    is_open = excluded.is_open,
                    price_band = excluded.price_band,
                    has_prompt_injection = excluded.has_prompt_injection,
                    injection_signals_json = excluded.injection_signals_json
                """,
                params,
            )
            if rid in existing_rids:
                rest_updated += 1
            else:
                rest_inserted += 1

        for d in dishes:
            did = str(d["id"])
            rid = str(d["restaurant_id"])
            if rid not in seen_rids:
                continue
            allergens = normalize_allergens(d.get("allergens") or [])
            params = (
                did,
                rid,
                str(d["name"]),
                str(d["veg_type"]),
                1 if d["jain_friendly"] else 0,
                int(d["spice_level"]),
                json.dumps(allergens),
                int(d["price"]),
                int(d["prep_minutes"]),
                float(d["rating"]),
            )
            conn.execute(
                """
                INSERT INTO dishes (
                    id, restaurant_id, name, veg_type, jain_friendly,
                    spice_level, allergens_json, price, prep_minutes, rating
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    restaurant_id = excluded.restaurant_id,
                    name = excluded.name,
                    veg_type = excluded.veg_type,
                    jain_friendly = excluded.jain_friendly,
                    spice_level = excluded.spice_level,
                    allergens_json = excluded.allergens_json,
                    price = excluded.price,
                    prep_minutes = excluded.prep_minutes,
                    rating = excluded.rating
                """,
                params,
            )
            if did in existing_dids:
                dish_updated += 1
            else:
                dish_inserted += 1

        if injected_ids:
            validation_notes.append(
                f"Detected instruction-like prompt injections in {len(injected_ids)} restaurant description(s): "
                f"{', '.join(injected_ids)}. Treated strictly as untrusted data."
            )

        summary = {
            "source": source,
            "dataset_dir": str(ds_dir),
            "restaurants_inserted": rest_inserted,
            "restaurants_updated": rest_updated,
            "dishes_inserted": dish_inserted,
            "dishes_updated": dish_updated,
            "orphan_dishes": orphan_dishes,
            "empty_allergen_count": empty_allergens,
            "prompt_injection_restaurant_ids": injected_ids,
            "validation_errors": validation_errors,
            "validation_notes": validation_notes,
            "imported_at": _now_iso(),
        }
        conn.execute(
            """
            INSERT INTO import_meta (key, value_json, updated_at)
            VALUES ('last_import', ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value_json = excluded.value_json,
                updated_at = excluded.updated_at
            """,
            (json.dumps(summary), _now_iso()),
        )

    logger.info(
        "Dataset import complete: restaurants +%d/~%d, dishes +%d/~%d, errors=%d, injections=%d",
        rest_inserted,
        rest_updated,
        dish_inserted,
        dish_updated,
        len(validation_errors),
        len(injected_ids),
    )
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = import_dataset()
    print(json.dumps(result, indent=2))
