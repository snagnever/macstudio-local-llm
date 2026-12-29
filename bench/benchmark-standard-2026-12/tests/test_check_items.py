"""The rules of check_items.py: a valid answer that differs from the expected text passes, and a wrong one fails."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_items as c  # noqa: E402


class Rules(unittest.TestCase):
    def check(self, rule, given, want, good, bad):
        self.assertTrue(c.valid(rule, {"input": given, "output": want}, want), "the expected answer")
        for got in good:
            self.assertTrue(c.valid(rule, {"input": given, "output": want}, got), got)
        for got in bad:
            self.assertFalse(c.valid(rule, {"input": given, "output": want}, got), got)

    def test_books(self):
        self.check(c.books, "6\n3 2 3 4\n2 3 5\n0\n1 5\n0\n0\n", "5 3 4 2", ["3 5 2 4"], ["2 3 5 4", "5 3 4", "5 3 4 2 6", "x"])

    def test_ratio(self):
        self.check(c.ratio, "", "0.7500000000000000", ["0.75", "0.7500000001"], ["0.75001", ""])

    def test_restricted_sum(self):
        self.check(c.restricted_sum, "2 1\n1 2 1", "0 1", ["1 0"], ["2 3", "0 0", "-1"])
        self.check(c.restricted_sum, "3 3\n1 2 0\n2 3 0\n1 3 1", "-1", [], ["0 0 0"])

    def test_grid(self):
        self.check(c.grid, "3\n1 2 3\n2 1 3\n", "001\n101\n110", ["001\n101\n111"], ["000\n000\n000", "001\n101"])

    def test_triple(self):
        self.check(c.triple, "5 9\n3 3 3 3 1", "1 2 3", ["2 3 4"], ["3 2 1", "1 2 5", "-1"])

    def test_cover(self):
        self.check(c.cover, "5 4\n2 4\n3 5\n1 4\n2 5", "2\n2 0 1 0", ["2\n0 0 1 1"], ["2\n1 1 0 0", "3\n2 0 1 1", "-1"])

    def test_order(self):
        self.check(c.order, "2\n3\n1", "2 7\n20250126 1", ["4 7\n5 1"], ["6 7\n5 1", "2 7"])


if __name__ == "__main__":
    unittest.main()
