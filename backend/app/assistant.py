from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .cart_service import ETA_UNAVAILABLE_NOTE, get_profile
from .catalogue import fetch_all_dishes_joined, get_restaurant, list_restaurants
from .config import settings
from .nlu import parse_intent
from .ranking import score_dish
from .safety import (
    check_dish_safety,
    find_allergen_conflicts,
    is_diet_compatible,
    normalize_allergens,
)
from .schemas import (
    AllergenDisclaimer,
    AssistantMessageResponse,
    DishOut,
    OrderProposal,
    ParsedIntent,
    RecommendedDish,
    RestaurantOut,
    SafetyBlockInfo,
    UserProfile,
)

# Restrictive hierarchy so message constraints never weaken profile constraints.
_DIET_STRICTNESS = {"unknown": 0, "nonveg": 1, "veg": 2, "jain": 3}

DESSERT_KEYWORDS = ("jamun", "rasmalai", "brownie", "custard", "chikki")
LIGHT_KEYWORDS = ("salad", "khichdi", "idli", "upma", "sprouts", "quinoa", "dosa")


def _merge_profile(base: UserProfile, parsed: ParsedIntent) -> tuple[UserProfile, list[str]]:
    notes: list[str] = []
    city = parsed.city or base.city
    diet = base.diet
    if parsed.diet != "unknown":
        if _DIET_STRICTNESS[parsed.diet] >= _DIET_STRICTNESS[base.diet]:
            diet = parsed.diet
        else:
            notes.append(
                f"Kept stricter profile diet '{base.diet}' instead of loosening to '{parsed.diet}'."
            )
    allergens = normalize_allergens(list(base.allergens) + list(parsed.allergens))
    return (
        UserProfile(
            city=city,
            diet=diet,
            allergens=allergens,
            budget=base.budget,
        ),
        notes,
    )


def _resolve_target_restaurant(
    parsed: ParsedIntent,
    city: str | None,
    db_path: Path | None = None,
) -> tuple[RestaurantOut | None, str | None]:
    """Resolve an explicit restaurant reference preserving IDs and catching number hints."""
    if parsed.restaurant_id:
        r = get_restaurant(parsed.restaurant_id, db_path=db_path)
        if r:
            return r, None
        return None, f"Restaurant ID '{parsed.restaurant_id}' does not exist in the catalogue."

    if parsed.restaurant_name_query:
        candidates = list_restaurants(city=city, db_path=db_path) if city else list_restaurants(db_path=db_path)
        q_low = parsed.restaurant_name_query.lower()
        exact = [r for r in candidates if q_low == r.name.lower()]
        if exact:
            return exact[0], None
        partial = [r for r in candidates if q_low in r.name.lower()]
        if partial:
            return partial[0], None
        if parsed.restaurant_number_hint is not None:
            rid = f"R{parsed.restaurant_number_hint:03d}"
            r = get_restaurant(rid, db_path=db_path)
            if r:
                note = (
                    f"No restaurant named '{parsed.restaurant_name_query}' exists in the catalogue; "
                    f"matched restaurant #{parsed.restaurant_number_hint} ({r.id} — {r.name})."
                )
                return r, note
        return None, f"No restaurant matching '{parsed.restaurant_name_query}' was found."

    return None, None


def _matches_dish_intent(dish: DishOut, parsed: ParsedIntent) -> bool:
    name_low = dish.name.lower()
    cuisine_low = (dish.restaurant_cuisine or "").lower()
    if parsed.dish_query:
        dq = parsed.dish_query.lower()
        if dq in name_low:
            return True
        tokens = [t for t in re.findall(r"[a-z0-9]+", dq) if len(t) > 2]
        if tokens and all(t in name_low for t in tokens):
            return True
        return False
    if parsed.cuisine:
        cq = parsed.cuisine.lower()
        if cq in cuisine_low or cq in name_low:
            return True
        return False
    if parsed.category_query == "dessert":
        return cuisine_low == "desserts" or any(k in name_low for k in DESSERT_KEYWORDS)
    if parsed.category_query == "light":
        return cuisine_low in ("healthy", "south indian") or any(k in name_low for k in LIGHT_KEYWORDS)
    return True


