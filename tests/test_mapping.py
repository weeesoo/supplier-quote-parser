import unittest

from quote_parser.mapping import detect_header, header_score, rows_after_header

ARABIC_ROWS = [
    ["شركة النيل للتوابل"],
    ["العملة: جنيه مصري | الشروط: FOB الإسكندرية"],
    ["كود الصنف", "اسم الصنف", "الوحدة", "الوزن (كجم)", "سعر الوحدة (ج.م)", "أقل كمية"],
    ["SP-001", "فلفل أسود حبة", "كرتونة", "25", "8750", "40"],
]

ENGLISH_ROWS = [
    ["Gulf Trading Co. FZE"],
    ["Currency: AED | Terms: CIF Jebel Ali"],
    ["Item code", "Description", "Unit", "Carton weight (kg)", "Unit price (AED)", "MOQ (cartons)"],
    ["GT-1101", "Black pepper whole", "carton", "25", "640", "40"],
]

PER_TON_ROWS = [
    ["Item", "Price per ton (USD)"],
    ["Pepper", "6,900"],
]


class HeaderTests(unittest.TestCase):
    def test_finds_arabic_header(self):
        column_map = detect_header(ARABIC_ROWS)
        self.assertIsNotNone(column_map)
        self.assertEqual(column_map.header_row, 2)
        self.assertEqual(column_map.fields["name"], 1)
        self.assertEqual(column_map.fields["price"], 4)
        self.assertEqual(column_map.currency_hint, "EGP")

    def test_finds_english_header(self):
        column_map = detect_header(ENGLISH_ROWS)
        self.assertIsNotNone(column_map)
        self.assertEqual(column_map.fields["sku"], 0)
        self.assertEqual(column_map.fields["cbm"] if "cbm" in column_map.fields else column_map.fields["pack"], 3)
        self.assertEqual(column_map.currency_hint, "AED")

    def test_price_per_ton_sets_the_basis(self):
        column_map = detect_header(PER_TON_ROWS)
        self.assertIsNotNone(column_map)
        self.assertEqual(column_map.price_basis_kg, 1000.0)

    def test_returns_none_for_prose(self):
        self.assertIsNone(detect_header([["مجرد كلام"], ["مفيش جدول هنا"]]))

    def test_header_score_counts_fields(self):
        self.assertGreaterEqual(header_score("كود الصنف اسم الصنف سعر الوحدة"), 3)

    def test_rows_after_header(self):
        column_map = detect_header(ARABIC_ROWS)
        rows = rows_after_header(ARABIC_ROWS, column_map)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], 3)


if __name__ == "__main__":
    unittest.main()
