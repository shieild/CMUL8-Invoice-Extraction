"""Small synthetic cases for the first baseline. No private files needed."""
import unittest

from cmul8_invoice_extraction.common import FIELDS
from cmul8_invoice_extraction.extract import extract, normalize
from cmul8_invoice_extraction.score import compare, iou, metrics, references
from cmul8_invoice_extraction.validate import check_box


def page(number, value):
    words = [{"text": text, "line": "1.1.1", "box": [x, 0, x+20, 20]}
             for x, text in enumerate(["Total", value], start=1)]
    words[1]["box"] = [25, 0, 45, 20]
    return {"id": "demo0001", "page": number, "words": words, "width": 100, "height": 50}


class BaselineTests(unittest.TestCase):
    def test_non_development_reference_rejected_before_read(self):
        with self.assertRaises(ValueError):
            references("unknown", {})

    def test_formats(self):
        self.assertEqual(normalize("invoice_number", " #002-A "), "002-A")
        self.assertEqual(normalize("invoice_date", "May 1, 1993"), "1993-05-01")
        self.assertEqual(normalize("amount_due", "$1,010.5"), "1010.50")
        self.assertEqual(normalize("invoice_date", "02/30/92"), "02/30/92")

    def test_preserve_repeats_and_choose_one(self):
        record, proposals = extract("demo0001", [page(1, "91.23"), page(2, "91.23")])
        self.assertEqual([p["selected"] for p in proposals], [True, False])
        self.assertNotEqual(proposals[0]["proposal_id"], proposals[1]["proposal_id"])
        self.assertEqual(record["fields"]["total_amount"], "91.23")
        self.assertEqual(proposals[0]["box"], [25, 0, 45, 20])

    def test_failed_page_retains_document(self):
        record, proposals = extract("demo0001", [{"error": "failed"}])
        self.assertEqual(record["fields"], dict.fromkeys(FIELDS))
        self.assertFalse(proposals)

    def test_exact_threshold_and_one_to_one_matching(self):
        ref = {"value": "A12", "page": 1, "box": [0, 0, 10, 10]}
        p = dict(ref, proposal_id="p", box=[0, 0, 5, 10])
        self.assertEqual(iou(ref["box"], p["box"]), 0.5)
        counts, _ = compare("invoice_number", p, [ref, ref], [])
        self.assertEqual(metrics(counts, "joint")["correct"], 1)
        self.assertEqual(metrics(counts, "joint")["missed"], 1)
        p["page"] = 2
        counts, error = compare("invoice_number", p, [ref], [])
        self.assertEqual((counts["value"], counts["joint"], error["reason"]), (1, 0, "wrong_page"))

    def test_wrong_answer_counts_twice_and_absence_once(self):
        ref = {"value": "A12", "page": 1, "box": [0, 0, 10, 10]}
        p = dict(ref, value="B12", proposal_id="x")
        for refs, missed in [([ref], 1), ([], 0)]:
            counts, _ = compare("invoice_number", p, refs, [])
            self.assertEqual(metrics(counts, "value")["incorrect"], 1)
            self.assertEqual(metrics(counts, "value")["missed"], missed)
        self.assertIsNone(compare("invoice_number", None, [], [])[1])

    def test_invalid_box_rejected(self):
        with self.assertRaises(ValueError):
            check_box([5, 0, 105, 10], page(1, "1.00"))


if __name__ == "__main__":
    unittest.main()
