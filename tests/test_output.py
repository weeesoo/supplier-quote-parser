import csv
import tempfile
import unittest
from pathlib import Path

from quote_parser.cli import main, run
from quote_parser.config import load_assumptions, load_catalog

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


class DemoRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmp.name) / "out"
        cls.result = run(
            quotes_target=EXAMPLES / "quotes",
            assumptions_path=EXAMPLES / "assumptions.json",
            catalog_path=EXAMPLES / "products.json",
            out_dir=cls.out,
            log=lambda *_args: None,
        )

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_all_four_outputs_exist(self):
        for name in ("comparison.csv", "comparison.xlsx", "comparison.html", "report.md"):
            self.assertTrue((self.out / name).is_file(), name)

    def test_csv_is_excel_friendly(self):
        raw = (self.out / "comparison.csv").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))          # BOM for Excel
        text = raw.decode("utf-8-sig")
        rows = list(csv.DictReader(text.splitlines()))
        self.assertEqual(len(rows), 19)
        self.assertTrue(any("فلفل" in row["product_ar"] for row in rows))
        self.assertEqual(rows[0]["landed_per_kg"] != "", True)

    def test_excel_sheet_is_right_to_left(self):
        from openpyxl import load_workbook

        workbook = load_workbook(str(self.out / "comparison.xlsx"))
        self.assertTrue(workbook["Comparison"].sheet_view.rightToLeft)
        self.assertIn("Assumptions", workbook.sheetnames)
        self.assertGreater(workbook["Comparison"].max_row, 10)

    def test_html_is_rtl(self):
        html = (self.out / "comparison.html").read_text(encoding="utf-8")
        self.assertIn('dir="rtl"', html)
        self.assertIn("فلفل أسود", html)

    def test_report_mentions_the_savings(self):
        report = (self.out / "report.md").read_text(encoding="utf-8")
        self.assertIn("Difference on this order", report)
        self.assertIn("Assumptions", report)

    def test_five_products_nineteen_offers(self):
        self.assertEqual(len(self.result["groups"]), 5)
        self.assertEqual(sum(len(group.offers) for group in self.result["groups"]), 19)


class CliTests(unittest.TestCase):
    def test_demo_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = main(["demo", "--out", str(Path(tmp) / "out")])
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "out" / "comparison.csv").is_file())

    def test_inspect_command(self):
        self.assertEqual(main(["inspect", "--file", str(EXAMPLES / "quotes" / "supplier_a_nile_spices.xlsx")]), 0)

    def test_missing_file_returns_error_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["parse", "--quotes", str(Path(tmp) / "nothing"), "--out", tmp]), 2)


if __name__ == "__main__":
    unittest.main()
