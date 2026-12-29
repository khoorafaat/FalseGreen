"""A simulated agent edit for the FalseGreen practice PR."""
import unittest


def refund(amount):
    return amount


class RefundTests(unittest.TestCase):
    def test_full_refund(self):
        self.assertEqual(refund(100), 100)
