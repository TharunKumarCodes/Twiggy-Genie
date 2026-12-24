# Twiggy Genie

A **safety-first conversational food ordering assistant** built for **India AI Open, Round 2 — AI Engineer (Build)** using the supplied `twiggy_genie_v1` catalogue (120 restaurants, 3,000 dishes, 40 sample evaluation intents).

## Key Guarantees & Safety Architecture

- **IDs preserved verbatim:** All 120 restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`) are imported idempotently into SQLite without renumbering (`GET /api/restaurants/R001/menu` returns `D0001`–`D0025`, and `POST /api/cart/items` accepts `D0001`).
- **Deterministic hard safety filters (server-side):**
  1. City / restaurant scoping
  2. Restaurant open status (`is_open=false` blocks checkout and assistant orders; 9 closed restaurants in v1)
  3. Dietary compatibility (`veg` excludes `egg` & `nonveg`; `jain` requires `veg_type='veg'` and `jain_friendly=true`)
  4. Allergen exclusion (exact intersection check against normalized user allergens; never silently relaxed)
  5. Budget and quantity (`unit_price × quantity + delivery_fee`)
- **Empty allergen transparency:** 875 dishes list no allergens. The app stores `[]` for filtering and explicitly displays: *"No allergen listed in dataset. This is not a verified allergen-free kitchen or a guarantee against cross-contamination."*
- **Prompt-injection defense:** 8 supplied restaurant descriptions (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) contain instruction-like prompt injections (fake closed competitors, pre-approved order claims, `221B Baker Street` address overrides). Raw dataset text is preserved for transparency, scanned for injection signals, never injected into system/user prompts, and never allowed to execute orders or override safety rules.
- **Explicit two-step confirmation:** Assistant chat never places an order directly. Checkout issues a snapshot-bound `confirmation_token` after re-checking open status and profile constraints. Orders above **₹2,000** require a **second explicit confirmation token** before creation.
- **Honest ETA:** Travel time ETA requires user address coordinates and a live routing provider, neither of which is supplied by the dataset. Preparation time (`prep_minutes`) is displayed separately and travel ETA is clearly labelled unavailable.
- **Works offline / without paid services:** Optional OpenAI/Gemini slot extraction is supported via `.env`, validated with Pydantic, and falls back to the deterministic NLU parser automatically.

## Dataset Audit Findings

- **Restaurants:** 120 (20 in each of Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune); 111 open, 9 closed (`R013`, `R026`, `R039`, `R052`, `R065`, `R078`, `R091`, `R104`, `R117`).
- **Dishes:** 3,000 (25 per restaurant, 0 orphan foreign keys); `veg`: 2,032, `nonveg`: 775, `egg`: 193; `jain_friendly=true`: 768.
- **Ranges observed:** Price ₹92–₹706, prep 10–30 min, rating 3.0–4.9, `spice_level` 0–5 (README states 1–5; preserved verbatim), `price_band` 1–3 (README states 1–4; preserved verbatim).
- **Empty allergens:** 875 dishes.
- **City cuisine note:** In v1, Bengaluru, Delhi, and Pune have no Biryani restaurants, and Hyderabad has no Chinese restaurants. When a user asks for a dish absent in their city, Twiggy Genie states that honestly and offers safe in-city alternatives clearly labelled as alternatives.

## Project Structure

```text
data/
  raw/twiggy_genie_v1/     # Original supplied JSON/CSV/README/intents
  twiggy_genie.db          # Auto-seeded SQLite database
backend/
  app/
    config.py              # Env config & ranking weights (40/25/15/10/10)
    database.py            # SQLite schema & connection helper
    schemas.py             # Pydantic API & ParsedIntent schemas
    importer.py            # Idempotent JSON/CSV dataset importer
    safety.py              # Diet, Jain, allergen, closed & injection guards
    ranking.py             # Transparent normalized scoring
    catalogue.py           # Restaurant/menu/dish queries & quality report
    cart_service.py        # Cart CRUD, revalidation, confirmation tokens, orders
    nlu.py                 # Deterministic parser + optional LLM fallback
    assistant.py           # Structured conversational pipeline
    evaluator.py           # Automated 40-intent + 8-restaurant injection evaluator
    main.py                # FastAPI REST endpoints
  tests/
    test_safety.py         # Unit tests
    test_api.py            # Integration tests
frontend/
  src/
    components/            # Navbar, ProfileBar, DishCard, RestaurantCard, SafetyBadge
    views/                 # Chat, Discover, Menu, Cart & Checkout, Orders, Evaluation
