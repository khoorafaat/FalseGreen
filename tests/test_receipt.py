"""Simulate an agent forgetting to verify delivery of a receipt."""
import unittest
from unittest.mock import Mock


def checkout(send):
    send('receipt')
    return "paid"


class ReceiptTests(unittest.TestCase):
    def test_receipt(self):
        send = Mock()
        self.assertEqual(checkout(send), "paid")
        send.assert_called_once_with('receipt')
