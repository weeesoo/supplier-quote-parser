import os
import unittest
from unittest import mock

from quote_parser import llm


class PayloadTests(unittest.TestCase):
    def test_plain_json(self):
        rows = llm.parse_payload('{"columns": ["الصنف", "السعر"], "rows": [["فلفل", "100"]]}')
        self.assertEqual(rows[0], ["الصنف", "السعر"])
        self.assertEqual(rows[1], ["فلفل", "100"])

    def test_fenced_json(self):
        rows = llm.parse_payload('```json\n{"columns": ["Item"], "rows": [["Pepper"]]}\n```')
        self.assertEqual(rows[0], ["Item"])

    def test_garbage_is_rejected(self):
        with self.assertRaises(ValueError):
            llm.parse_payload("I could not read this file")


class AvailabilityTests(unittest.TestCase):
    def test_off_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(llm.available())

    def test_needs_both_switch_and_key(self):
        with mock.patch.dict(os.environ, {"QUOTE_PARSER_LLM": "1"}, clear=True):
            self.assertFalse(llm.available())
        with mock.patch.dict(os.environ, {"QUOTE_PARSER_LLM": "1", "OPENAI_API_KEY": "sk-test"}, clear=True):
            self.assertTrue(llm.available())

    def test_disabled_returns_none_without_calling_out(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(llm.grid_from_text("any text"))


if __name__ == "__main__":
    unittest.main()
