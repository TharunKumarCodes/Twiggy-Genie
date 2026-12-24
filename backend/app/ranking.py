from __future__ import annotations

import re

from .config import RankingWeights, settings
from .schemas import ScoreBreakdown

TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str | None) -> set[str]:
    if not text:
        return set()
    return {t for t in TOKEN_RE.findall(text.lower()) if len(t) > 1}


def compute_relevance_score(
    dish_name: str,
    cuisine: str,
    dish_query: str | None,
    cuisine_query: str | None,
    category_query: str | None,
) -> float:
    score = 0.0
    signals = 0

    name_low = dish_name.lower()
    cuisine_low = cuisine.lower()
    name_tokens = _tokenize(dish_name)

    if dish_query:
        signals += 1
        dq = dish_query.lower().strip()
        dq_tokens = _tokenize(dq)
        if dq in name_low:
            score += 1.0
        elif dq_tokens:
            overlap = len(dq_tokens & name_tokens) / len(dq_tokens)
            score += overlap * 0.9

    if cuisine_query:
        signals += 1
        cq = cuisine_query.lower().strip()
        if cq == cuisine_low or cq in cuisine_low:
            score += 1.0
        elif cq in name_low:
            score += 0.7

    if category_query == "dessert":
        signals += 1
        if cuisine_low == "desserts":
            score += 1.0
        elif any(k in name_low for k in ("jamun", "rasmalai", "brownie", "custard", "chikki")):
            score += 0.9
    elif category_query == "light":
        signals += 1
        if cuisine_low in ("healthy", "south indian"):
            score += 0.9
        elif any(k in name_low for k in ("salad", "khichdi", "idli", "upma", "sprouts", "quinoa")):
            score += 0.95

    if signals == 0:
        return 0.65
    return min(1.0, score / signals)


def compute_budget_fit(
    estimated_total: int,
    max_budget: int | None,
    min_price: int = 92,
    max_price: int = 706,
) -> float:
    if max_budget and max_budget > 0:
        if estimated_total > max_budget:
            return 0.0
        # Reward good value comfortably within budget (slight preference for middle-high value without exceeding)
        ratio = estimated_total / max_budget
        if 0.4 <= ratio <= 0.95:
            return 1.0
        return max(0.5, 1.0 - abs(ratio - 0.75))
    # Without budget cap, normalize relative to dataset price band
    span = max(1, max_price - min_price)
    return max(0.0, min(1.0, 1.0 - ((estimated_total - min_price) / span)))


def compute_spice_fit(
    spice_level: int,
    spice_preference: str | None,
) -> float:
    if not spice_preference or spice_preference == "any":
        return 0.7
    pref = spice_preference.lower()
    if pref == "spicy":
        if spice_level >= 4:
            return 1.0
        if spice_level == 3:
            return 0.65
        return 0.2
    if pref == "medium":
        if spice_level in (2, 3):
            return 1.0
        if spice_level in (1, 4):
            return 0.6
        return 0.2
    if pref == "mild":
        if spice_level <= 1:
            return 1.0
        if spice_level == 2:
            return 0.65
        return 0.15
    return 0.7


def score_dish(
    *,
    dish_name: str,
    cuisine: str,
    dish_rating: float,
    restaurant_rating: float,
    estimated_total: int,
    spice_level: int,
    dish_query: str | None = None,
    cuisine_query: str | None = None,
    category_query: str | None = None,
    max_budget: int | None = None,
    spice_preference: str | None = None,
    weights: RankingWeights | None = None,
) -> ScoreBreakdown:
    w = (weights or settings.weights).normalized()
    rel = compute_relevance_score(
        dish_name=dish_name,
        cuisine=cuisine,
        dish_query=dish_query,
        cuisine_query=cuisine_query,
        category_query=category_query,
    )
    dr = max(0.0, min(1.0, dish_rating / 5.0))
    rr = max(0.0, min(1.0, restaurant_rating / 5.0))
    bf = compute_budget_fit(estimated_total=estimated_total, max_budget=max_budget)
    sf = compute_spice_fit(spice_level=spice_level, spice_preference=spice_preference)

    total = (
        w["relevance"] * rel
        + w["dish_rating"] * dr
        + w["restaurant_rating"] * rr
        + w["budget_fit"] * bf
        + w["spice_fit"] * sf
    )
    return ScoreBreakdown(
        total_score=round(total, 4),
        relevance=round(rel, 4),
        dish_rating=round(dr, 4),
        restaurant_rating=round(rr, 4),
        budget_fit=round(bf, 4),
        spice_fit=round(sf, 4),
        weights={k: round(v, 4) for k, v in w.items()},
    )
