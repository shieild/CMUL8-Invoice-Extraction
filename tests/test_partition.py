"""Manifest and command routing only. No scans or annotations."""
import argparse
import unittest

from cmul8_invoice_extraction.common import (
    DEV, FINAL, TEST, add_variant_args, documents, ocr_dir, prediction_dir, variant,
)
from cmul8_invoice_extraction.score import references


class PartitionTests(unittest.TestCase):
    def test_allowlists(self):
        self.assertEqual((len(documents()), len(documents(True))), (200, 150))
        self.assertTrue(DEV.keys().isdisjoint(TEST))
        with self.assertRaises(ValueError):
            references(next(iter(DEV)), {}, test=True)
        with self.assertRaises(ValueError):
            references(next(iter(TEST)), {})

    def test_frozen_methods(self):
        parser = argparse.ArgumentParser()
        add_variant_args(parser)
        for method, trial in [("baseline", None), ("final", "refined_200")]:
            args = parser.parse_args(["--test", method])
            self.assertEqual(variant(args), (False, trial, True))
            self.assertEqual(prediction_dir(*variant(args)).name, method)
        self.assertEqual(ocr_dir(None, True), ocr_dir(FINAL, True))
        self.assertNotEqual(ocr_dir(None, True), ocr_dir(None))
        with self.assertRaises(ValueError):
            prediction_dir(False, "clean", True)
