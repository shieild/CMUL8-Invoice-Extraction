"""Exercise postal phrases independently of any invoice labels."""
import unittest

from cmul8_invoice_extraction.extract import extract


def purchase_orders(text, postal=True):
    words = [{"text": token, "box": [i*40, 0, i*40+35, 15], "line": "1.1.1"}
             for i, token in enumerate(text.split())]
    page = {"id": "demo0001", "page": 1, "width": 1000, "height": 500, "words": words}
    _, proposals = extract(page["id"], [page], exclude_po_box=postal)
    return [p["value"] for p in proposals if p["field"] == "purchase_order"]


class PostalTests(unittest.TestCase):
    def test_baseline_reproduces_the_mistake(self):
        self.assertEqual(purchase_orders("PO BOX 11000", postal=False), ["11000"])

    def test_address_phrases(self):
        for prefix in ("PO BOX", "P.O. Box", "P. O. box", "PO. Bax", "PO BOK", "PO B0X"):
            with self.subTest(prefix=prefix):
                self.assertEqual(purchase_orders(prefix + " 11000"), [])

    def test_real_order_on_same_line_survives(self):
        self.assertEqual(purchase_orders("PO BOX 11000 Purchase Order 007-A"), ["007-A"])
        self.assertEqual(purchase_orders("PO 007-A P.O. Box 11000"), ["007-A"])

    def test_separate_keyword_cannot_claim_mailbox_number(self):
        self.assertEqual(purchase_orders("Purchase Order No. P.O. BOX 33445"), [])

    def test_no_broad_ban_on_box_or_order_identifiers(self):
        self.assertEqual(purchase_orders("Box size P.O. # 00235"), ["00235"])
        self.assertEqual(purchase_orders("PO BOXCAR23"), ["BOXCAR23"])
