"""Write the comparison as CSV, Excel, markdown and HTML."""

from __future__ import annotations

import csv
from pathlib import Path

from quote_parser.landed import describe_assumptions
from quote_parser.models import Assumptions, ProductGroup, Quote

COLUMNS = [
    ("product", "Product"),
    ("product_ar", "الصنف"),
    ("supplier", "Supplier"),
    ("incoterm", "Incoterm"),
    ("currency", "Currency"),
    ("unit", "Quoted unit"),
    ("basis_kg", "kg per unit"),
    ("price_per_unit", "Price per unit"),
    ("exw_per_kg", "Goods per kg"),
    ("freight_per_kg", "Freight per kg"),
    ("duty_per_kg", "Duty per kg"),
    ("fixed_per_kg", "Clearance per kg"),
    ("losses_per_kg", "Losses per kg"),
    ("landed_per_kg", "Landed per kg"),
    ("landed_per_carton", "Landed per carton"),
    ("moq", "MOQ"),
    ("lead_time", "Lead time (days)"),
    ("rank", "Rank"),
    ("delta_pct", "Above best (%)"),
]


def offer_rows(groups: list[ProductGroup], assumptions: Assumptions) -> list[dict]:
    rows: list[dict] = []
    for group in groups:
        for offer in group.offers:
            item, landed, quote = offer.item, offer.landed, offer.quote
            rows.append(
                {
                    "product": group.name,
                    "product_ar": group.name_ar,
                    "supplier": quote.supplier,
                    "incoterm": quote.incoterm or "-",
                    "currency": quote.currency,
                    "unit": item.unit_label,
                    "basis_kg": round(item.basis_kg, 3),
                    "price_per_unit": round(item.price, 2),
                    "exw_per_kg": round(landed.exw_per_kg, 2),
                    "freight_per_kg": round(landed.freight_per_kg, 2),
                    "duty_per_kg": round(landed.duty_per_kg, 2),
                    "fixed_per_kg": round(landed.fixed_per_kg, 2),
                    "losses_per_kg": round(landed.losses_per_kg, 2),
                    "landed_per_kg": round(offer.landed_per_kg, 2),
                    "landed_per_carton": round(offer.landed_per_carton, 2),
                    "moq": int(item.moq) if item.moq else "",
                    "lead_time": item.lead_time_days or "",
                    "rank": offer.rank,
                    "delta_pct": offer.delta_pct,
                }
            )
    return rows


def write_csv(path: Path, groups: list[ProductGroup], assumptions: Assumptions) -> Path:
    rows = offer_rows(groups, assumptions)
    path.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Excel on Windows opens Arabic correctly.
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[key for key, _label in COLUMNS])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key, _label in COLUMNS})
    return path


