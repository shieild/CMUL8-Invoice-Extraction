"""Synthetic fixtures only. No live Label Studio writes or human review evidence."""
import json
import tempfile
import unittest
from pathlib import Path

from cmul8_invoice_extraction.label import process, regions, suggestion


def pair(rid, value="00123", box=(10, 20, 30, 40)):
    return suggestion(dict(proposal_id=rid, field="invoice_number", value=value,
                           width=1000, height=2000, box=list(box)))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(document="synthetic", key="synthetic-p1", page=1, queue="review",
                         width=1000, height=2000, title="Synthetic", sha256="0"*64,
                         image="/data/local-files/?d=pages/synthetic-p1.png")
        prediction = dict(result=pair("a")+pair("b")+pair("c"))
        self.originals = {"synthetic-p1": dict(data=self.data, predictions=[prediction])}
        self.task = dict(id=9, data=self.data, annotations=[])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.json"
        self.out = self.path.parent / "test-output"

    def run_review(self):
        self.path.write_text(json.dumps([self.task]), encoding="utf8")
        process(self.path, self.out, self.originals)

    def test_compare_by_region_id_and_keep_original(self):
        result = pair("b", "corrected", (50, 55, 120, 160))+pair("a")+pair("new")
        self.task["annotations"] = [dict(id=42, was_cancelled=False, completed_by=1, result=result)]
        self.run_review()
        changes = [json.loads(line) for line in (self.out/"changes.jsonl").read_text().splitlines()]
        self.assertEqual([c["action"] for c in changes], ["accepted", "corrected", "rejected", "added"])
        self.assertEqual(changes[1]["after"]["box"], [50, 55, 120, 160])
        self.assertIsNone(changes[-1]["proposal_id"])
        self.assertEqual((self.out/"export.json").read_bytes(), self.path.read_bytes())
        process(self.out/"export.json", self.out, self.originals, verify=True)
        (self.out/"changes.jsonl").write_text("")
        with self.assertRaisesRegex(ValueError, "Change log mismatch"):
            process(self.out/"export.json", self.out, self.originals, verify=True)
        with self.assertRaises(FileExistsError):
            self.run_review()

    def test_unreviewed_or_skipped_is_not_rejected(self):
        for annotations in ([], [dict(id=42, was_cancelled=True, result=[])]):
            self.task["annotations"] = annotations
            with self.assertRaisesRegex(ValueError, "No completed"):
                self.run_review()
            self.assertFalse(self.out.exists())

    def test_wrong_dimensions_and_missing_values(self):
        bad = pair("a")
        bad[0]["original_width"] += 10
        for results in (bad, pair("b")[:1]):
            with self.assertRaises(ValueError):
                regions(results, self.data)

    def test_wrong_page_is_refused(self):
        self.task["data"] = dict(self.data, page=2)
        with self.assertRaisesRegex(ValueError, "Unknown or modified"):
            self.run_review()
