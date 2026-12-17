import unittest
from pathlib import Path

from quote_parser.compare import Summary, build_groups, match_catalog
from quote_parser.config import load_assumptions, load_catalog
from quote_parser.extract import extract_file
from quote_parser.models import LineItem, Quote

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def make_quote(supplier, price, currency="EGP", incoterm="EXW"):
    quote = Quote(supplier=supplier, currency=currency, incoterm=incoterm, source=Path(f"{supplier}.xlsx"))
    quote.items.append(LineItem(sku="X", name="فلفل أسود حبة", unit_label="كرتونة", basis_kg=25.0, price=price))
    return quote


class CatalogTests(unittest.TestCase):
    def test_matches_arabic_and_english_to_one_product(self):
        catalog = load_catalog(EXAMPLES / "products.json")
        arabic = match_catalog("فلفل أسود حبة", catalog)
        english = match_catalog("Black pepper whole", catalog)
        self.assertIsNotNone(arabic)
        self.assertIsNotNone(english)
        self.assertEqual(arabic.key, english.key)
        self.assertEqual(arabic.category, "spices")

    def test_unknown_product_does_not_match(self):
        catalog = load_catalog(EXAMPLES / "products.json")
        self.assertIsNone(match_catalog("مياه معدنية ٦٠٠ مل", catalog))


class GroupingTests(unittest.TestCase):
    def test_groups_the_same_product_across_suppliers(self):
        assumptions = load_assumptions(EXAMPLES / "assumptions.json")
        catalog = load_catalog(EXAMPLES / "products.json")
        quotes = [make_quote("A", 8000), make_quote("B", 7000), make_quote("C", 9000)]
        groups = build_groups(quotes, assumptions, catalog)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].offers), 3)
        self.assertEqual(groups[0].best.supplier, "B")
        self.assertEqual(groups[0].worst.supplier, "C")

    def test_delta_and_rank(self):
        assumptions = load_assumptions(EXAMPLES / "assumptions.json")
        catalog = load_catalog(EXAMPLES / "products.json")
        groups = build_groups([make_quote("A", 8000), make_quote("B", 7000)], assumptions, catalog)
        best, second = groups[0].offers
        self.assertEqual(best.rank, 1)
        self.assertEqual(best.delta_pct, 0.0)
        self.assertGreater(second.delta_pct, 0.0)

    def test_incoterm_changes_the_winner(self):
        assumptions = load_assumptions(EXAMPLES / "assumptions.json")
        catalog = load_catalog(EXAMPLES / "products.json")
        # Same quoted price, but one seller already paid the freight.
        quotes = [make_quote("EXW seller", 8000, incoterm="EXW"), make_quote("CIF seller", 8000, incoterm="CIF")]
        groups = build_groups(quotes, assumptions, catalog)
        self.assertEqual(groups[0].best.quote.incoterm, "CIF")


class SummaryTests(unittest.TestCase):
    def test_savings_and_totals(self):
        assumptions = load_assumptions(EXAMPLES / "assumptions.json")
        catalog = load_catalog(EXAMPLES / "products.json")
        groups = build_groups([make_quote("A", 8000), make_quote("B", 9000)], assumptions, catalog)
        summary = Summary(groups=groups)
        self.assertGreater(summary.savings_per_order(assumptions.order_kg), 0)
        self.assertLess(summary.best_total(assumptions.order_kg), summary.worst_total(assumptions.order_kg))
        self.assertEqual(summary.single_source, [])


class RealFilesTests(unittest.TestCase):
    def test_four_quotes_become_five_products(self):
        assumptions = load_assumptions(EXAMPLES / "assumptions.json")
        catalog = load_catalog(EXAMPLES / "products.json")
        quotes = []
        for name in ("supplier_a_nile_spices.xlsx", "supplier_b_gulf_trading.xlsx", "supplier_c_delta_foods.csv"):
            quotes.append(extract_file(EXAMPLES / "quotes" / name))
        groups = build_groups(quotes, assumptions, catalog)
        self.assertEqual(len(groups), 5)
        for group in groups:
            self.assertEqual(len(group.offers), 3)
            self.assertEqual(group.offers[0].rank, 1)


if __name__ == "__main__":
    unittest.main()
