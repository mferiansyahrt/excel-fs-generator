import os
from dataclasses import dataclass, field
from typing import List, Literal
from dotenv import load_dotenv

load_dotenv()

ProviderSDK = Literal["claude", "openai"]


@dataclass
class FinancialModelConfig:
    """Configuration for financial model generation."""
    projection_years: int = 10
    language: str = "Indonesian"
    currency: str = "Rp"

    sheet_names: List[str] = field(default_factory=lambda: [
        "1. ASSUMPTIONS",
        "2. CAPEX",
        "3. REVENUE",
        "4. OPEX",
        "5. DEBT",
        "6. INCOME STATEMENT",
        "7. CASH FLOW",
        "8. BALANCE SHEET",
        "9. FEASIBILITY",
        "10. SENSITIVITY",
    ])

    default_inflation: float = 0.05
    default_wacc: float = 0.12
    default_tax_rate: float = 0.22

    default_equity_ratio: float = 0.30
    default_debt_ratio: float = 0.70
    default_interest_rate: float = 0.10
    default_loan_tenor: int = 5
    default_grace_period: int = 1

    default_inventory_days: int = 5
    default_dso_days: int = 7
    default_dpo_days: int = 14

    default_utilization_y1: float = 0.80
    default_utilization_y2: float = 0.90
    default_utilization_y3_plus: float = 1.00


class Settings:
    """Runtime settings sourced from environment variables."""
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    WORKING_DIR: str = os.getenv("WORKING_DIR", "/home/feri/workspace/excel-fs-generator")
    OUTPUT_BASE: str = os.getenv("OUTPUT_BASE", "output_sdk")

    # "claude" | "openai" — chosen at agent construction or via env
    PROVIDER_SDK: ProviderSDK = os.getenv("PROVIDER_SDK", "claude")
    DEFAULT_CLAUDE_MODEL: str = os.getenv("DEFAULT_CLAUDE_MODEL", "claude-sonnet-4-6")
    DEFAULT_OPENAI_MODEL: str = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-5.4-mini")

    # Legacy alias used by older code paths
    DEFAULT_MODEL_ID: str = os.getenv(
        "DEFAULT_MODEL_ID",
        os.getenv("DEFAULT_CLAUDE_MODEL", "claude-sonnet-4-6"),
    )


settings = Settings()
