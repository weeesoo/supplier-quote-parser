import tempfile
import unittest
from pathlib import Path

from quote_parser.readers import ReadError, read_grid

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "quotes"


class ExcelTests(unittest.TestCase):
    def test_reads_arabic_sheet(self):
        grid = read_grid(EXAMPLES / "supplier_a_nile_spices.xlsx")
        self.assertEqual(grid.kind, "xlsx")
        self.assertIn("فلفل أسود حبة", grid.text())
        self.assertEqual(grid.rows[0][0], "شركة النيل للتوابل والبهارات")

    def test_reads_english_sheet(self):
        grid = read_grid(EXAMPLES / "supplier_b_gulf_trading.xlsx")
        self.assertIn("Black pepper whole", grid.text())


class CsvTests(unittest.TestCase):
    def test_reads_utf8_bom(self):
        grid = read_grid(EXAMPLES / "supplier_c_delta_foods.csv")
        self.assertEqual(grid.kind, "csv")
        self.assertIn("Delta Foods LLC", grid.text())

    def test_arabic_csv_with_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "quote.csv"
            path.write_text("الصنف,السعر\nفلفل أسود,100\n", encoding="utf-8-sig")
            grid = read_grid(path)
            self.assertIn("فلفل أسود", grid.text())


class PdfTests(unittest.TestCase):
    def setUp(self):
        try:
            import pdfplumber  # noqa: F401
        except ImportError:
            self.skipTest("pdfplumber is not installed")

    def test_reads_arabic_pdf_and_repairs_direction(self):
        grid = read_grid(EXAMPLES / "supplier_d_riyadh.pdf")
        self.assertEqual(grid.kind, "pdf")
        text = grid.text()
        self.assertIn("فلفل أسود حبة", text)
        self.assertIn("كود الصنف", text)
        self.assertTrue(any("visual order" in note for note in grid.notes))

    def test_columns_are_separated(self):
        grid = read_grid(EXAMPLES / "supplier_d_riyadh.pdf")
        header = next(row for row in grid.rows if "كود الصنف" in row)
        self.assertGreaterEqual(len([cell for cell in header if cell]), 5)


class ErrorTests(unittest.TestCase):
    def test_unknown_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "quote.docx"
            path.write_text("x", encoding="utf-8")
            with self.assertRaises(ReadError):
                read_grid(path)

    def test_missing_file(self):
        with self.assertRaises(ReadError):
            read_grid(Path("/tmp/does-not-exist-1234.xlsx"))


if __name__ == "__main__":
    unittest.main()
