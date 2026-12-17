"""Read one quote file into a Quote with priced line items."""

from __future__ import annotations

import re
from pathlib import Path

from quote_parser.mapping import detect_header, rows_after_header
from quote_parser.models import LineItem, Quote
from quote_parser.normalize import (
    clean,
    detect_currency,
    detect_unit,
    kg_per_unit,
    normalize,
    parse_number,
    unit_label,
)
from quote_parser.readers import Grid, read_grid

TOTAL_MARKERS = (
    "اجمالي", "الإجمالي", "المجموع", "النهائي", "ضريبة", "خصم", "خصومات",
    "total", "subtotal", "grand total", "vat", "tax", "discount", "terms", "شروط", "ملاحظات", "notes",
)

SUPPLIER_HINTS = ("شركة", "مؤسسة", "مصنع", "مورد", "المورد", "company", "trading", "supplier", "factory", "llc", "co.")

INCOTERMS = ("EXW", "FCA", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DDP")
ARABIC_INCOTERMS = {
    "تسليم ارض المصنع": "EXW",
    "تسليم على ظهر السفينة": "FOB",
    "التسليم في ميناء الوصول": "CIF",
    "تسليم مدفوع الرسوم": "DDP",
}

_DATE = re.compile(r"\b(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})\b")


class ExtractError(RuntimeError):
    """Raised when a file is readable but is not a quote we can map."""


def _header_area(rows: list[list[str]], header_row: int) -> list[str]:
    cells: list[str] = []
    for row in rows[:header_row]:
        cells.extend(cell for cell in row if cell.strip())
    return cells


def _guess_supplier(rows: list[list[str]], header_row: int, path: Path) -> str:
    for cell in _header_area(rows, header_row):
        lowered = cell.casefold()
        if any(hint in lowered for hint in SUPPLIER_HINTS):
            name = re.sub(r"^(supplier|company|المورد|الشركة)\s*[:\-]?\s*", "", cell, flags=re.IGNORECASE)
            name = re.sub(
                r"^(عرض سعر|quotation|quote|price list|قائمة أسعار)\s*(من|from)?\s*[:\-]?\s*",
                "",
                name,
                flags=re.IGNORECASE,
            )
            name = re.sub(
                r"\s*[-–—|]?\s*(عرض سعر|عرض أسعار|quotation|quote|price list|قائمة أسعار).*$",
                "",
                name,
                flags=re.IGNORECASE,
            )
            name = re.split(r"\s*[-–—|]\s*", name)[0]
            if len(name.strip()) > 2:
                return clean(name)
    stem = path.stem.replace("_", " ").replace("-", " ").strip()
    return stem.title() if stem else path.name


def _guess_incoterm(cells: list[str]) -> str:
    joined = " ".join(cells)
    for term in INCOTERMS:
        if re.search(rf"\b{term}\b", joined):
            return term
    normalized = normalize(joined)
    for phrase, term in ARABIC_INCOTERMS.items():
        if normalize(phrase) in normalized:
            return term
    return ""


def _guess_validity(cells: list[str]) -> str:
    for cell in cells:
        match = _DATE.search(cell)
        if match:
            return match.group(1)
    return ""


def parse_lead_time(value: str) -> int | None:
    """'30 يوم', '3-4 weeks', 'أسبوعين', '10 days' -> days."""
    text = normalize(value)
    if not text:
        return None
    if "اسبوعين" in text:
        return 14
    if any(marker in text for marker in ("شهر", "شهور", "اشهر", "month")):
        number = parse_number(text) or 1
        return int(number * 30)
    numbers = [parse_number(part) for part in re.findall(r"\d+(?:[.,]\d+)?", text)]
    numbers = [number for number in numbers if number]
    if not numbers:
        return None
    days = max(numbers)
    if any(marker in text for marker in ("اسبوع", "اسابيع", "week")):
        days *= 7
    return int(days)


def _is_total_row(name: str) -> bool:
    normalized = normalize(name)
    return any(normalize(marker) in normalized for marker in TOTAL_MARKERS)


def extract_quote(grid: Grid, assumptions_currency: str = "EGP", allow_llm: bool = True) -> Quote:
    column_map = detect_header(grid.rows)
    if column_map is None and allow_llm:
        # Optional last resort for a file whose header we cannot recognise.
        from quote_parser import llm

        rebuilt = llm.grid_from_text(grid.text())
        if rebuilt:
            retry = Grid(rows=rebuilt, kind=grid.kind, source=grid.source, notes=grid.notes + ["header rebuilt by the LLM fallback"])
            return extract_quote(retry, assumptions_currency=assumptions_currency, allow_llm=False)
    if column_map is None:
        raise ExtractError(
            f"{grid.source.name}: could not find a header row with a product name and a price column. "
            "Run 'inspect' to see what was read, or rename the columns to names such as "
            "'اسم الصنف' and 'سعر الوحدة'."
        )

    header_cells = _header_area(grid.rows, column_map.header_row)
    warnings: list[str] = list(grid.notes)

    currency = column_map.currency_hint
    if not currency and "currency" in column_map.fields:
        for _index, row in rows_after_header(grid.rows, column_map):
            found = detect_currency(column_map.cell(row, "currency"))
            if found:
                currency = found
                break
    if not currency:
        for cell in header_cells:
            found = detect_currency(cell)
            if found:
                currency = found
                break
    if not currency:
        currency = assumptions_currency
        warnings.append(f"no currency in the file; assumed {assumptions_currency}")

    quote = Quote(
        supplier=_guess_supplier(grid.rows, column_map.header_row, grid.source),
        currency=currency,
        incoterm=_guess_incoterm(header_cells),
        valid_until=_guess_validity(header_cells),
        source=grid.source,
        warnings=warnings,
    )

    candidates = 0
    for row_index, row in rows_after_header(grid.rows, column_map):
        name = clean(column_map.cell(row, "name"))
        price_text = column_map.cell(row, "price")
        if not name and not price_text:
            continue
        # A totals or terms row is not a product, whatever column its number landed in.
        if _is_total_row(" ".join(row)):
            continue
        candidates += 1
        if not name:
            warnings.append(f"row {row_index + 1}: no product name, skipped")
            continue
        price = parse_number(price_text)
        if price is None or price <= 0:
            warnings.append(f"row {row_index + 1}: '{name}' has no readable price, skipped")
            continue

        raw_unit = column_map.cell(row, "unit")
        pack = parse_number(column_map.cell(row, "pack"))
        unit = detect_unit(raw_unit) or detect_unit(name)
        basis = column_map.price_basis_kg or kg_per_unit(unit, pack)
        if basis <= 0:
            warnings.append(f"row {row_index + 1}: '{name}' has no usable pack size, assumed 1 kg")
            basis = 1.0

        quote.items.append(
            LineItem(
                sku=clean(column_map.cell(row, "sku")),
                name=name,
                unit_label=unit_label(unit, pack, raw_unit),
                basis_kg=basis,
                price=price,
                moq=parse_number(column_map.cell(row, "moq")),
                lead_time_days=parse_lead_time(column_map.cell(row, "lead")),
                origin=clean(column_map.cell(row, "origin")),
                pack_note=f"{pack:g} kg" if pack else "",
                cbm_per_unit=parse_number(column_map.cell(row, "cbm")),
                source_row=row_index + 1,
            )
        )

    if not quote.items:
        raise ExtractError(f"{grid.source.name}: the header was found but no priced rows were read")

    quote.confidence = round(len(quote.items) / max(candidates, 1), 2)
    if quote.confidence < 1.0:
        warnings.append(f"{len(quote.items)} of {candidates} data rows were usable")
    return quote


def extract_file(path: Path, assumptions_currency: str = "EGP") -> Quote:
    return extract_quote(read_grid(path), assumptions_currency=assumptions_currency)
