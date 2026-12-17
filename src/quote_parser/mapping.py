"""Find the header row and map its columns to fields, in Arabic or English."""

from __future__ import annotations

from dataclasses import dataclass, field

from quote_parser.normalize import detect_currency, normalize, parse_number

FIELD_ALIASES: dict[str, list[str]] = {
    "sku": ["كود الصنف", "كود المنتج", "كود", "رمز الصنف", "رمز", "item code", "product code", "sku", "code", "ref"],
    "name": ["اسم الصنف", "اسم المنتج", "وصف الصنف", "بيان الصنف", "الصنف", "المنتج", "البيان", "الوصف", "product name", "item name", "description", "product", "item", "goods"],
    "unit": ["وحدة القياس", "الوحدة", "العبوة", "unit of measure", "uom", "unit", "pack type"],
    "pack": [
        "وزن الكرتونة", "الوزن الصافي", "الوزن (كجم)", "الوزن", "كمية الكرتونة", "صافي الوزن",
        "net weight", "gross weight", "pack size", "weight (kg)", "weight", "kg per carton", "pack",
    ],
    "price": [
        "سعر الوحدة (ج.م)", "سعر الوحدة", "سعر الكيلو", "سعر الطن", "سعر الكرتونة", "السعر",
        "unit price", "price per kg", "price per ton", "price per carton", "price",
    ],
    "currency": ["العملة", "currency", "curr"],
    "moq": ["أقل كمية", "اقل كمية", "الحد الأدنى", "أدنى كمية", "min order", "minimum order", "moq"],
    "lead": ["مدة التوريد", "مدة التسليم", "زمن التوريد", "lead time", "delivery time", "delivery"],
    "origin": ["بلد المنشأ", "بلد المنشا", "المنشأ", "country of origin", "origin"],
    "cbm": ["حجم الكرتونة", "الحجم", "cbm", "volume"],
}

# Price headers that change what one unit means.
PRICE_BASIS = (
    ("سعر الطن", 1000.0),
    ("price per ton", 1000.0),
    ("سعر الكيلو", 1.0),
    ("price per kg", 1.0),
    ("سعر الكرتونة", None),
    ("price per carton", None),
)

_ALIAS_LOOKUP: list[tuple[str, str]] = sorted(
    (
        (normalize(alias), canonical)
        for canonical, aliases in FIELD_ALIASES.items()
        for alias in aliases
        if normalize(alias)
    ),
    key=lambda pair: len(pair[0]),
    reverse=True,
)


@dataclass
class ColumnMap:
    header_row: int
    fields: dict[str, int] = field(default_factory=dict)
    price_basis_kg: float | None = None
    currency_hint: str | None = None

    def cell(self, row: list[str], name: str) -> str:
        index = self.fields.get(name)
        if index is None or index >= len(row):
            return ""
        return row[index]

    @property
    def is_usable(self) -> bool:
        return "name" in self.fields and "price" in self.fields


def _match_field(cell: str) -> str | None:
    normalized = normalize(cell)
    if not normalized:
        return None
    for alias, canonical in _ALIAS_LOOKUP:
        if normalized == alias or alias in normalized:
            return canonical
    return None


def header_score(text: str) -> int:
    """How many distinct fields this line looks like a header for."""
    normalized = normalize(text)
    found = set()
    for alias, canonical in _ALIAS_LOOKUP:
        if alias and alias in normalized:
            found.add(canonical)
    return len(found)


def detect_header(rows: list[list[str]], max_scan: int = 25) -> ColumnMap | None:
    """Pick the row that names the most fields, then map its columns."""
    best: ColumnMap | None = None
    best_score = 0
    for index, row in enumerate(rows[:max_scan]):
        fields: dict[str, int] = {}
        for column, cell in enumerate(row):
            canonical = _match_field(cell)
            if canonical and canonical not in fields:
                fields[canonical] = column
        score = len(fields)
        if score > best_score:
            best_score = score
            best = ColumnMap(header_row=index, fields=fields)
    if best is None or best_score < 2 or not best.is_usable:
        return None

    price_header = ""
    if "price" in best.fields:
        column = best.fields["price"]
        header_row = rows[best.header_row]
        if column < len(header_row):
            price_header = header_row[column]
    for marker, basis in PRICE_BASIS:
        if normalize(marker) in normalize(price_header):
            best.price_basis_kg = basis
            break

    header_text = " ".join(rows[best.header_row])
    best.currency_hint = detect_currency(header_text)
    return best


def rows_after_header(rows: list[list[str]], column_map: ColumnMap) -> list[tuple[int, list[str]]]:
    return [(index, row) for index, row in enumerate(rows) if index > column_map.header_row]
