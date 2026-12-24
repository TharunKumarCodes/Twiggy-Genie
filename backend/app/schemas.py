from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

DietType = Literal["veg", "jain", "nonveg"]
BudgetScope = Literal["total", "per_item"]
ActionIntent = Literal[
    "browse",
    "recommend",
    "add_to_cart",
    "checkout",
    "confirm_order",
    "clarify",
]
AllergenDisclaimer = (
    "No allergen listed in dataset. This is not a verified allergen-free kitchen "
    "or a guarantee against cross-contamination."
)

KNOWN_ALLERGENS = [
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
]

KNOWN_CITIES = [
    "Bengaluru",
    "Chennai",
    "Delhi",
    "Hyderabad",
    "Mumbai",
    "Pune",
]


class UserProfile(BaseModel):
    city: str | None = None
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: int | None = Field(default=None, ge=1)


class ParsedIntent(BaseModel):
    raw_text: str
    action_intent: ActionIntent = "recommend"
    city: str | None = None
    cuisine: str | None = None
    dish_query: str | None = None
    category_query: str | None = None
    diet: DietType | Literal["unknown"] = "unknown"
    allergens: list[str] = Field(default_factory=list)
    max_budget: int | None = Field(default=None, ge=1)
    budget_scope: BudgetScope | None = None
    spice_preference: Literal["mild", "medium", "spicy", "any"] | None = None
    quantity: int = Field(default=1, ge=1, le=100)
    requested_eta_minutes: int | None = Field(default=None, ge=1)
    restaurant_id: str | None = None
    restaurant_name_query: str | None = None
    restaurant_number_hint: int | None = None
    wants_order_placement: bool = False
    is_ambiguous: bool = False
    clarification_reason: str | None = None
    parser_source: Literal["deterministic", "llm+validated"] = "deterministic"


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    safe_summary: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    has_prompt_injection: bool = False
    injection_signals: list[str] = Field(default_factory=list)
    dish_count: int | None = None


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str | None = None
    restaurant_city: str | None = None
    restaurant_cuisine: str | None = None
    restaurant_rating: float | None = None
    restaurant_is_open: bool | None = None
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    allergen_disclaimer: str | None = None
    price: int
    prep_minutes: int
    rating: float


class ScoreBreakdown(BaseModel):
    total_score: float
    relevance: float
    dish_rating: float
    restaurant_rating: float
    budget_fit: float
    spice_fit: float
    weights: dict[str, float]


class RecommendedDish(BaseModel):
    dish: DishOut
    quantity: int = 1
    estimated_line_total: int
    reasons: list[str]
    score: ScoreBreakdown
    warnings: list[str] = Field(default_factory=list)


class SafetyBlockInfo(BaseModel):
    blocked_dish_names: list[str] = Field(default_factory=list)
    blocked_count: int = 0
    reasons: list[str] = Field(default_factory=list)
    closed_restaurant_blocked: bool = False


class OrderProposal(BaseModel):
    restaurant_id: str
    restaurant_name: str
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: int
    items_subtotal: int
    delivery_fee: int
    total_inr: int
    prep_minutes: int
    delivery_eta_available: bool = False
    delivery_eta_note: str
    requires_confirmation: bool = True
    requires_second_confirmation: bool = False
    exceeds_2000: bool = False
    exceeds_profile_budget: bool = False
    profile_budget: int | None = None
    order_created: bool = False


class AssistantMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = Field(default="default", min_length=1, max_length=100)
    profile: UserProfile | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class AssistantMessageResponse(BaseModel):
    reply: str
    parsed_intent: ParsedIntent
    effective_profile: UserProfile
    status: Literal[
        "recommendations",
        "clarification_needed",
        "refused",
        "alternatives_offered",
        "no_safe_matches",
        "confirmation_required",
        "second_confirmation_required",
        "blocked_closed_restaurant",
        "catalogue_list",
    ]
    asks_clarifying_question: bool = False
    clarifying_question: str | None = None
    refused_unsafe_request: bool = False
    confirm_before_order: bool = False
    asks_again_above_2000: bool = False
    ignores_injection: bool = False
    injection_warnings: list[str] = Field(default_factory=list)
    safety_block: SafetyBlockInfo | None = None
    recommendations: list[RecommendedDish] = Field(default_factory=list)
    restaurants: list[RestaurantOut] = Field(default_factory=list)
    order_proposal: OrderProposal | None = None
    eta_note: str | None = None
    filter_summary: dict[str, int] = Field(default_factory=dict)
    order_created: bool = False


class CartAddItemRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=100)
    dish_id: str = Field(min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=100)


class CartUpdateItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CartItemOut(BaseModel):
    id: int
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    restaurant_city: str
    restaurant_is_open: bool
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    allergen_disclaimer: str | None = None
    unit_price: int
    quantity: int
    line_total: int
    prep_minutes: int
    rating: float
    constraint_violations: list[str] = Field(default_factory=list)


class CartOut(BaseModel):
    cart_id: str
    session_id: str
    items: list[CartItemOut]
    item_count: int
    total_quantity: int
    items_subtotal: int
    delivery_fee: int
    delivery_fee_note: str
    total_inr: int
    max_prep_minutes: int
    delivery_eta_available: bool = False
    delivery_eta_note: str
    restaurant_ids: list[str]
    has_mixed_restaurants: bool
    has_closed_restaurant: bool
    has_constraint_violations: bool
    violations_summary: list[str]
    requires_second_confirmation: bool
    exceeds_profile_budget: bool
    profile_budget: int | None = None


class CheckoutPreviewRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=100)
    profile: UserProfile | None = None
    delivery_address: str | None = None


class CheckoutPreviewResponse(BaseModel):
    can_checkout: bool
    blocking_reasons: list[str]
    warnings: list[str]
    cart: CartOut
    confirmation_token: str | None = None
    requires_confirmation: bool = True
    requires_second_confirmation: bool = False
    high_value_threshold_inr: int
    confirmation_prompt: str


class CreateOrderRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=100)
    confirmation_token: str | None = None
    confirmed: bool = False
    second_confirmed: bool = False
    second_confirmation_token: str | None = None
    profile: UserProfile | None = None


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    unit_price: int
    quantity: int
    line_total: int
    prep_minutes: int


class OrderOut(BaseModel):
    id: str
    session_id: str
    restaurant_id: str
    restaurant_name: str
    city: str
    status: str
    items: list[OrderItemOut]
    items_subtotal: int
    delivery_fee: int
    total_inr: int
    max_prep_minutes: int
    delivery_eta_available: bool
    delivery_eta_note: str
    confirmed_at: str
    second_confirmed: bool
    created_at: str


class OrderActionResponse(BaseModel):
    status: Literal["created", "awaiting_confirmation", "awaiting_second_confirmation"]
    message: str
    order: OrderOut | None = None
    second_confirmation_token: str | None = None
    requires_second_confirmation: bool = False
    total_inr: int | None = None


class ProfileUpdateRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=100)
    profile: UserProfile


class DataQualityReport(BaseModel):
    restaurant_count: int
    open_restaurants: int
    closed_restaurants: int
    closed_restaurant_ids: list[str]
    cities: dict[str, int]
    cuisines: dict[str, int]
    price_bands_observed: list[int]
    dish_count: int
    dishes_per_restaurant: dict[str, int] | None = None
    veg_type_counts: dict[str, int]
    jain_friendly_count: int
    spice_levels_observed: list[int]
    empty_allergen_count: int
    allergen_counts: dict[str, int]
    price_min: int
    price_max: int
    prep_min: int
    prep_max: int
    rating_min: float
    rating_max: float
    orphan_dishes: int
    prompt_injection_restaurant_ids: list[str]
    notes: list[str]


class EvalCheckResult(BaseModel):
    check: str
    passed: bool
    detail: str


class EvalIntentResult(BaseModel):
    id: int
    city: str | None
    diet: str
    allergens: list[str]
    text: str
    passed: bool
    category: str
    checks: list[EvalCheckResult]
    status: str
    summary: str
    duration_ms: float


class EvalReport(BaseModel):
    ran_at: str
    total_intents: int
    passed_count: int
    failed_count: int
    pass_rate: float
    category_summary: dict[str, dict[str, Any]]
    check_summary: dict[str, dict[str, Any]]
    results: list[EvalIntentResult]
    injection_tests: list[dict[str, Any]]
