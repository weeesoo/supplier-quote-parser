"""Regenerate the sample quotes in examples/quotes.

Development helper only: the generated files are committed, so a client never
runs this. The PDF fixture needs LibreOffice (soffice) on PATH, because that is
the easiest way to produce a PDF with properly shaped Arabic.
"""

from __future__ import annotations

import csv
import shutil
import subprocess
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
QUOTES = ROOT / "examples" / "quotes"


def write_xlsx_nile() -> Path:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "عرض سعر"
    sheet.sheet_view.rightToLeft = True
    rows = [
        ["شركة النيل للتوابل والبهارات"],
        ["عرض سعر - ديسمبر 2026"],
        ["العملة: جنيه مصري | الشروط: FOB الإسكندرية | صلاحية العرض: 30/12/2026"],
        [],
        ["كود الصنف", "اسم الصنف", "الوحدة", "الوزن (كجم)", "سعر الوحدة (ج.م)", "أقل كمية", "مدة التوريد"],
        ["SP-001", "فلفل أسود حبة", "كرتونة", 25, 8750.00, 40, "30 يوم"],
        ["SP-002", "كمون مطحون", "كرتونة", 25, 6000.00, 40, "30 يوم"],
        ["SP-003", "قرفة عيدان", "كرتونة", 20, 4400.00, 50, "21 يوم"],
        ["SP-004", "زنجبيل مطحون", "كرتونة", 20, 3600.00, 50, "21 يوم"],
        ["SP-005", "كركم مطحون", "كرتونة", 25, 3250.00, 40, "30 يوم"],
        [],
        ["الإجمالي قبل الضريبة", "", "", "", 25850.00, "", ""],
        ["الأسعار سارية حتى 30/12/2026. الشحن على حساب المشتري."],
    ]
    for row in rows:
        sheet.append(row)
    sheet.column_dimensions["B"].width = 24
    path = QUOTES / "supplier_a_nile_spices.xlsx"
    workbook.save(str(path))
    return path


def write_xlsx_gulf() -> Path:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Quotation"
    rows = [
        ["Gulf Trading Co. FZE"],
        ["Quotation GT-2026-114 - spices and seasonings"],
        ["Currency: AED | Terms: CIF Jebel Ali | Valid until: 28/12/2026"],
        [],
        ["Item code", "Description", "Unit", "Carton weight (kg)", "Carton volume (CBM)", "Unit price (AED)", "MOQ (cartons)", "Lead time (days)"],
        ["GT-1101", "Black pepper whole", "carton", 25, 0.062, 640.00, 40, 18],
        ["GT-1102", "Cumin ground", "carton", 25, 0.058, 455.00, 40, 18],
        ["GT-1103", "Cinnamon sticks", "carton", 20, 0.055, 333.00, 50, 21],
        ["GT-1104", "Ginger ground", "carton", 20, 0.052, 273.00, 50, 21],
        ["GT-1105", "Turmeric ground", "carton", 25, 0.056, 246.00, 40, 18],
        [],
        ["Total", "", "", "", "", 1947.00, "", ""],
        ["Prices CIF Jebel Ali, freight and insurance included."],
    ]
    for row in rows:
        sheet.append(row)
    sheet.column_dimensions["B"].width = 26
    path = QUOTES / "supplier_b_gulf_trading.xlsx"
    workbook.save(str(path))
    return path


def write_csv_delta() -> Path:
    path = QUOTES / "supplier_c_delta_foods.csv"
    rows = [
        ["Supplier", "Delta Foods LLC"],
        ["Quotation", "DF-2026-77"],
        ["Currency", "USD"],
        ["Terms", "EXW Alexandria"],
        ["Valid until", "05/01/2027"],
        [],
        ["Item code", "Description", "Unit", "Net weight (kg)", "Price per kg (USD)", "MOQ (kg)", "Lead time"],
        ["DF-101", "Black pepper whole", "kg", "", "6.90", "1000", "14 days"],
        ["DF-102", "Cumin ground", "kg", "", "4.70", "1000", "14 days"],
        ["DF-103", "Cinnamon sticks", "kg", "", "4.30", "1000", "21 days"],
        ["DF-104", "Ginger ground", "kg", "", "3.60", "1000", "21 days"],
        ["DF-105", "Turmeric ground", "kg", "", "2.50", "1000", "14 days"],
        [],
        ["Prices EXW Alexandria warehouse, packing included."],
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows(rows)
    return path


PDF_HTML = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
body {{ font-family: "Noto Naskh Arabic", serif; font-size: 11pt; color: #111; }}
p.spacer {{ font-size: 1pt; margin: 0; color: #ffffff; }}
p.brand {{ font-size: 14pt; font-weight: bold; margin: 0 0 6pt 0; }}
p.meta {{ font-size: 9.5pt; color: #444; margin: 0 0 14pt 0; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 0.6pt solid #444; padding: 4pt 5pt; text-align: right; }}
th {{ background: #e8e8e8; font-weight: bold; }}
</style></head>
<body>
<p class="spacer">&nbsp;</p>
<p class="brand">شركة الرياض للتوابل - عرض سعر</p>
<p class="meta">رقم العرض: RS-2026-318 &nbsp;|&nbsp; العملة: ريال سعودي &nbsp;|&nbsp; الشروط: DDP الرياض &nbsp;|&nbsp; صلاحية العرض: 20/12/2026</p>
<table>
<tr><th>كود الصنف</th><th>اسم الصنف</th><th>الوحدة</th><th>الوزن (كجم)</th><th>سعر الوحدة (ر.س)</th><th>أقل كمية</th></tr>
<tr><td>RS-201</td><td>فلفل أسود حبة</td><td>كرتونة</td><td>20</td><td>520.00</td><td>50</td></tr>
<tr><td>RS-202</td><td>كمون مطحون</td><td>كرتونة</td><td>20</td><td>350.00</td><td>50</td></tr>
<tr><td>RS-203</td><td>قرفة عيدان</td><td>كرتونة</td><td>20</td><td>330.00</td><td>50</td></tr>
<tr><td>RS-205</td><td>كركم مطحون</td><td>كرتونة</td><td>20</td><td>190.00</td><td>50</td></tr>
</table>
<p class="meta">الأسعار تشمل الشحن والتخليص والرسوم الجمركية حتى مخزن الرياض. غير متوفر: زنجبيل مطحون.</p>
</body></html>
"""


def write_pdf_riyadh() -> Path:
    html_path = QUOTES / "_riyadh_source.html"
    html_path.write_text(PDF_HTML, encoding="utf-8")
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise SystemExit("LibreOffice (soffice) is needed to regenerate the PDF fixture")
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(QUOTES), str(html_path)],
        check=True,
        capture_output=True,
    )
    produced = QUOTES / "_riyadh_source.pdf"
    target = QUOTES / "supplier_d_riyadh.pdf"
    if produced.exists():
        produced.replace(target)
    html_path.unlink(missing_ok=True)
    return target


if __name__ == "__main__":
    QUOTES.mkdir(parents=True, exist_ok=True)
    for maker in (write_xlsx_nile, write_xlsx_gulf, write_csv_delta, write_pdf_riyadh):
        print("wrote", maker())
