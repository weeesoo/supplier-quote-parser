"""Landed cost per unit: what the goods really cost once they reach your warehouse.

The supplier only quotes the goods. Freight, insurance, duty, clearance, inland
transport and spoilage all land on the same kilogram, so they are added here
instead of in a spreadsheet.
"""

from __future__ import annotations

from quote_parser.models import Assumptions, LandedCost, LineItem, Quote

# Incoterms where the seller pays the main carriage.
FREIGHT_INCLUDED_TERMS = {"CIF", "CFR", "CPT", "CIP", "DAP", "DDP"}


def compute_landed(
    item: LineItem,
    quote: Quote,
    assumptions: Assumptions,
    category: str = "default",
) -> LandedCost:
    rates = assumptions.fx_rates or {}
    quote_rate = rates.get(quote.currency)
    if quote_rate is None:
        raise KeyError(
            f"no FX rate for {quote.currency} in the assumptions file. "
            f"Known rates: {', '.join(sorted(rates)) or 'none'}"
        )
    usd_rate = rates.get("USD", assumptions.usd_to_base or 1.0)

    exw = item.price_per_kg * quote_rate

    # Under CIF/CFR/CPT/CIP/DAP the seller already paid the main carriage, and
    # under DDP they paid the duty too. Charging them again would make the
    # landed cost of the wrong supplier look cheapest.
    incoterm = (quote.incoterm or "").upper()
    freight_included = incoterm in FREIGHT_INCLUDED_TERMS
    duty_included = incoterm == "DDP"

    if freight_included:
        freight = 0.0
    elif item.cbm_per_unit:
        freight = item.cbm_per_unit * assumptions.freight_per_cbm_usd * usd_rate / item.basis_kg
    else:
        freight = assumptions.freight_per_kg_usd * usd_rate

    insurance = (exw + freight) * assumptions.insurance_pct
    cif = exw + freight + insurance

    duty_rate = 0.0 if duty_included else assumptions.duty_by_category.get(category, assumptions.duty_default)
    duty = cif * duty_rate

    fixed_total = assumptions.clearance_fee + assumptions.inland_fee + assumptions.inspection_fee
    fixed = fixed_total / assumptions.order_kg if assumptions.order_kg else 0.0

    losses_pct = max(0.0, min(assumptions.losses_pct, 0.5))
    losses = (cif + duty) * losses_pct / (1 - losses_pct) if losses_pct else 0.0

    return LandedCost(
        exw_per_kg=round(exw, 4),
        freight_per_kg=round(freight, 4),
        insurance_per_kg=round(insurance, 4),
        duty_per_kg=round(duty, 4),
        fixed_per_kg=round(fixed, 4),
        losses_per_kg=round(losses, 4),
    )


def landed_per_carton(item: LineItem, landed: LandedCost) -> float:
    return round(landed.total_per_kg * item.basis_kg, 2)


def describe_assumptions(assumptions: Assumptions) -> list[str]:
    rates = ", ".join(
        f"1 {code} = {value:g} {assumptions.base_currency}" for code, value in sorted(assumptions.fx_rates.items())
    )
    duty_overrides = (
        ", overrides: " + ", ".join(f"{key} {value * 100:g}%" for key, value in assumptions.duty_by_category.items())
        if assumptions.duty_by_category
        else ""
    )
    return [
        f"base currency {assumptions.base_currency}",
        f"fx rates: {rates}",
        f"order size {assumptions.order_kg:,.0f} kg per product line",
        f"freight {assumptions.freight_per_kg_usd:g} USD/kg, or {assumptions.freight_per_cbm_usd:g} USD per CBM when the quote gives volume",
        f"insurance {assumptions.insurance_pct * 100:g}% of CIF",
        f"duty {assumptions.duty_default * 100:g}% default{duty_overrides}",
        f"clearance {assumptions.clearance_fee:,.0f} + inland {assumptions.inland_fee:,.0f} + inspection {assumptions.inspection_fee:,.0f} per shipment, spread over the order",
        f"spoilage and shrinkage {assumptions.losses_pct * 100:g}%",
    ]
