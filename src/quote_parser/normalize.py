"""Arabic and English text normalisation, numbers, units and currencies.

This is the module that decides whether two suppliers are quoting the same
product, so it has to be forgiving about how Arabic is typed: alef variants,
ta marbuta, tatweel, Arabic-Indic digits, and the presentation forms that PDF
extraction produces.
"""

from __future__ import annotations

import re
import unicodedata

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"
EXTENDED_ARABIC_INDIC = "۰۱۲۳۴۵۶۷۸۹"
_DIGIT_FOLD = str.maketrans(ARABIC_INDIC + EXTENDED_ARABIC_INDIC, "01234567890123456789")

_DIACRITICS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_BIDI_CONTROLS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_NON_WORD = re.compile(r"[^\w\u0600-\u06ff]+")
_SPACES = re.compile(r"\s+")

_LETTER_FOLD = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ئ": "ي",
        "ؤ": "و",
        "ة": "ه",
        "گ": "ك",
        "پ": "ب",
        "ڤ": "ف",
    }
)

ARABIC_RANGE = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
_ARABIC_RUN = re.compile(
    r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]+"
    r"(?:[ \u00a0]+[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]+)*"
)

# Words that show up in almost every Arabic quote header. Used only to decide
# whether a PDF gave us logical order or visual (reversed) order.
ARABIC_LEXICON = {
    "الصنف", "اسم", "كود", "رمز", "سعر", "السعر", "الوحدة", "وحدة", "الوزن", "وزن",
    "كمية", "الكمية", "اقل", "اكثر", "عملة", "العملة", "شروط", "الشروط", "بلد", "المنشا",
    "منشا", "مدة", "التوريد", "تسليم", "كرتونة", "كرتون", "جنيه", "ريال", "درهم", "دولار",
    "عرض", "سعر", "فاتورة", "بيان", "وصف", "الوصف", "من", "في", "على", "الى", "مع", "عن",
    "هذا", "هذه", "الاجمالي", "اجمالي", "ضريبة", "خصم", "صافي", "تاريخ", "صلاحية",
    "فلفل", "كمون", "قرفة", "زنجبيل", "كركم", "اسود", "مطحون", "حبة", "عيدان",
    "شركة", "مؤسسة", "مصنع", "توريد", "طلب", "عرض سعر", "كيلو", "كجم", "طن",
}


def strip_bidi(text: str) -> str:
    return _BIDI_CONTROLS.sub("", text)


def strip_diacritics(text: str) -> str:
    return _DIACRITICS.sub("", text)


_CID = re.compile(r"\(cid:\d+\)")


def clean(text: str) -> str:
    """Display-safe cleanup: keep the text as written, drop invisible junk."""
    text = _CID.sub("", text or "")
    text = strip_bidi(text)
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ")
    return _SPACES.sub(" ", text).strip()


def normalize(text: str) -> str:
    """Comparison key: folded letters, ASCII digits, no punctuation."""
    folded = strip_diacritics(unicodedata.normalize("NFKC", text or ""))
    folded = strip_bidi(folded).translate(_DIGIT_FOLD).translate(_LETTER_FOLD).casefold()
    folded = _NON_WORD.sub(" ", folded)
    return _SPACES.sub(" ", folded).strip()


def match_key(text: str) -> str:
    """Token key for product matching: sorted tokens, so word order stops mattering."""
    tokens = [token for token in normalize(text).split() if token not in STOPWORDS]
    return " ".join(sorted(tokens))


STOPWORDS = {
    "ال", "و", "او", "من", "في", "على", "مع", "the", "and", "of", "per", "for", "kg",
    "كجم", "كيلو", "الوزن", "وزن", "صنف", "الصنف", "نوع", "درجة",
}


def has_arabic(text: str) -> bool:
    return bool(ARABIC_RANGE.search(text or ""))


def arabic_ratio(text: str) -> float:
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for char in letters if ARABIC_RANGE.match(char)) / len(letters)


def reverse_arabic_runs(text: str) -> str:
    """Flip a string drawn in visual order back to logical order.

    PDF writers that lay glyphs out left-to-right hand us each Arabic run
    backwards, and the runs themselves in reverse sequence. Numbers and Latin
    words must stay as they are.
    """
    if not has_arabic(text):
        return text
    parts = _ARABIC_RUN.split(text)
    runs = _ARABIC_RUN.findall(text)
    sequence: list[tuple[bool, str]] = []
    for index, part in enumerate(parts):
        if part.strip():
            sequence.append((False, part))
        if index < len(runs):
            sequence.append((True, runs[index]))
    sequence.reverse()
    rebuilt = "".join(value[::-1] if is_arabic else value for is_arabic, value in sequence)
    rebuilt = re.sub(r"(?<=[\u0600-\u06ff])(?=\d)|(?<=\d)(?=[\u0600-\u06ff])", " ", rebuilt)
    return _SPACES.sub(" ", rebuilt).strip()


def lexicon_score(text: str) -> int:
    tokens = normalize(text).split()
    return sum(1 for token in tokens if token in ARABIC_LEXICON)


def looks_reversed(texts: list[str]) -> bool:
    """Decide once per document whether Arabic came out back to front."""
    sample = " ".join(text for text in texts if has_arabic(text))
    if not sample:
        return False
    as_is = lexicon_score(sample)
    flipped = lexicon_score(reverse_arabic_runs(sample))
    return flipped > as_is


