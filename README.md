# supplier-quote-parser

Read Arabic and English supplier quotes in PDF, Excel or CSV and get one comparison table with the real landed cost per unit.

## The problem

An importer comparing four suppliers on one order is really comparing four different documents: a Saudi PDF priced per carton in riyals, a Dubai sheet per carton in dirhams with CIF already inside, an Egyptian sheet in pounds, and a supplier emailing a CSV priced per kilo in dollars. Turning that into a decision means converting currencies, unpacking cartons into kilos, adding freight, duty and clearance, and doing it again when one supplier revises a price. Done by hand in Excel it takes two to three hours per order and the mistakes are expensive: one missed incoterm difference or one wrong pack size moves the "cheapest" supplier to third place.

## What it does

- Reads `.xlsx`, `.csv` and `.pdf` quotes with Arabic or English headers, and maps columns by name, not by position.
- Normalises what Arabic does to data: alef and ta-marbuta variants, Arabic-Indic digits, `٫` decimals, `كرتونة / كراتين / صندوق` for the same unit, `ج.م / جنيه / EGP` for the same currency.
- Converts every quote to one base unit (price per kg) using the pack size, the carton weight or the price basis in the header (`سعر الطن` means per 1,000 kg).
- Adds landed cost: freight (weight or CBM), insurance, duty by category, clearance and inland fees spread over the order, and a spoilage allowance.
- Respects the incoterm: under CIF/CFR/CPT/DAP the seller already paid the freight, under DDP they paid the duty too, so neither is charged twice.
- Matches the same product across suppliers, in both languages, through an optional catalog, then ranks every offer and shows the gap to the best one.
- Writes `comparison.csv`, `comparison.xlsx` (right-to-left, best offer highlighted), `comparison.html` and `report.md`.

Real output from the bundled demo:

```
Black pepper, whole   شركة الرياض للتوابل   520.00 SAR / كرتونة   336.70   **350.29**   0.0%
Black pepper, whole   Gulf Trading Co. FZE  640.00 AED / carton   337.92   **358.47**  +2.3%
Black pepper, whole   Delta Foods LLC         6.90 USD / kg       334.65   **382.95**  +9.3%
Black pepper, whole   شركة النيل للتوابل     8,750.00 EGP / كرتونة  350.00   **399.01** +13.9%
```

The lowest quoted price per kilo (Delta, 334.65) lands 9.3% above the best offer, because Delta quotes EXW and the buyer pays the freight. That is the whole point of the tool.

## How it works

1. **Read** (`readers.py`). Excel and CSV give exact cells. A PDF has no table, only glyphs with coordinates, so the reader groups words into lines, finds the header line by scoring it against known column names, splits it into cells by gaps, and assigns each data word to a column band. Many PDF writers store Arabic in visual order, so the reader detects that once per document by scoring the text against a small Arabic lexicon, then reverses each Arabic run back to logical order.
2. **Normalise** (`normalize.py`). Numbers in three conventions, units and currencies in two languages, comparison keys that ignore word order and letter variants.
3. **Map** (`mapping.py`). Longest-alias-first header matching in Arabic and English, plus the price basis (`سعر الطن` → 1,000 kg) and the currency hint from the header.
4. **Extract** (`extract.py`). Supplier, currency, incoterm, validity and line items, with a confidence score and a warning for every row it had to skip.
5. **Price** (`landed.py`). The landed cost stack, with incoterm-aware freight and duty.
6. **Compare** (`compare.py`). Catalog matching first (Arabic and English aliases to one product id), fuzzy token matching as a fallback, then ranking and deltas.
7. **Write** (`output.py`). CSV with a BOM so Excel opens Arabic correctly, an Excel workbook with an RTL sheet and the best offer highlighted, an RTL HTML page, and a markdown report with the assumptions spelled out.

