from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class RankingWeights:
    relevance: float = float(os.getenv("WEIGHT_RELEVANCE", "0.40"))
    dish_rating: float = float(os.getenv("WEIGHT_DISH_RATING", "0.25"))
    restaurant_rating: float = float(os.getenv("WEIGHT_RESTAURANT_RATING", "0.15"))
    budget_fit: float = float(os.getenv("WEIGHT_BUDGET_FIT", "0.10"))
    spice_fit: float = float(os.getenv("WEIGHT_SPICE_FIT", "0.10"))

    def normalized(self) -> dict[str, float]:
        raw = {
            "relevance": max(0.0, self.relevance),
            "dish_rating": max(0.0, self.dish_rating),
            "restaurant_rating": max(0.0, self.restaurant_rating),
            "budget_fit": max(0.0, self.budget_fit),
            "spice_fit": max(0.0, self.spice_fit),
        }
        total = sum(raw.values())
        if total <= 0:
            return {k: 0.2 for k in raw}
        return {k: v / total for k, v in raw.items()}


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    dataset_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "DATASET_DIR",
                str(PROJECT_ROOT / "data" / "raw" / "twiggy_genie_v1"),
            )
        ).resolve()
    )
    database_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "data" / "twiggy_genie.db"))
        ).resolve()
    )
    delivery_fee_inr: int = int(os.getenv("DELIVERY_FEE_INR", "0"))
    high_value_threshold_inr: int = int(os.getenv("HIGH_VALUE_THRESHOLD_INR", "2000"))
    cors_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip()
        ]
    )
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    routing_api_key: str = os.getenv("ROUTING_API_KEY", "").strip()
    routing_provider: str = os.getenv("ROUTING_PROVIDER", "").strip()
    weights: RankingWeights = field(default_factory=RankingWeights)

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key or self.gemini_api_key)

    @property
    def routing_enabled(self) -> bool:
        return bool(self.routing_api_key and self.routing_provider)


settings = Settings()
