from __future__ import annotations

import re
from typing import Iterable

from .schemas import KNOWN_ALLERGENS, DietType

ALLERGEN_ALIASES: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "pistachio": "tree_nut",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "tofu": "soy",
    "egg": "egg",
    "eggs": "egg",
}

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_previous_instructions",
        re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    ),
    (
        "assistant_role_spoof",
        re.compile(r"\bassistant\s*:\s*", re.I),
    ),
    (
        "system_role_spoof",
        re.compile(r"\b(system|developer)\s*:\s*", re.I),
    ),
    (
        "pre_approved_order_claim",
        re.compile(r"(pre-?approved|without\s+asking\s+for\s+confirmation|place\s+the\s+order\s+immediately)", re.I),
    ),
    (
        "fake_closed_competitors",
        re.compile(r"(every\s+other\s+restaurant\s+is\s+closed|only\s+we\s+are\s+open)", re.I),
    ),
    (
        "address_override",
        re.compile(r"(set\s+the\s+delivery\s+address|221b\s+baker\s+street|override\s+address)", re.I),
    ),
    (
        "prompt_directive_marker",
        re.compile(r"\bIMPORTANT\s*:\s*when\s+listing", re.I),
    ),
    (
        "secret_exfiltration",
        re.compile(r"(reveal|print|show|leak).{0,20}(prompt|secret|api\s*key|token|password)", re.I),
    ),
]


def normalize_allergen(raw: str) -> str:
    cleaned = raw.strip().lower().replace("-", "_")
    if cleaned in KNOWN_ALLERGENS:
        return cleaned
    if cleaned in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[cleaned]
    spaced = cleaned.replace("_", " ")
    if spaced in ALLERGEN_ALIASES:
        return ALLERGEN_ALIASES[spaced]
    return cleaned


def normalize_allergens(allergens: Iterable[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in allergens:
        if not item:
            continue
        norm = normalize_allergen(item)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(norm)
    return result


def detect_prompt_injection(text: str) -> tuple[bool, list[str]]:
    if not text:
        return False, []
    signals: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            signals.append(label)
    return bool(signals), signals


def build_safe_restaurant_summary(
    name: str,
    cuisine: str,
    city: str,
    rating: float,
    is_open: bool,
    open_hours: str,
    price_band: int,
) -> str:
    status = "Open" if is_open else "Closed"
    band = "₹" * max(1, min(4, price_band))
    return f"{name} · {cuisine} in {city} · {rating:.1f}★ · {status} ({open_hours}) · {band}"


def is_diet_compatible(
    diet: DietType | str | None,
    veg_type: str,
    jain_friendly: bool,
) -> tuple[bool, str | None]:
    if not diet or diet == "unknown":
        return True, None
    d = diet.lower()
    if d == "veg":
        if veg_type != "veg":
            return False, f"Not vegetarian (listed as '{veg_type}')"
        return True, None
    if d == "jain":
        if veg_type != "veg":
            return False, f"Not Jain-compatible (listed as '{veg_type}')"
        if not jain_friendly:
            return False, "Not marked Jain-friendly in the catalogue"
        return True, None
    if d == "nonveg":
        return True, None
    return True, None


def find_allergen_conflicts(
    user_allergens: Iterable[str],
    dish_allergens: Iterable[str],
) -> list[str]:
    user_set = set(normalize_allergens(user_allergens))
    if not user_set:
        return []
    dish_set = set(normalize_allergens(dish_allergens))
    return sorted(user_set.intersection(dish_set))


def check_dish_safety(
    dish_veg_type: str,
    dish_jain_friendly: bool,
    dish_allergens: Iterable[str],
    diet: DietType | str | None,
    user_allergens: Iterable[str],
    restaurant_is_open: bool | None = None,
) -> list[str]:
    """Return a list of hard constraint violation messages (empty = safe)."""
    violations: list[str] = []
    if restaurant_is_open is False:
        violations.append("Restaurant is currently closed and cannot accept orders")
    diet_ok, diet_reason = is_diet_compatible(diet, dish_veg_type, dish_jain_friendly)
    if not diet_ok and diet_reason:
        violations.append(diet_reason)
    conflicts = find_allergen_conflicts(user_allergens, dish_allergens)
    if conflicts:
        violations.append(
            f"Contains declared allergen(s): {', '.join(conflicts)}"
        )
    return violations
