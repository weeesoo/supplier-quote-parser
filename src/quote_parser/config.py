"""Assumptions and the optional product catalog."""

from __future__ import annotations

import json
import os
from pathlib import Path

from quote_parser.models import Assumptions

DEFAULT_FX = {"EGP": 1.0, "USD": 48.5, "SAR": 12.95, "AED": 13.2, "EUR": 52.6}


def load_assumptions(path: Path | None = None) -> Assumptions:
    assumptions = Assumptions(fx_rates=dict(DEFAULT_FX), usd_to_base=DEFAULT_FX["USD"])
    if path is None:
        return assumptions
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    assumptions.base_currency = payload.get("base_currency", assumptions.base_currency)
    rates = dict(DEFAULT_FX)
    rates.update({code.upper(): float(value) for code, value in payload.get("fx_rates", {}).items()})
    rates.setdefault(assumptions.base_currency, 1.0)
    assumptions.fx_rates = rates
    assumptions.usd_to_base = rates.get("USD", assumptions.usd_to_base)

    shipment = payload.get("shipment", {})
    assumptions.order_kg = float(shipment.get("order_kg", assumptions.order_kg))
    assumptions.freight_per_cbm_usd = float(shipment.get("freight_per_cbm_usd", assumptions.freight_per_cbm_usd))
    assumptions.freight_per_kg_usd = float(shipment.get("freight_per_kg_usd", assumptions.freight_per_kg_usd))
    assumptions.insurance_pct = float(shipment.get("insurance_pct", assumptions.insurance_pct))
    assumptions.clearance_fee = float(shipment.get("clearance_fee", assumptions.clearance_fee))
    assumptions.inland_fee = float(shipment.get("inland_fee", assumptions.inland_fee))
    assumptions.inspection_fee = float(shipment.get("inspection_fee", assumptions.inspection_fee))
    assumptions.losses_pct = float(shipment.get("losses_pct", assumptions.losses_pct))

    duty = payload.get("duty", {})
    assumptions.duty_default = float(duty.get("default", assumptions.duty_default))
    assumptions.duty_by_category = {
        str(key): float(value) for key, value in duty.get("by_category", {}).items()
    }
    return assumptions


def load_catalog(path: Path | None = None) -> list[dict]:
    if path is None or not Path(path).is_file():
        return []
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return payload.get("products", [])


def load_llm_settings() -> dict:
    return {
        "enabled": (os.environ.get("QUOTE_PARSER_LLM", "0") or "0").strip().lower() in ("1", "true", "yes", "on"),
        "api_key": (os.environ.get("OPENAI_API_KEY", "") or "").strip(),
        "base_url": (os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") or "").strip().rstrip("/"),
        "model": (os.environ.get("OPENAI_MODEL", "gpt-4o-mini") or "").strip(),
    }
