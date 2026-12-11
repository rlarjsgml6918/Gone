"""resolve_stock 이름 해석 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import stock_price  # noqa: E402


class ResolveStockTest(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(stock_price, "get_krx_listing", return_value=[])
        p.start()
        self.addCleanup(p.stop)

    def test_name_comma_ticker_without_parentheses(self):
        r = stock_price.resolve_stock("Ford Motor Company, F")
        self.assertEqual((r["code"], r["market"], r["expect_name"]), ("F", "US", "Ford Motor Company"))

    def test_parenthesized_form_unchanged(self):
        r = stock_price.resolve_stock("포드(Ford Motor Company, F)")
        self.assertEqual((r["code"], r["expect_name"]), ("F", "Ford Motor Company"))


if __name__ == "__main__":
    unittest.main()