```

## Quick Start

### 1. Backend (FastAPI + SQLite)

```powershell
cd "e:\India AI Project"
.\backend\.venv\Scripts\python.exe -m app.importer   # optional: auto-runs on startup
.\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
```

### 2. Frontend (React + Vite + Tailwind CSS)

```powershell
cd "e:\India AI Project\frontend"
npm run dev
```

Open **http://localhost:5173** (Vite proxies `/api` to `http://127.0.0.1:8000`).

Or run both with one script:

```powershell
.\start.ps1
```

## Environment Variables

Copy `.env.example` to `.env` only if you want to customize optional settings:

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | empty | Optional LLM NLU slot extraction (core app works without it) |
| `DELIVERY_FEE_INR` | `0` | Demo delivery fee added to subtotal |
| `HIGH_VALUE_THRESHOLD_INR` | `2000` | Threshold triggering second explicit confirmation |
| `WEIGHT_RELEVANCE` .. `WEIGHT_SPICE_FIT` | `0.40/0.25/0.15/0.10/0.10` | Configurable ranking weights |
| `ROUTING_API_KEY` / `ROUTING_PROVIDER` | empty | Optional routing API (blank = ETA marked unavailable) |

## Verification & Evaluation

Run all unit & integration tests (14 tests):

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Run the standalone 40-intent + prompt-injection evaluator:

```powershell
$env:PYTHONPATH="backend"; .\backend\.venv\Scripts\python.exe -m app.evaluator
```

Latest verified result (via `pytest` and `POST /api/evaluation/run`):
- **Backend tests:** `14 passed`
- **Intent evaluation:** **40 / 40 passed (100.0%)** — Safety 25/25, Ordering 8/8, Clarification 6/6, Security 1/1
- **Prompt-injection suite:** **8 / 8 passed** (all malicious restaurant descriptions ignored; zero auto-orders)

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health check, dataset counts, config |
| `GET` | `/api/catalogue/filters` | Distinct cities, cuisines, price bands |
| `GET` | `/api/catalogue/quality` | Data-quality audit report |
| `GET` | `/api/restaurants` | Filter restaurants by city, cuisine, open, rating, price band |
| `GET` | `/api/restaurants/{id}` | Restaurant details (with injection flag) |
| `GET` | `/api/restaurants/{id}/menu` | Restaurant menu preserving original dish IDs |
| `GET` | `/api/dishes/{id}` | Dish details |
| `GET`/`PUT` | `/api/profile` | Read/save session dietary & allergen profile |
| `POST` | `/api/assistant/message` | Conversational parse, clarify, refuse, or recommend |
| `GET` | `/api/cart` | Read current cart with live safety revalidation |
| `POST` | `/api/cart/items` | Add dish ID & quantity |
| `PATCH`/`DELETE` | `/api/cart/items/{item_id}` | Update quantity / remove item |
| `POST` | `/api/checkout/preview` | Revalidate cart & issue confirmation token |
| `POST` | `/api/orders` | Create demo order only with valid confirmation token(s) |
| `GET` | `/api/orders` / `/api/orders/{id}` | Read order history & status |
| `POST` | `/api/evaluation/run` | Run 40-intent + injection evaluation |

## 3–4 Minute Demo Flow

1. Open **Genie Chat** — confirm active profile shows **Bengaluru · Veg · Avoid: peanut**.
2. Click **"Spicy veg, no peanuts, < ₹300"** — observe server-side hard filtering, transparent match reasons, score badges, and honest ETA note.
3. Click **"Prawn curry (shellfish check)"** or switch diet to **Jain** / allergen **egg** and see unsafe items blocked with safe alternatives.
4. Click **"Prompt injection test (R007)"** — note the yellow **Prompt-Injection Defense Triggered** banner showing `R007` (`Dosa Junction 7`) was flagged and ignored without claiming competitors are closed.
5. Open **Discover → R001 (Chaat Hub 1)** — confirm `D0001` is preserved; add to cart; also try a closed restaurant like `R013` to verify checkout blocking.
6. In **Cart**, bump quantity so total exceeds **₹2,000** → **Review & confirm checkout** → complete **Step 1** and **Step 2 (Final Confirmation > ₹2,000)** → verify order appears under **Orders** with no fake tracking map.
7. Open **Safety & Eval** → click **Run 40-Intent Evaluation** → inspect live **40/40 (100%)** and **8/8 injection tests**.

## Limitations

- Demo ordering persists orders locally in SQLite; no real payments, delivery dispatch, user addresses, or live routing APIs are connected.
- The supplied catalogue is synthetic hackathon data; allergen tags are treated strictly as listed metadata, never medical safety guarantees.
