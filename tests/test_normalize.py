import unittest

from quote_parser.normalize import (
    clean,
    detect_currency,
    detect_unit,
    kg_per_unit,
    match_key,
    normalize,
    parse_number,
    reverse_arabic_runs,
)


class NumberTests(unittest.TestCase):
    def test_english_thousands_and_decimals(self):
        self.assertEqual(parse_number("8,750.00"), 8750.0)
        self.assertEqual(parse_number("1,250"), 1250.0)

    def test_arabic_indic_digits(self):
        self.assertEqual(parse_number("١٢٣٤"), 1234.0)
        self.assertEqual(parse_number("١٢٣٤٫٥"), 1234.5)

    def test_european_style(self):
        self.assertEqual(parse_number("1.234,56"), 1234.56)
        self.assertEqual(parse_number("12,5"), 12.5)

    def test_currency_suffix_is_ignored(self):
        self.assertEqual(parse_number("520.00 ر.س"), 520.0)
        self.assertEqual(parse_number("EGP 3,250"), 3250.0)

    def test_no_number(self):
        self.assertIsNone(parse_number("غير متوفر"))
        self.assertIsNone(parse_number(""))


class TextTests(unittest.TestCase):
    def test_normalize_folds_letters_and_digits(self):
        self.assertEqual(normalize("فلفل أسود ٢٥ كجم"), "فلفل اسود 25 كجم")

    def test_match_key_ignores_word_order(self):
        self.assertEqual(match_key("فلفل أسود حبة"), match_key("حبة فلفل اسود"))

    def test_clean_strips_bidi_marks(self):
        self.assertEqual(clean("\u202bالشروط\u202c"), "الشروط")

    def test_reverse_arabic_runs_restores_order(self):
        # How a PDF that stores visual order hands us the same words.
        self.assertEqual(reverse_arabic_runs("ةبح دوسأ لفلف"), "فلفل أسود حبة")

    def test_reverse_keeps_numbers(self):
        self.assertEqual(reverse_arabic_runs("ةنوترك 25"), "25 كرتونة")


class UnitTests(unittest.TestCase):
    def test_arabic_and_english_units(self):
        self.assertEqual(detect_unit("كرتونة"), "carton")
        self.assertEqual(detect_unit("كراتين"), "carton")
        self.assertEqual(detect_unit("Carton"), "carton")
        self.assertEqual(detect_unit("كجم"), "kg")
        self.assertEqual(detect_unit("طن"), "ton")

    def test_basis_kg(self):
        self.assertEqual(kg_per_unit("ton", None), 1000.0)
        self.assertEqual(kg_per_unit("kg", None), 1.0)
        self.assertEqual(kg_per_unit("carton", 25), 25.0)
        self.assertEqual(kg_per_unit(None, None), 1.0)


class CurrencyTests(unittest.TestCase):
    def test_symbols_in_headers(self):
        self.assertEqual(detect_currency("سعر الوحدة (ج.م)"), "EGP")
        self.assertEqual(detect_currency("سعر الوحدة (ر.س)"), "SAR")
        self.assertEqual(detect_currency("Price per kg (USD)"), "USD")
        self.assertEqual(detect_currency("Unit price (AED)"), "AED")

    def test_currency_names(self):
        self.assertEqual(detect_currency("العملة: ريال سعودي"), "SAR")
        self.assertEqual(detect_currency("Currency: Egyptian Pound"), "EGP")

    def test_kilogram_does_not_look_like_egyptian_pounds(self):
        # "كجم" contains "جم", and "جم" is how Egyptians write the pound.
        self.assertIsNone(detect_currency("الوزن (كجم)"))


if __name__ == "__main__":
    unittest.main()
