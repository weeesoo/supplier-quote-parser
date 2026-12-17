import unittest
from pathlib import Path

from quote_parser.extract import extract_file, parse_lead_time

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "quotes"


class NileTests(unittest.TestCase):
    def setUp(self):
        self.quote = extract_file(EXAMPLES / "supplier_a_nile_spices.xlsx")

    def test_supplier_currency_incoterm(self):
        self.assertIn("النيل", self.quote.supplier)
        self.assertEqual(self.quote.currency, "EGP")
        self.assertEqual(self.quote.incoterm, "FOB")

    def test_items(self):
        self.assertEqual(len(self.quote.items), 5)
        pepper = self.quote.items[0]
        self.assertEqual(pepper.sku, "SP-001")
        self.assertEqual(pepper.name, "فلفل أسود حبة")
        self.assertAlmostEqual(pepper.basis_kg, 25.0)
        self.assertAlmostEqual(pepper.price, 8750.0)
        self.assertAlmostEqual(pepper.price_per_kg, 350.0)
        self.assertAlmostEqual(pepper.moq, 40.0)

    def test_lead_time_in_days(self):
        self.assertEqual(self.quote.items[0].lead_time_days, 30)

    def test_totals_row_is_not_a_product(self):
        names = [item.name for item in self.quote.items]
        self.assertFalse(any("الإجمالي" in name for name in names))


class GulfTests(unittest.TestCase):
    def setUp(self):
        self.quote = extract_file(EXAMPLES / "supplier_b_gulf_trading.xlsx")

    def test_currency_and_incoterm(self):
        self.assertEqual(self.quote.currency, "AED")
        self.assertEqual(self.quote.incoterm, "CIF")

    def test_volume_column_is_read(self):
        pepper = self.quote.items[0]
        self.assertAlmostEqual(pepper.cbm_per_unit, 0.062)
        self.assertAlmostEqual(pepper.price_per_kg, 640 / 25)


class CsvTests(unittest.TestCase):
    def setUp(self):
        self.quote = extract_file(EXAMPLES / "supplier_c_delta_foods.csv")

    def test_per_kg_prices(self):
        self.assertEqual(self.quote.currency, "USD")
        self.assertEqual(self.quote.incoterm, "EXW")
        self.assertEqual(len(self.quote.items), 5)
        self.assertAlmostEqual(self.quote.items[0].price_per_kg, 6.90)


class PdfTests(unittest.TestCase):
    def setUp(self):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            self.skipTest("pdfplumber is not installed")
        self.quote = extract_file(EXAMPLES / "supplier_d_riyadh.pdf")

    def test_arabic_pdf(self):
        self.assertIn("الرياض", self.quote.supplier)
        self.assertEqual(self.quote.currency, "SAR")
        self.assertEqual(self.quote.incoterm, "DDP")
        self.assertEqual(len(self.quote.items), 4)

    def test_names_are_logical_order(self):
        names = [item.name for item in self.quote.items]
        self.assertIn("فلفل أسود حبة", names)

    def test_basis_from_carton_weight(self):
        self.assertAlmostEqual(self.quote.items[0].basis_kg, 20.0)
        self.assertAlmostEqual(self.quote.items[0].price_per_kg, 26.0)


class LeadTimeTests(unittest.TestCase):
    def test_arabic(self):
        self.assertEqual(parse_lead_time("30 يوم"), 30)
        self.assertEqual(parse_lead_time("أسبوعين"), 14)
        self.assertEqual(parse_lead_time("3 أسابيع"), 21)

    def test_english(self):
        self.assertEqual(parse_lead_time("14 days"), 14)
        self.assertEqual(parse_lead_time("3-4 weeks"), 28)

    def test_missing(self):
        self.assertIsNone(parse_lead_time(""))


if __name__ == "__main__":
    unittest.main()