```
src/quote_parser/
  cli.py        demo / parse / inspect
  readers.py    xlsx, csv, pdf -> grid of cells
  mapping.py    header detection and column mapping
  extract.py    grid -> Quote with line items
  normalize.py  Arabic/English text, numbers, units, currencies
  landed.py     landed cost per unit
  compare.py    product matching and ranking
  output.py     csv, xlsx, html, markdown
  models.py     dataclasses
```

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
python -m quote_parser demo
```

That parses the four sample quotes in `examples/quotes` and writes the comparison to `out/`. If you would rather not install the package, `PYTHONPATH=src python3 -m quote_parser demo` works the same way (it still needs openpyxl and pdfplumber). For your own files:

```bash
python -m quote_parser parse --quotes ~/quotes --assumptions examples/assumptions.json --catalog examples/products.json
```

Requires Python 3.10+. Dependencies: `openpyxl` for Excel and `pdfplumber` for PDF; both are declared in `pyproject.toml`.

## Runs without keys

There is nothing to key. Parsing is deterministic code: no model reads the quote, so the same file always produces the same table. `python -m quote_parser demo` runs end to end on the bundled samples with no account, no key and no network.

An optional LLM pass exists for badly broken PDFs (`QUOTE_PARSER_LLM=1` plus `OPENAI_API_KEY` in `.env`), and it is off by default. When it is off, nothing calls out and nothing changes. If a file cannot be read, `inspect` shows exactly what the reader saw, so you can fix the file or the header instead of guessing.

## Business value

The buyer is an importer, a distributor, or a procurement team that buys the same categories every month: food and spices, packaging, spare parts, building materials. What it saves is the two to three hours per order that someone spends rebuilding the same spreadsheet, plus the errors that spreadsheet hides. On the demo order (five products, five tonnes each) the gap between the best and worst offer is about 1 million EGP, and the single most important finding, that the cheapest quoted price is not the cheapest landed cost, is the one a tired spreadsheet misses. It also gives the buyer something to send back to a supplier: the breakdown per kilogram, with every fee named, is a negotiating document, not just a report.

## النسخة العربية

**المشكلة:** اللي بيستورد بيقارن ٤ عروض من ٤ موردين، وكل عرض بلغة وعملة ووحدة مختلفة: واحد بالريال للكرتونة، وواحد بالدرهم والسعر شامل الشحن، وواحد بالجنيه، وواحد بالدولار للكيلو. تحويل العملات وفك الكرتونة للكيلو وإضافة الشحن والجمارك والتخليص بياخد من ساعتين لتلات ساعات لكل طلب، والغلطة الواحدة في سعر الصرف أو وزن الكرتونة أو شرط التسليم بتخلي "الأرخص" يطلع هو التالت.

**بيعمل إيه:** بيقرا عروض الأسعار بالعربي والإنجليزي من Excel وPDF وCSV، وبيعرف الأعمدة من أسمائها مش من مكانها. بيوحّد الأرقام والوحدات والعملات (كرتونة/كراتين/صندوق، ج.م/جنيه/EGP، الأرقام العربية)، وبيحوّل كل حاجة لسعر الكيلو، وبيضيف الشحن والتأمين والجمارك والتخليص والهالك، وبيحترم شرط التسليم: CIF معناه إن الشحن مدفوع خلاص، وDDP معناه إن الجمارك مدفوعة، فمش بيتحسبوا مرتين. بعد كده بيجمع نفس الصنف من كل الموردين ويرتّبهم ويكتب الفرق بين كل عرض والأفضل.

**بيشتغل من غير مفاتيح:** مفيش أي مفتاح مطلوب. التحليل كود ثابت، يعني نفس الملف بيدي نفس النتيجة كل مرة، والأمر `demo` بيشتغل كامل على العروض النموذجية من غير إنترنت. فيه اختيار اختياري لاستخدام موديل لغوي في ملفات PDF التالفة، ومقفول افتراضياً.

**قيمته للبيزنس:** اللي بيدفع مستورد أو مدير مشتريات بيشتري نفس الأصناف كل شهر. اللي بيتوفّر هو ساعتين لتلات ساعات لكل طلب، وأهم من الوقت الفرق اللي الجدول اليدوي بيضيّعه: في الطلب النموذجي الفرق بين أحسن عرض وأوحش عرض حوالي مليون جنيه، وأهم استنتاج إن أرخص سعر معلن مش أرخص تكلفة واصلة. وكمان بيطلع للمورد ورقة تفاوض: كل بند متكلف بالكيلو ومكتوب فيه كل رسم.

## License

MIT - see [LICENSE](LICENSE).