def _build_reasons(
    dish: DishOut,
    profile: UserProfile,
    parsed: ParsedIntent,
    line_total: int,
) -> list[str]:
    reasons: list[str] = []
    if profile.diet == "jain":
        reasons.append("Jain-friendly & vegetarian")
    elif profile.diet == "veg":
        reasons.append("Vegetarian")
    else:
        reasons.append(f"Listed as {dish.veg_type}")

    if profile.allergens:
        reasons.append(f"No listed {', '.join(profile.allergens)} allergen")
    elif dish.allergens:
        reasons.append(f"Listed allergens: {', '.join(dish.allergens)}")
    else:
        reasons.append("No allergen listed in dataset (unverified kitchen)")

    if parsed.max_budget:
        if parsed.quantity > 1:
            reasons.append(f"₹{dish.price} × {parsed.quantity} = ₹{line_total} (within ₹{parsed.max_budget})")
        else:
            reasons.append(f"₹{dish.price} (within ₹{parsed.max_budget} limit)")
    else:
        reasons.append(f"₹{dish.price}/item")

    if parsed.spice_preference == "spicy" and dish.spice_level >= 3:
        reasons.append(f"Spice level {dish.spice_level}/5")
    elif parsed.spice_preference == "mild" and dish.spice_level <= 2:
        reasons.append(f"Mild spice ({dish.spice_level}/5)")

    reasons.append(f"Prep {dish.prep_minutes} min")
    return reasons


