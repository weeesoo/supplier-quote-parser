"""The data that moves through the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LineItem:
    sku: str
    name: str
    unit_label: str          # the unit exactly as the supplier wrote it
    basis_kg: float          # how many kg one priced unit covers
    price: float             # per priced unit, in the quote currency
    moq: float | None = None
    lead_time_days: int | None = None
    origin: str = ""
    pack_note: str = ""
    cbm_per_unit: float | None = None
    category: str = "default"
    source_row: int = 0

    @property
    def price_per_kg(self) -> float:
        return self.price / self.basis_kg if self.basis_kg else 0.0


@dataclass
class Quote:
    supplier: str
    currency: str
    incoterm: str
    source: Path
    items: list[LineItem] = field(default_factory=list)
    valid_until: str = ""
    warnings: list[str] = field(default_factory=list)
    confidence: float = 1.0


@dataclass
class Assumptions:
    """What the buyer knows about their own shipment, not what the supplier quoted."""

    base_currency: str = "EGP"
    fx_rates: dict[str, float] = field(default_factory=dict)      # 1 unit of currency -> base
    order_kg: float = 5000.0
    freight_per_cbm_usd: float = 120.0
    freight_per_kg_usd: float = 0.55
    insurance_pct: float = 0.005
    clearance_fee: float = 18000.0
    inland_fee: float = 4500.0
    inspection_fee: float = 2500.0
    losses_pct: float = 0.02
    duty_default: float = 0.05
    duty_by_category: dict[str, float] = field(default_factory=dict)
    usd_to_base: float = 1.0


@dataclass
class LandedCost:
    exw_per_kg: float
    freight_per_kg: float
    insurance_per_kg: float
    duty_per_kg: float
    fixed_per_kg: float
    losses_per_kg: float

    @property
    def total_per_kg(self) -> float:
        return (
            self.exw_per_kg
            + self.freight_per_kg
            + self.insurance_per_kg
            + self.duty_per_kg
            + self.fixed_per_kg
            + self.losses_per_kg
        )


@dataclass
class Offer:
    quote: Quote
    item: LineItem
    landed: LandedCost
    landed_per_carton: float
    rank: int = 0
    delta_pct: float = 0.0          # versus the best offer in the group

    @property
    def supplier(self) -> str:
        return self.quote.supplier

    @property
    def landed_per_kg(self) -> float:
        return self.landed.total_per_kg


@dataclass
class ProductGroup:
    key: str
    name: str
    name_ar: str
    offers: list[Offer] = field(default_factory=list)
    matched_by: str = "fuzzy"

    @property
    def best(self) -> Offer | None:
        return self.offers[0] if self.offers else None

    @property
    def worst(self) -> Offer | None:
        return self.offers[-1] if self.offers else None

    @property
    def savings_per_kg(self) -> float:
        if len(self.offers) < 2:
            return 0.0
        return self.offers[-1].landed_per_kg - self.offers[0].landed_per_kg