def write_xlsx(path: Path, groups: list[ProductGroup], assumptions: Assumptions, quotes: list[Quote]) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    rows = offer_rows(groups, assumptions)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Comparison"
    sheet.sheet_view.rightToLeft = True

    header_fill = PatternFill("solid", fgColor="1F3864")
    header_font = Font(color="FFFFFF", bold=True)
    best_fill = PatternFill("solid", fgColor="E2EFDA")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for column, (_key, label) in enumerate(COLUMNS, start=1):
        cell = sheet.cell(row=1, column=column, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    sheet.row_dimensions[1].height = 32

    for row_index, row in enumerate(rows, start=2):
        for column, (key, _label) in enumerate(COLUMNS, start=1):
            cell = sheet.cell(row=row_index, column=column, value=row.get(key, ""))
            cell.border = border
            if key in ("landed_per_kg", "landed_per_carton", "price_per_unit", "exw_per_kg", "freight_per_kg", "duty_per_kg", "fixed_per_kg", "losses_per_kg"):
                cell.number_format = "#,##0.00"
            elif key == "delta_pct":
                cell.number_format = "0.0"
            if row.get("rank") == 1:
                cell.fill = best_fill

    widths = {"product": 30, "product_ar": 26, "supplier": 26, "unit": 16}
    for column, (key, _label) in enumerate(COLUMNS, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = widths.get(key, 14)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(rows) + 1}"
    # Printing: one landscape page wide, header repeated on every page.
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_title_rows = "1:1"

    notes = workbook.create_sheet("Assumptions")
    notes.sheet_view.rightToLeft = True
    notes["A1"] = "Landed cost assumptions"
    notes["A1"].font = Font(bold=True, size=13)
    for offset, line in enumerate(describe_assumptions(assumptions), start=3):
        notes.cell(row=offset, column=1, value=line)
    row = 3 + len(describe_assumptions(assumptions)) + 1
    notes.cell(row=row, column=1, value="Source files").font = Font(bold=True)
    for offset, quote in enumerate(quotes, start=1):
        notes.cell(row=row + offset, column=1, value=quote.source.name)
        notes.cell(row=row + offset, column=2, value=f"{quote.supplier} - {quote.currency} - {quote.incoterm or 'incoterm not stated'}")
    notes.column_dimensions["A"].width = 90
    notes.column_dimensions["B"].width = 50

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(str(path))
    return path


def write_report(path: Path, groups: list[ProductGroup], quotes: list[Quote], assumptions: Assumptions) -> Path:
    currency = assumptions.base_currency
    lines = ["# Supplier comparison", ""]
    lines.append(f"Base currency: **{currency}**. Order size: {assumptions.order_kg:,.0f} kg per product line.")
    lines.append("")
    lines.append("## Quotes read")
    lines.append("")
    lines.append("| File | Supplier | Currency | Incoterm | Items | Confidence |")
    lines.append("|------|----------|----------|----------|-------|------------|")
    for quote in quotes:
        lines.append(
            f"| `{quote.source.name}` | {quote.supplier} | {quote.currency} | {quote.incoterm or '-'} | "
            f"{len(quote.items)} | {quote.confidence:.0%} |"
        )
    lines.append("")
    lines.append("## Best offer per product")
    lines.append("")
    lines.append(f"| Product | Best supplier | Landed per kg | Next best | Saving vs worst |")
    lines.append("|---------|---------------|---------------|-----------|-----------------|")
    for group in groups:
        if not group.best:
            continue
        best = group.best
        next_best = group.offers[1] if len(group.offers) > 1 else None
        next_text = f"{next_best.quote.supplier} +{next_best.delta_pct:.1f}%" if next_best else "single source"
        saving = f"{group.savings_per_kg:,.2f} {currency}/kg" if len(group.offers) > 1 else "-"
        lines.append(
            f"| {group.name} | {best.quote.supplier} ({best.quote.incoterm or 'n/a'}) | "
            f"{best.landed_per_kg:,.2f} {currency} | {next_text} | {saving} |"
        )
    lines.append("")
    total_best = sum((group.best.landed_per_kg if group.best else 0) * assumptions.order_kg for group in groups)
    total_worst = sum((group.worst.landed_per_kg if group.worst else 0) * assumptions.order_kg for group in groups)
    lines.append("## What the comparison is worth")
    lines.append("")
    lines.append(f"- Buying every line at the best offer: **{total_best:,.0f} {currency}**")
    lines.append(f"- Buying every line at the worst offer: **{total_worst:,.0f} {currency}**")
    lines.append(f"- Difference on this order: **{total_worst - total_best:,.0f} {currency}**")
    if groups:
        lines.append(f"- Products with only one supplier: {len([g for g in groups if len(g.offers) == 1])} of {len(groups)}")
    lines.append("")
    lines.append("## Full breakdown")
    lines.append("")
    lines.append(f"| Product | Supplier | Quoted | Per kg | Landed/kg | Above best |")
    lines.append("|---------|----------|--------|--------|-----------|------------|")
    for group in groups:
        for offer in group.offers:
            lines.append(
                f"| {group.name} | {offer.quote.supplier} | {offer.item.price:,.2f} {offer.quote.currency} / {offer.item.unit_label} | "
                f"{offer.landed.exw_per_kg:,.2f} | **{offer.landed_per_kg:,.2f}** | "
                f"{'+' if offer.rank > 1 else ''}{offer.delta_pct:.1f}% |"
            )
    lines.append("")
    lines.append("## Assumptions")
    lines.append("")
    for line in describe_assumptions(assumptions):
        lines.append(f"- {line}")
    lines.append("")
    warnings = [(quote.source.name, warning) for quote in quotes for warning in quote.warnings]
    if warnings:
        lines.append("## Check these")
        lines.append("")
        for source, warning in warnings:
            lines.append(f"- `{source}`: {warning}")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_html(path: Path, groups: list[ProductGroup], assumptions: Assumptions) -> Path:
    currency = assumptions.base_currency
    parts = [
        "<!doctype html>",
        '<html lang="ar" dir="rtl"><head><meta charset="utf-8">',
        "<title>مقارنة عروض الموردين</title>",
        "<style>",
        "body{font-family:'Noto Kufi Arabic','Segoe UI',Tahoma,sans-serif;background:#f7f7f5;color:#1b1b1b;margin:32px}",
        "h1{font-size:22px;margin:0 0 4px}",
        "p.sub{color:#666;margin:0 0 24px;font-size:13px}",
        "table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}",
        "th{background:#1f3864;color:#fff;text-align:right;padding:9px 10px;font-weight:600}",
        "td{border-bottom:1px solid #e6e6e6;padding:8px 10px;text-align:right}",
        "tr.best td{background:#e9f3e6}",
        "td.num{font-variant-numeric:tabular-nums}",
        "caption{text-align:right;font-weight:600;padding:16px 0 8px;font-size:15px}",
        "</style></head><body>",
        "<h1>مقارنة عروض الموردين بالتكلفة الواصلة</h1>",
        (
            '<p class="sub"><span>العملة الأساسية: <bdi>' + currency + "</bdi></span> &middot; "
            f"<span>حجم الطلب: <bdi>{assumptions.order_kg:,.0f}</bdi> كجم لكل صنف</span></p>"
        ),
        "<table>",
        "<tr><th>الصنف</th><th>المورد</th><th>السعر المعلن</th><th>سعر الكيلو</th><th>التكلفة الواصلة/كجم</th><th>الفرق عن الأفضل</th></tr>",
    ]
    for group in groups:
        for offer in group.offers:
            row_class = ' class="best"' if offer.rank == 1 else ""
            name = group.name_ar or group.name
            parts.append(
                f"<tr{row_class}><td>{name}</td><td>{offer.quote.supplier}</td>"
                f"<td class=\"num\">{offer.item.price:,.2f} {offer.quote.currency}</td>"
                f"<td class=\"num\">{offer.landed.exw_per_kg:,.2f}</td>"
                f"<td class=\"num\">{offer.landed_per_kg:,.2f}</td>"
                f"<td class=\"num\">{('—' if offer.rank == 1 else f'{offer.delta_pct:+.1f}%')}</td></tr>"
            )
    parts += ["</table>", "</body></html>"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")
    return path
