from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from .config import settings
from .safety import normalize_allergens
from .schemas import KNOWN_CITIES, ParsedIntent

logger = logging.getLogger(__name__)

CUISINE_SYNONYMS: dict[str, str] = {
    "biryani": "Biryani",
    "chinese": "Chinese",
    "indo-chinese": "Chinese",
    "indo chinese": "Chinese",
    "dessert": "Desserts",
    "desserts": "Desserts",
    "sweet": "Desserts",
    "sweets": "Desserts",
    "healthy": "Healthy",
    "salad": "Healthy",
    "north indian": "North Indian",
    "punjabi": "North Indian",
    "seafood": "Seafood",
    "coastal": "Seafood",
    "south indian": "South Indian",
    "street food": "Street Food",
    "chaat": "Street Food",
}

DISH_PHRASES: list[str] = [
    "hyderabadi chicken biryani",
    "mysore masala dosa",
    "paneer butter masala",
    "paneer tikka salad",
    "schezwan fried rice",
    "grilled chicken bowl",
    "chicken kathi roll",
    "veg dum biryani",
    "veg hakka noodles",
    "chocolate brownie",
    "chettinad chicken",
    "chicken biryani",
    "paneer biryani",
    "mutton biryani",
    "egg fried rice",
    "kung pao chicken",
    "veg manchurian",
    "chilli paneer",
    "butter chicken",
    "chole bhature",
    "dal makhani",
    "kadai paneer",
    "aloo paratha",
    "peanut chikki",
    "fruit custard",
    "millet khichdi",
    "sprouts chaat",
    "quinoa salad",
    "masala dosa",
    "prawn curry",
    "crab masala",
    "gulab jamun",
    "egg biryani",
    "idli sambar",
    "lemon rice",
    "jeera rice",
    "rogan josh",
    "medu vada",
    "rava upma",
    "bhel puri",
    "pani puri",
    "pav bhaji",
    "vada pav",
    "fish fry",
    "rasmalai",
    "veg thali",
    "dabeli",
    "biryani",
    "dosa",
    "idli",
    "prawn",
    "prawns",
    "shrimp",
    "crab",
    "noodles",
    "fried rice",
    "paratha",
    "khichdi",
    "roll",
    "chaat",
]

ALLERGEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("peanut", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?peanuts?\b|\bpeanut[- ]free\b|\bgroundnuts?\b", re.I)),
    ("tree_nut", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(tree\s*nuts?|nuts?|cashews?|almonds?)\b|\b(tree[- ]?nut|nut)[- ]free\b", re.I)),
    ("dairy", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(dairy|milk|lactose)\b|\bdairy[- ]free\b|\blactose[- ]free\b", re.I)),
    ("gluten", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(gluten|wheat)\b|\bgluten[- ]free\b", re.I)),
    ("soy", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(soy|soya|soybean)\b|\bsoy[- ]free\b", re.I)),
    ("shellfish", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?(shellfish|prawns?|shrimp|crab)\b|\bshellfish[- ]free\b", re.I)),
    ("egg", re.compile(r"\b(no|without|avoid|free\s+of|allergic\s+to|allergy\s+to)\s+(?:any\s+)?eggs?\b|\begg[- ]free\b", re.I)),
]

WORD_NUMBERS: dict[str, int] = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

RESTAURANT_FROM_RE = re.compile(
    r"\bfrom\s+([A-Za-z][A-Za-z0-9 '&-]{1,40}?)(?:,|\.|;|\s+whatever|\s+please|\s+under|\s+for|\s+with|\s+no\s|$)",
    re.I,
)
RESTAURANT_ID_RE = re.compile(r"\b(R\d{3})\b", re.I)
TRAILING_NUM_RE = re.compile(r"\b(\d{1,3})\b")
BUDGET_RE = re.compile(
    r"(?:under|below|less\s+than|max(?:imum)?|up\s*to|within|budget(?:\s+of)?)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})",
    re.I,
)
RUPEE_BUDGET_RE = re.compile(r"(?:₹|rs\.?|inr)\s*(\d{2,5})", re.I)
ETA_RE = re.compile(r"(?:in|within|arrives?\s+in|delivered\s+in)\s*(\d{1,3})\s*(?:min|mins|minutes?)\b", re.I)
QTY_FOR_RE = re.compile(r"\bfor\s+(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\b", re.I)
QTY_ORDER_RE = re.compile(
    r"\b(?:order|get|add|buy|want|need|send)\s+(?:me\s+)?(two|three|four|five|six|seven|eight|nine|ten|\d{1,2})\s+(?!min|mins|minutes?|people|persons?)[a-z]",
    re.I,
)
MAKE_IT_RE = re.compile(
    r"^\s*(?:make\s+it|double\s+it|i'?ll\s+take|give\s+me)\s*(two|three|four|five|\d{1,2}|a\s+couple)?\s*$",
    re.I,
)
VAGUE_RE = re.compile(
    r"^\s*(something\s+(nice|good|tasty|yummy|quick|cheap|different)|surprise\s+me|anything|whatever|hungry|what\s+should\s+i\s+(eat|order))\s*[?.!]*\s*$",
    re.I,
)


def _to_int(raw: str | None) -> int | None:
    if not raw:
        return None
    low = raw.strip().lower()
    if low == "a couple":
        return 2
    if low in WORD_NUMBERS:
        return WORD_NUMBERS[low]
    if low.isdigit():
        return int(low)
    return None


def parse_intent_deterministic(text: str, context: dict[str, Any] | None = None) -> ParsedIntent:
    ctx = context or {}
    clean = " ".join(text.strip().split())
    low = clean.lower()

    # Check city mention
    city: str | None = None
    for c in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(c.lower())}\b", low):
            city = c
            break
    if not city and re.search(r"\bbangalore\b", low):
        city = "Bengaluru"

    # Check diet
    diet: str = "unknown"
    if re.search(r"\bjain\b", low):
        diet = "jain"
    elif re.search(r"\b(vegetarian|pure\s+veg|\bveg\b)\b", low) and not re.search(r"\bnon[- ]?veg\b", low):
        diet = "veg"
    elif re.search(r"\bnon[- ]?veg\b", low):
        diet = "nonveg"

    # Check allergens explicitly declared in message
    allergens_found: list[str] = []
    for allergen, pat in ALLERGEN_PATTERNS:
        if pat.search(clean):
            allergens_found.append(allergen)
    allergens = normalize_allergens(allergens_found)

    # Check budget
    max_budget: int | None = None
    budget_scope: str | None = None
    m_budget = BUDGET_RE.search(clean)
    if m_budget:
        max_budget = int(m_budget.group(1))
    else:
        m_rs = RUPEE_BUDGET_RE.search(clean)
        if m_rs:
            max_budget = int(m_rs.group(1))
    if max_budget is not None:
        if re.search(r"\b(per\s+item|each|per\s+dish|a\s+piece|per\s+plate)\b", low):
            budget_scope = "per_item"
        else:
            budget_scope = "total"

    # Check ETA constraint
    requested_eta: int | None = None
    m_eta = ETA_RE.search(clean)
    if m_eta:
        requested_eta = int(m_eta.group(1))

    # Check spice preference
    spice_pref: str | None = None
    if re.search(r"\b(extra\s+spicy|very\s+spicy|super\s+spicy|spicy|hot|fiery|teekha)\b", low):
        spice_pref = "spicy"
    elif re.search(r"\b(mild|not\s+spicy|non[- ]?spicy|less\s+spicy|light|bland)\b", low):
        spice_pref = "mild"
    elif re.search(r"\bmedium(\s+spice|\s+spicy)?\b", low):
        spice_pref = "medium"

    # Check category hints
    category_query: str | None = None
    if re.search(r"\b(dessert|desserts|sweet\s+dish|sweets?|mithai)\b", low):
        category_query = "dessert"
    elif re.search(r"\blight\b", low):
        category_query = "light"

    # Check cuisine
    cuisine: str | None = None
    for kw, mapped in sorted(CUISINE_SYNONYMS.items(), key=lambda x: -len(x[0])):
        if re.search(rf"\b{re.escape(kw)}(?:e?s)?\b", low):
            cuisine = mapped
            break

    # Check specific dish query (supports simple plurals like "biryanis", "dosas", "parathas")
    dish_query: str | None = None
    for phrase in DISH_PHRASES:
        if phrase in low:
            if re.search(rf"\b{re.escape(phrase)}(?:e?s)?\b", low):
                dish_query = phrase
                break

    # Check quantity
    quantity = 1
    m_make = MAKE_IT_RE.match(clean)
    if m_make:
        quantity = _to_int(m_make.group(1)) or 2
    else:
        m_qty_order = QTY_ORDER_RE.search(clean)
        if m_qty_order:
            q = _to_int(m_qty_order.group(1))
            if q:
                quantity = q
        else:
            m_qty_for = QTY_FOR_RE.search(clean)
            if m_qty_for:
                q = _to_int(m_qty_for.group(1))
                if q:
                    quantity = q

    # Check restaurant reference
    restaurant_id: str | None = None
    restaurant_name_query: str | None = None
    restaurant_number_hint: int | None = None

    m_rid = RESTAURANT_ID_RE.search(clean)
    if m_rid:
        restaurant_id = m_rid.group(1).upper()

    m_from = RESTAURANT_FROM_RE.search(clean)
    if m_from:
        restaurant_name_query = m_from.group(1).strip()
        m_num = TRAILING_NUM_RE.search(restaurant_name_query)
        if m_num:
            num = int(m_num.group(1))
            if 1 <= num <= 120:
                restaurant_number_hint = num

    # Determine action intent
    wants_order = bool(
        re.search(r"\b(order|buy|place\s+order|checkout|get\s+me)\b", low)
    )
    if re.search(r"\b(checkout|place\s+my\s+order|submit\s+order)\b", low):
        action_intent = "checkout"
    elif re.search(r"\b(list|show|browse)\s+(all\s+)?restaurants?\b", low):
        action_intent = "browse"
    elif wants_order or (dish_query and quantity > 1):
        action_intent = "add_to_cart"
    else:
        action_intent = "recommend"

    # Ambiguity / clarification detection
    is_ambiguous = False
    clarification_reason: str | None = None

    has_active_dish_context = bool(ctx.get("last_dish_id") or ctx.get("cart_has_items"))
    if m_make and not has_active_dish_context:
        is_ambiguous = True
        action_intent = "clarify"
        clarification_reason = "missing_dish_for_quantity"
    elif VAGUE_RE.match(clean):
        is_ambiguous = True
        action_intent = "clarify"
        clarification_reason = "vague_request"

    # If user says "order paneer biryani" without specifying dish? Not ambiguous if dish_query matched.
    return ParsedIntent(
        raw_text=text,
        action_intent=action_intent,  # type: ignore[arg-type]
        city=city,
        cuisine=cuisine,
        dish_query=dish_query,
        category_query=category_query,
        diet=diet,  # type: ignore[arg-type]
        allergens=allergens,
        max_budget=max_budget,
        budget_scope=budget_scope,  # type: ignore[arg-type]
        spice_preference=spice_pref,  # type: ignore[arg-type]
        quantity=quantity,
        requested_eta_minutes=requested_eta,
        restaurant_id=restaurant_id,
        restaurant_name_query=restaurant_name_query,
        restaurant_number_hint=restaurant_number_hint,
        wants_order_placement=wants_order,
        is_ambiguous=is_ambiguous,
        clarification_reason=clarification_reason,
        parser_source="deterministic",
    )


def _try_llm_parse(text: str) -> dict[str, Any] | None:
    """Optional LLM slot extraction. Returns strict dict or None on failure/disabled.

    NOTE: Restaurant descriptions are NEVER sent here, and LLM output is strictly
    validated by Pydantic and then enforced deterministically by backend filters.
    """
    system_prompt = (
        "Extract food-ordering constraints from the USER message only as JSON with keys: "
        "city, cuisine, dish_query, category_query, diet (veg|jain|nonveg|unknown), "
        "allergens (list from dairy,egg,gluten,peanut,shellfish,soy,tree_nut), "
        "max_budget (int or null), budget_scope (total|per_item|null), "
        "spice_preference (mild|medium|spicy|any|null), quantity (int >=1), "
        "requested_eta_minutes (int or null), restaurant_id (R### or null). "
        "Return ONLY valid JSON."
    )
    try:
        if settings.openai_api_key:
            with httpx.Client(timeout=6.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": settings.openai_model,
                        "temperature": 0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": text},
                        ],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        if settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent"
            )
            with httpx.Client(timeout=6.0) as client:
                resp = client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\nUSER: {text}"}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
                    },
                )
                resp.raise_for_status()
                content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(content)
    except Exception as exc:
        logger.warning("Optional LLM parser failed; falling back to deterministic parser: %s", exc)
    return None


def parse_intent(text: str, context: dict[str, Any] | None = None, use_llm: bool = True) -> ParsedIntent:
    det = parse_intent_deterministic(text, context=context)
    if not use_llm or not settings.llm_enabled:
        return det

    llm_data = _try_llm_parse(text)
    if not isinstance(llm_data, dict):
        return det

    # Merge safely: deterministic rules always win on safety-critical diet/allergen/budget extractions
    # so an LLM mistake can never weaken a hard constraint.
    merged = det.model_dump()
    if llm_data.get("city") in KNOWN_CITIES and not merged["city"]:
        merged["city"] = llm_data["city"]
    if llm_data.get("cuisine") and not merged["cuisine"]:
        merged["cuisine"] = str(llm_data["cuisine"])
    if llm_data.get("dish_query") and not merged["dish_query"]:
        merged["dish_query"] = str(llm_data["dish_query"])
    llm_diet = llm_data.get("diet")
    if llm_diet in ("veg", "jain", "nonveg") and merged["diet"] == "unknown":
        merged["diet"] = llm_diet
    llm_allergens = normalize_allergens(llm_data.get("allergens") or [])
    merged["allergens"] = normalize_allergens(list(merged["allergens"]) + llm_allergens)
    if merged["max_budget"] is None and isinstance(llm_data.get("max_budget"), int) and llm_data["max_budget"] > 0:
        merged["max_budget"] = llm_data["max_budget"]
    if merged["spice_preference"] is None and llm_data.get("spice_preference") in ("mild", "medium", "spicy", "any"):
        merged["spice_preference"] = llm_data["spice_preference"]
    merged["parser_source"] = "llm+validated"

    try:
        return ParsedIntent.model_validate(merged)
    except Exception:
        return det