# --- numbers -----------------------------------------------------------------

_NUMBER = re.compile(r"-?\d[\d.,\u0660-\u0669\u06f0-\u06f9\u066b\u066c]*")


def parse_number(value) -> float | None:
    """Read a number written the Egyptian, Gulf or European way."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = clean(str(value)).translate(_DIGIT_FOLD).replace("\u066b", ".").replace("\u066c", ",")
    match = _NUMBER.search(text)
    if not match:
        return None
    raw = match.group(0).replace(" ", "")
    negative = raw.startswith("-")
    raw = raw.lstrip("-")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3:
            raw = raw.replace(",", "")          # 1,250 -> 1250
        elif len(parts) > 2:
            raw = raw.replace(",", "")
        else:
            raw = raw.replace(",", ".")          # 12,5 -> 12.5
    elif raw.count(".") > 1:
        raw = raw.replace(".", "")
    try:
        number = float(raw)
    except ValueError:
        return None
    return -number if negative else number


# --- units -------------------------------------------------------------------

UNIT_ALIASES: dict[str, set[str]] = {
    "kg": {"كجم", "كج", "كيلو", "كيلوجرام", "كيلو جرام", "kg", "kgs", "kilo", "kilogram", "kilograms"},
    "ton": {"طن", "طن متري", "tons", "ton", "mt", "tonne", "tonnes"},
    "carton": {"كرتونة", "كرتون", "كراتين", "كارتونة", "صندوق", "صناديق", "carton", "cartons", "ctn", "box", "boxes", "case", "cases"},
    "piece": {"قطعة", "قطع", "حبة", "حبات", "علبة", "علب", "عبوة", "عدد", "pcs", "pc", "piece", "pieces", "unit", "units", "ea"},
    "dozen": {"دستة", "دستات", "dozen", "doz"},
    "liter": {"لتر", "لترات", "liter", "litre", "ltr", "l"},
    "bag": {"شيكارة", "شوال", "كيس", "اكياس", "bag", "bags", "sack"},
}

_UNIT_LOOKUP: dict[str, str] = {}
for canonical, aliases in UNIT_ALIASES.items():
    for alias in aliases:
        _UNIT_LOOKUP[normalize(alias)] = canonical

CURRENCY_ALIASES: dict[str, set[str]] = {
    "EGP": {"egp", "ج.م", "جم", "جنيه", "جنيه مصري", "le", "l.e", "egyptian pound"},
    "SAR": {"sar", "ر.س", "ريال", "ريال سعودي", "sr", "saudi riyal"},
    "AED": {"aed", "د.إ", "درهم", "درهم اماراتي", "dh", "uae dirham"},
    "USD": {"usd", "دولار", "دولار امريكي", "$", "us$", "dollar"},
    "EUR": {"eur", "يورو", "€", "euro"},
    "KWD": {"kwd", "دينار كويتي", "kd"},
    "QAR": {"qar", "ريال قطري", "qr"},
}

_CURRENCY_LOOKUP: dict[str, str] = {}
for code, aliases in CURRENCY_ALIASES.items():
    for alias in aliases:
        _CURRENCY_LOOKUP[normalize(alias)] = code


def _compact(text: str) -> str:
    return re.sub(r"[\s.()]+", "", clean(text).casefold())


_CURRENCY_COMPACT = sorted(
    ((_compact(alias), code) for alias, code in _CURRENCY_LOOKUP.items()),
    key=lambda pair: len(pair[0]),
    reverse=True,
)

_TOKEN_SPLIT = re.compile(r"[\s|,;/]+")


def detect_currency(text: str) -> str | None:
    """Find a currency in free text: EGP, ج.م, ج م, (ر.س), ريال سعودي.

    Short symbols are matched against whole tokens only. "جم" is the Egyptian
    pound, but it also sits inside "كجم" (kilogram), and a substring match there
    would relabel a Saudi quote as Egyptian.
    """
    if not clean(text):
        return None
    tokens = [_compact(token) for token in _TOKEN_SPLIT.split(clean(text))]
    for token in tokens:
        if not token:
            continue
        for alias, code in _CURRENCY_COMPACT:
            if alias and token == alias:
                return code
    compact = _compact(text)
    for alias, code in _CURRENCY_COMPACT:
        if len(alias) >= 4 and alias in compact:
            return code
    return None


def detect_unit(text: str) -> str | None:
    normalized = normalize(text)
    if not normalized:
        return None
    for token in normalized.split():
        if token in _UNIT_LOOKUP:
            return _UNIT_LOOKUP[token]
    # multi-word aliases such as "كيلو جرام"
    for alias, canonical in _UNIT_LOOKUP.items():
        if " " in alias and alias in normalized:
            return canonical
    return None


def kg_per_unit(unit: str | None, pack_kg: float | None) -> float:
    """How many kg one priced unit covers."""
    if unit == "ton":
        return 1000.0
    if unit in ("kg",):
        return 1.0
    if pack_kg and pack_kg > 0:
        return pack_kg
    return 1.0


def unit_label(unit: str | None, pack_kg: float | None, raw: str = "") -> str:
    if raw.strip():
        return clean(raw)
    if unit == "carton" and pack_kg:
        return f"carton {pack_kg:g} kg"
    return unit or "unit"
