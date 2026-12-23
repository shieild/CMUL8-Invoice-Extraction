"""Construct tiny OCR pages so regressions are easy to understand."""
import unittest

from cmul8_invoice_extraction.extract import extract
from cmul8_invoice_extraction.improvements import candidates, padded


def page(text, number=1):
    words = [
        {"text": token, "line": "1.1.1", "box": [60*i, 10, 60*i+50, 30]}
        for i, token in enumerate(text.split())
    ]
    return {"id": "sample", "page": number, "words": words, "width": 1000,
            "height": 1200, "error": None}


class Improvements(unittest.TestCase):
    def test_weight_and_price_on_one_row(self):
        for unit in ("KG", "kgs.", "kilograms"):
            row = page(f"Total 11864.00 {unit} Invoice Total 62000.00")
            for trial in ("weight", "refined_200"):
                result, proposals = extract("sample", [row], trial=trial)
                self.assertEqual(result["fields"]["total_amount"], "62000.00")
                self.assertFalse(any(p["value"] == "11864.00" for p in proposals))

    def test_corrupt_unit_and_split_cents(self):
        row = page("TOTAL GROSS Wr = 11864.00 EGS Invoice Total 62000. 00")
        result, proposals = extract("sample", [row], trial="refined")
        self.assertEqual(result["fields"]["total_amount"], "62000.00")
        self.assertEqual(next(p["word_span"] for p in proposals if p["selected"]
                              and p["field"] == "total_amount"), [8, 10])
        amounts = [s[2] for k, s in candidates(page("1.00 2.00")["words"], True) if k == "amount"]
        self.assertEqual(amounts, ["1.00", "2.00"])

    def test_rectangle_is_scaled_and_clipped(self):
        self.assertEqual(padded([0, 1, 99, 21], 100, 22), [0, 0, 100, 22])
        self.assertEqual(padded([10, 10, 30, 30], 100, 100), [6, 6, 34, 34])

    def test_page_one_needs_real_matching_words(self):
        second = page("Invoice No 12345", 2)
        for token, expected in [("12345", 1), ("54321", 2)]:
            _, proposals = extract("sample", [page(token), second], trial="page")
            winner = next(p for p in proposals if p["selected"])
            self.assertEqual(winner["page"], expected)
            if expected == 1:
                self.assertEqual(winner["box"], [0, 10, 50, 30])
                self.assertEqual(winner["source_proposal_id"], proposals[0]["proposal_id"])

    def test_search_across_ocr_blocks_and_keep_postal_filter(self):
        row = page("Total 852.80 PO BOX 12345")
        row["words"][1]["line"] = "2.1.1"
        old, _ = extract("sample", [row], exclude_po_box=True)
        self.assertIsNone(old["fields"]["total_amount"])
        new, _ = extract("sample", [row], trial="refined_200")
        self.assertEqual(new["fields"]["total_amount"], "852.80")
        self.assertIsNone(new["fields"]["purchase_order"])
