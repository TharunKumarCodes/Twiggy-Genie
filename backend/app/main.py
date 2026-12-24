from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .assistant import handle_assistant_message
from .cart_service import (
    add_cart_item,
    checkout_preview,
    clear_cart,
    create_order,
    get_cart,
    get_order,
    get_profile,
    list_orders,
    remove_cart_item,
    save_profile,
    update_cart_item,
)
from .catalogue import (
    get_data_quality_report,
    get_dish,
    get_filter_options,
    get_menu,
    get_restaurant,
    list_restaurants,
)
from .config import settings
from .database import get_conn, init_db
from .evaluator import run_intent_evaluation
from .importer import import_dataset
from .schemas import (
    AssistantMessageRequest,
    AssistantMessageResponse,
    CartAddItemRequest,
    CartOut,
    CartUpdateItemRequest,
    CheckoutPreviewRequest,
    CheckoutPreviewResponse,
    CreateOrderRequest,
    DataQualityReport,
    DishOut,
    EvalReport,
    OrderActionResponse,
    OrderOut,
    ProfileUpdateRequest,
    RestaurantOut,
    UserProfile,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM restaurants").fetchone()["c"]
    if count == 0:
        logger.info("Database is empty — auto-importing supplied dataset from %s", settings.dataset_dir)
        import_dataset()
    else:
        logger.info("Database ready with %d restaurants.", count)
    yield


app = FastAPI(
    title="Twiggy Genie API",
    description=(
        "Safety-first conversational food ordering assistant powered by the India AI Open "
        "Twiggy Genie catalogue. All dietary, allergen, budget, open-status, and order-confirmation "
        "rules are enforced deterministically server-side."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    with get_conn() as conn:
        rest_count = conn.execute("SELECT COUNT(*) AS c FROM restaurants").fetchone()["c"]
        dish_count = conn.execute("SELECT COUNT(*) AS c FROM dishes").fetchone()["c"]
    return {
        "status": "ok",
        "restaurants": rest_count,
        "dishes": dish_count,
        "llm_enabled": settings.llm_enabled,
        "routing_enabled": settings.routing_enabled,
        "delivery_fee_inr": settings.delivery_fee_inr,
        "high_value_threshold_inr": settings.high_value_threshold_inr,
        "ranking_weights": settings.weights.normalized(),
    }


@app.get("/api/catalogue/filters")
def catalogue_filters() -> dict[str, list]:
    return get_filter_options()


@app.get("/api/catalogue/quality", response_model=DataQualityReport)
def catalogue_quality() -> DataQualityReport:
    return get_data_quality_report()


@app.get("/api/restaurants", response_model=list[RestaurantOut])
def api_list_restaurants(
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    is_open: bool | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    price_band: int | None = Query(default=None, ge=1, le=4),
    query: str | None = Query(default=None),
) -> list[RestaurantOut]:
    return list_restaurants(
        city=city,
        cuisine=cuisine,
        is_open=is_open,
        min_rating=min_rating,
        price_band=price_band,
        query=query,
    )


@app.get("/api/restaurants/{restaurant_id}", response_model=RestaurantOut)
def api_get_restaurant(restaurant_id: str) -> RestaurantOut:
    rest = get_restaurant(restaurant_id)
    if not rest:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found")
    return rest


@app.get("/api/restaurants/{restaurant_id}/menu", response_model=list[DishOut])
def api_get_menu(restaurant_id: str) -> list[DishOut]:
    rest = get_restaurant(restaurant_id)
    if not rest:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found")
    return get_menu(restaurant_id)


@app.get("/api/dishes/{dish_id}", response_model=DishOut)
def api_get_dish(dish_id: str) -> DishOut:
    dish = get_dish(dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail=f"Dish '{dish_id}' not found")
    return dish


@app.get("/api/profile", response_model=UserProfile)
def api_get_profile(session_id: str = Query(default="default")) -> UserProfile:
    return get_profile(session_id)


@app.put("/api/profile", response_model=UserProfile)
def api_save_profile(req: ProfileUpdateRequest) -> UserProfile:
    return save_profile(req.session_id, req.profile)


@app.post("/api/assistant/message", response_model=AssistantMessageResponse)
def api_assistant_message(req: AssistantMessageRequest) -> AssistantMessageResponse:
    active_profile = req.profile or get_profile(req.session_id)
    cart = get_cart(req.session_id, profile=active_profile)
    ctx = dict(req.context)
    ctx.setdefault("cart_has_items", cart.item_count > 0)
    return handle_assistant_message(
        message=req.message,
        session_id=req.session_id,
        profile=active_profile,
        context=ctx,
    )


@app.get("/api/cart", response_model=CartOut)
def api_get_cart(session_id: str = Query(default="default")) -> CartOut:
    return get_cart(session_id)


@app.post("/api/cart/items", response_model=CartOut)
def api_add_cart_item(req: CartAddItemRequest) -> CartOut:
    try:
        return add_cart_item(req.session_id, req.dish_id, req.quantity)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.patch("/api/cart/items/{item_id}", response_model=CartOut)
def api_update_cart_item(
    item_id: int,
    req: CartUpdateItemRequest,
    session_id: str = Query(default="default"),
) -> CartOut:
    try:
        return update_cart_item(item_id, req.quantity, session_id=session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/cart/items/{item_id}", response_model=CartOut)
def api_remove_cart_item(
    item_id: int,
    session_id: str = Query(default="default"),
) -> CartOut:
    try:
        return remove_cart_item(item_id, session_id=session_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/cart", response_model=CartOut)
def api_clear_cart(session_id: str = Query(default="default")) -> CartOut:
    return clear_cart(session_id)


@app.post("/api/checkout/preview", response_model=CheckoutPreviewResponse)
def api_checkout_preview(req: CheckoutPreviewRequest) -> CheckoutPreviewResponse:
    return checkout_preview(req.session_id, profile=req.profile)


@app.post("/api/orders", response_model=OrderActionResponse)
def api_create_order(req: CreateOrderRequest) -> OrderActionResponse:
    try:
        return create_order(
            session_id=req.session_id,
            confirmed=req.confirmed,
            confirmation_token=req.confirmation_token,
            second_confirmed=req.second_confirmed,
            second_confirmation_token=req.second_confirmation_token,
            profile=req.profile,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/orders", response_model=list[OrderOut])
def api_list_orders(session_id: str | None = Query(default=None)) -> list[OrderOut]:
    return list_orders(session_id=session_id)


@app.get("/api/orders/{order_id}", response_model=OrderOut)
def api_get_order(order_id: str) -> OrderOut:
    order = get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found")
    return order


@app.post("/api/evaluation/run", response_model=EvalReport)
def api_run_evaluation(limit: int | None = Query(default=None, ge=1, le=40)) -> EvalReport:
    return run_intent_evaluation(limit=limit)