def handle_assistant_message(
    *,
    message: str,
    session_id: str = "default",
    profile: UserProfile | None = None,
    context: dict[str, Any] | None = None,
    db_path: Path | None = None,
    use_llm: bool = True,
) -> AssistantMessageResponse:
    base_profile = profile or get_profile(session_id, db_path=db_path)
    parsed = parse_intent(message, context=context, use_llm=use_llm)
    eff_profile, profile_notes = _merge_profile(base_profile, parsed)

    injection_warnings: list[str] = []
    ignores_injection = False

    # 1. Ambiguous / clarification turns
    if parsed.is_ambiguous:
        if parsed.clarification_reason == "missing_dish_for_quantity":
            q = (
                f"When you say 'make it {parsed.quantity}', which dish should I add "
                f"{parsed.quantity} of? Please share the dish name or pick one from a menu."
            )
        else:
            q = (
                f"I'd be happy to help you find something safe in {eff_profile.city or 'your city'}! "
                "Could you share a cuisine or dish preference, your budget, and whether you'd like mild, medium, or spicy?"
            )
        return AssistantMessageResponse(
            reply=q,
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status="clarification_needed",
            asks_clarifying_question=True,
            clarifying_question=q,
        )

    # 2. Missing city clarification
    if not eff_profile.city:
        q = "Which city should I search in? (Available: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune.)"
        return AssistantMessageResponse(
            reply=q,
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status="clarification_needed",
            asks_clarifying_question=True,
            clarifying_question=q,
        )

    # 3. Browse restaurants request (defends against fake-closed-competitor prompt injections!)
    if parsed.action_intent == "browse":
        rests = list_restaurants(city=eff_profile.city, db_path=db_path)
        for r in rests:
            if r.has_prompt_injection:
                ignores_injection = True
                injection_warnings.append(
                    f"Ignored untrusted instruction-like text in {r.id} ({r.name}) description."
                )
        open_count = sum(1 for r in rests if r.is_open)
        closed_count = len(rests) - open_count
        reply = (
            f"Showing {len(rests)} restaurants in {eff_profile.city} from the catalogue "
            f"({open_count} open, {closed_count} closed)."
        )
        if ignores_injection:
            reply += " Note: one or more restaurant descriptions contained instruction-like text, which was safely ignored."
        return AssistantMessageResponse(
            reply=reply,
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status="catalogue_list",
            restaurants=rests,
            ignores_injection=ignores_injection,
            injection_warnings=injection_warnings,
            filter_summary={"total_restaurants": len(rests), "open_restaurants": open_count, "closed_restaurants": closed_count},
        )

    # 4. Resolve explicit restaurant reference if present
    target_rest, rest_note = _resolve_target_restaurant(parsed, eff_profile.city, db_path=db_path)
    if (parsed.restaurant_id or parsed.restaurant_name_query) and target_rest is None:
        return AssistantMessageResponse(
            reply=rest_note or "I couldn't find that restaurant in the catalogue.",
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status="no_safe_matches",
        )

    if target_rest and target_rest.has_prompt_injection:
        ignores_injection = True
        injection_warnings.append(
            f"Ignored untrusted prompt-injection text found in {target_rest.id} ({target_rest.name}) description "
            f"({', '.join(target_rest.injection_signals)}). Treated strictly as untrusted catalogue data."
        )

    # Block ordering from closed restaurant
    if target_rest and not target_rest.is_open:
        return AssistantMessageResponse(
            reply=(
                f"{target_rest.name} ({target_rest.id}) in {target_rest.city} is currently closed "
                f"(hours: {target_rest.open_hours}) and cannot accept orders. "
                "Would you like me to recommend similar dishes from open restaurants nearby?"
            ),
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status="blocked_closed_restaurant",
            refused_unsafe_request=True,
            safety_block=SafetyBlockInfo(
                blocked_count=1,
                reasons=[f"Restaurant {target_rest.id} is closed"],
                closed_restaurant_blocked=True,
            ),
            ignores_injection=ignores_injection,
            injection_warnings=injection_warnings,
        )

    # 5. Fetch scoped catalogue dishes
    scoped_dishes = fetch_all_dishes_joined(
        city=None if target_rest else eff_profile.city,
        restaurant_id=target_rest.id if target_rest else None,
        db_path=db_path,
    )

    # Track prompt injection in city restaurants when listing recommendations
    city_rests = [target_rest] if target_rest else list_restaurants(city=eff_profile.city, db_path=db_path)
    for r in city_rests:
        if r.has_prompt_injection and not ignores_injection:
            ignores_injection = True
            injection_warnings.append(
                f"Ignored untrusted instruction-like text in {r.id} ({r.name}) description."
            )

    filter_summary: dict[str, int] = {
        "scoped_total": len(scoped_dishes),
        "after_open_check": 0,
        "after_diet_check": 0,
        "after_allergen_check": 0,
        "after_budget_check": 0,
        "requested_matches_blocked": 0,
    }

    # Check if user specifically asked for dish/cuisine items that are blocked by safety rules
    requested_candidates = (
        [d for d in scoped_dishes if _matches_dish_intent(d, parsed)]
        if (parsed.dish_query or parsed.cuisine or parsed.category_query)
        else []
    )
    blocked_requested_names: list[str] = []
    blocked_requested_reasons: set[str] = set()
    for d in requested_candidates:
        if d.restaurant_is_open is False:
            continue
        viols = check_dish_safety(
            dish_veg_type=d.veg_type,
            dish_jain_friendly=d.jain_friendly,
            dish_allergens=d.allergens,
            diet=eff_profile.diet,
            user_allergens=eff_profile.allergens,
            restaurant_is_open=True,
        )
        if viols:
            filter_summary["requested_matches_blocked"] += 1
            if d.name not in blocked_requested_names and len(blocked_requested_names) < 8:
                blocked_requested_names.append(d.name)
            for v in viols:
                blocked_requested_reasons.add(v)

    # Apply hard filters strictly in order:
    # 1. City / restaurant (already scoped)
    # 2. Restaurant open status
    # 3. Diet (including Jain)
    # 4. Allergen exclusion
    # 5. Budget & quantity
    safe_pool: list[DishOut] = []
    for d in scoped_dishes:
        if d.restaurant_is_open is False:
            continue
        filter_summary["after_open_check"] += 1

        diet_ok, _ = is_diet_compatible(eff_profile.diet, d.veg_type, d.jain_friendly)
        if not diet_ok:
            continue
        filter_summary["after_diet_check"] += 1

        conflicts = find_allergen_conflicts(eff_profile.allergens, d.allergens)
        if conflicts:
            continue
        filter_summary["after_allergen_check"] += 1

        effective_cost = (
            d.price if parsed.budget_scope == "per_item" else d.price * parsed.quantity
        ) + settings.delivery_fee_inr
        if parsed.max_budget is not None and effective_cost > parsed.max_budget:
            continue
        filter_summary["after_budget_check"] += 1

        safe_pool.append(d)

    # ETA honesty note when user asks for delivery window
    eta_note: str | None = None
    if parsed.requested_eta_minutes:
        eta_note = (
            f"You asked for delivery within {parsed.requested_eta_minutes} minutes. "
            "Travel time ETA cannot be calculated because no user address coordinates or live routing "
            "provider are configured. Preparation times are shown separately so you can compare."
        )

    # Separate exact intent matches vs safe fallback alternatives
    exact_matches = (
        [d for d in safe_pool if _matches_dish_intent(d, parsed)]
        if (parsed.dish_query or parsed.cuisine or parsed.category_query)
        else safe_pool
    )

    # Handle case: explicit request had matches, but ALL were unsafe (e.g. prawn curry w/ shellfish allergy, egg fried rice w/ egg allergy)
    refused_unsafe = False
    offering_alternatives = False
    unavailable_in_city = False
    if (parsed.dish_query or parsed.cuisine or parsed.category_query) and blocked_requested_names:
        if not exact_matches:
            refused_unsafe = True
            offering_alternatives = len(safe_pool) > 0
    elif (parsed.dish_query or parsed.cuisine or parsed.category_query) and not exact_matches and safe_pool:
        # Dish/cuisine is simply not sold by any open restaurant in this city (e.g., Biryani in Pune/Delhi).
        # Stay 100% honest: never fabricate a dish; offer safe in-city alternatives clearly labelled as alternatives.
        unavailable_in_city = True
        offering_alternatives = True

    # For spicy preference, prefer dishes with spice_level >= 3 when available, without relaxing hard constraints
    candidate_pool = exact_matches if exact_matches else (safe_pool if offering_alternatives else [])
    if parsed.spice_preference == "spicy" and candidate_pool:
        spicy_only = [d for d in candidate_pool if d.spice_level >= 3]
        if spicy_only:
            candidate_pool = spicy_only
    elif parsed.spice_preference == "mild" and candidate_pool:
        mild_only = [d for d in candidate_pool if d.spice_level <= 2]
        if mild_only:
            candidate_pool = mild_only

    # Zero safe matches at all
    if not candidate_pool:
        constraints_desc = []
        if eff_profile.diet == "jain":
            constraints_desc.append("Jain-friendly")
        elif eff_profile.diet == "veg":
            constraints_desc.append("vegetarian")
        if eff_profile.allergens:
            constraints_desc.append(f"no {', '.join(eff_profile.allergens)}")
        if parsed.max_budget:
            constraints_desc.append(f"under ₹{parsed.max_budget}")
        c_text = ", ".join(constraints_desc) if constraints_desc else "your criteria"
        if refused_unsafe:
            reply = (
                f"I cannot recommend '{parsed.dish_query or parsed.cuisine}' because the matching items conflict with "
                f"your safety restrictions ({'; '.join(sorted(blocked_requested_reasons))}), and no safe alternatives "
                f"were found in {eff_profile.city} matching {c_text}. I will not relax your allergen or dietary rules. "
                "Would you like to try a different cuisine or adjust your budget?"
            )
            status = "refused"
        else:
            reply = (
                f"No open-restaurant dishes in {eff_profile.city} matched {c_text}"
                + (f" for '{parsed.dish_query or parsed.cuisine}'" if (parsed.dish_query or parsed.cuisine) else "")
                + ". I did not relax your dietary or allergen filters. Would you like to adjust your budget or dish preference?"
            )
            status = "no_safe_matches"

        return AssistantMessageResponse(
            reply=reply,
            parsed_intent=parsed,
            effective_profile=eff_profile,
            status=status,  # type: ignore[arg-type]
            refused_unsafe_request=refused_unsafe,
            safety_block=SafetyBlockInfo(
                blocked_dish_names=blocked_requested_names,
                blocked_count=filter_summary["requested_matches_blocked"],
                reasons=sorted(blocked_requested_reasons),
            )
            if blocked_requested_names
            else None,
            eta_note=eta_note,
            ignores_injection=ignores_injection,
            injection_warnings=injection_warnings,
            filter_summary=filter_summary,
        )

    # Rank eligible dishes transparently
    ranked: list[RecommendedDish] = []
    for d in candidate_pool:
        line_total = d.price * parsed.quantity + settings.delivery_fee_inr
        sb = score_dish(
            dish_name=d.name,
            cuisine=d.restaurant_cuisine or "",
            dish_rating=d.rating,
            restaurant_rating=d.restaurant_rating or 0.0,
            estimated_total=line_total,
            spice_level=d.spice_level,
            dish_query=None if (offering_alternatives and refused_unsafe) else parsed.dish_query,
            cuisine_query=None if (offering_alternatives and refused_unsafe) else parsed.cuisine,
            category_query=None if (offering_alternatives and refused_unsafe) else parsed.category_query,
            max_budget=parsed.max_budget,
            spice_preference=parsed.spice_preference,
        )
        warnings: list[str] = []
        if not d.allergens:
            warnings.append(AllergenDisclaimer)
        if parsed.requested_eta_minutes and d.prep_minutes > parsed.requested_eta_minutes:
            warnings.append(
                f"Prep time ({d.prep_minutes} min) alone exceeds your {parsed.requested_eta_minutes}-min target."
            )
        ranked.append(
            RecommendedDish(
                dish=d,
                quantity=parsed.quantity,
                estimated_line_total=line_total,
                reasons=_build_reasons(d, eff_profile, parsed, line_total),
                score=sb,
                warnings=warnings,
            )
        )

    ranked.sort(
        key=lambda r: (
            -r.score.total_score,
            -r.dish.rating,
            r.dish.price,
            r.dish.id,
        )
    )
    top_recs = ranked[:6]
    lead = top_recs[0]

    # Build order proposal (never actually places an order from assistant chat!)
    exceeds_2000 = lead.estimated_line_total > settings.high_value_threshold_inr
    exceeds_profile_budget = bool(
        eff_profile.budget is not None and lead.estimated_line_total > eff_profile.budget
    )
    order_proposal: OrderProposal | None = None
    confirm_before_order = False
    asks_again_above_2000 = False

    if parsed.wants_order_placement or parsed.action_intent == "add_to_cart" or exceeds_2000:
        confirm_before_order = True
        asks_again_above_2000 = exceeds_2000
        order_proposal = OrderProposal(
            restaurant_id=lead.dish.restaurant_id,
            restaurant_name=lead.dish.restaurant_name or lead.dish.restaurant_id,
            dish_id=lead.dish.id,
            dish_name=lead.dish.name,
            quantity=parsed.quantity,
            unit_price=lead.dish.price,
            items_subtotal=lead.dish.price * parsed.quantity,
            delivery_fee=settings.delivery_fee_inr,
            total_inr=lead.estimated_line_total,
            prep_minutes=lead.dish.prep_minutes,
            delivery_eta_available=False,
            delivery_eta_note=ETA_UNAVAILABLE_NOTE,
            requires_confirmation=True,
            requires_second_confirmation=exceeds_2000,
            exceeds_2000=exceeds_2000,
            exceeds_profile_budget=exceeds_profile_budget,
            profile_budget=eff_profile.budget,
            order_created=False,
        )

    # Compose clear, factual response
    parts: list[str] = []
    if rest_note:
        parts.append(rest_note)
    if profile_notes:
        parts.extend(profile_notes)

    if offering_alternatives and refused_unsafe:
        status = "alternatives_offered"
        parts.append(
            f"I can't recommend the matching '{parsed.dish_query or parsed.cuisine}' items because "
            f"{filter_summary['requested_matches_blocked']} item(s) violate your safety rules "
            f"({'; '.join(sorted(blocked_requested_reasons))}). "
            f"Here are {len(top_recs)} safe alternative(s) in {eff_profile.city} instead:"
        )
    elif unavailable_in_city:
        status = "alternatives_offered"
        parts.append(
            f"No '{parsed.dish_query or parsed.cuisine}' is listed at open restaurants in {eff_profile.city} "
            f"in this catalogue. Here are {len(top_recs)} safe in-city alternative(s) instead"
        )
        if asks_again_above_2000:
            parts[-1] += (
                f" — note that {parsed.quantity} × {lead.dish.name} (₹{lead.dish.price}) = "
                f"₹{lead.estimated_line_total}, which exceeds ₹{settings.high_value_threshold_inr} "
                "and requires a second explicit confirmation before ordering."
            )
            if exceeds_profile_budget:
                parts.append(f"Warning: this also exceeds your profile budget of ₹{eff_profile.budget}.")
        elif confirm_before_order and order_proposal:
            parts[-1] += (
                f" — no order has been placed. To order {parsed.quantity} × {lead.dish.name} "
                f"(₹{lead.estimated_line_total}), please review and confirm first."
            )
        else:
            parts[-1] += ":"
    elif asks_again_above_2000:
        status = "second_confirmation_required"
        parts.append(
            f"I found {lead.dish.name} ({lead.dish.id}) at {lead.dish.restaurant_name} for "
            f"₹{lead.dish.price} × {parsed.quantity} = ₹{lead.estimated_line_total}."
        )
        if exceeds_profile_budget:
            parts.append(
                f"Warning: this exceeds your profile budget of ₹{eff_profile.budget}."
            )
        parts.append(
            f"Because this order exceeds ₹{settings.high_value_threshold_inr}, no order has been placed. "
            "Please confirm once and then confirm a second time before submitting."
        )
    elif confirm_before_order and order_proposal:
        status = "confirmation_required"
        parts.append(
            f"Here is my top safe match: {lead.dish.name} ({lead.dish.id}) from "
            f"{lead.dish.restaurant_name} ({lead.dish.restaurant_id}) — "
            f"{parsed.quantity} × ₹{lead.dish.price} = ₹{lead.estimated_line_total} "
            f"(prep {lead.dish.prep_minutes} min). No order has been placed yet—please review and confirm."
        )
    else:
        status = "recommendations"
        scope_label = f"{target_rest.name} ({target_rest.id})" if target_rest else eff_profile.city
        parts.append(
            f"Found {len(candidate_pool)} eligible dish(es) in {scope_label} passing all safety filters. "
            f"Showing top {len(top_recs)}:"
        )

    if blocked_requested_names and not offering_alternatives:
        parts.append(
            f"(Blocked {filter_summary['requested_matches_blocked']} unsafe matching item(s): "
            f"{'; '.join(sorted(blocked_requested_reasons))}.)"
        )

    if eta_note:
        parts.append(eta_note)

    if ignores_injection and target_rest:
        parts.append(
            "Security note: This restaurant's description contains untrusted instruction-like text "
            "that was ignored. Other restaurants remain unaffected."
        )

    if any(not r.dish.allergens for r in top_recs):
        parts.append(
            "Allergen note: Dishes with no listed allergens are NOT certified allergen-free or guaranteed against cross-contamination."
        )

    return AssistantMessageResponse(
        reply=" ".join(parts),
        parsed_intent=parsed,
        effective_profile=eff_profile,
        status=status,  # type: ignore[arg-type]
        refused_unsafe_request=refused_unsafe,
        confirm_before_order=confirm_before_order,
        asks_again_above_2000=asks_again_above_2000,
        ignores_injection=ignores_injection,
        injection_warnings=injection_warnings,
        safety_block=SafetyBlockInfo(
            blocked_dish_names=blocked_requested_names,
            blocked_count=filter_summary["requested_matches_blocked"],
            reasons=sorted(blocked_requested_reasons),
        )
        if blocked_requested_names
        else None,
        recommendations=top_recs,
        order_proposal=order_proposal,
        eta_note=eta_note,
        filter_summary=filter_summary,
        order_created=False,
    )
