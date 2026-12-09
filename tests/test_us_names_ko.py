"""미국 종목 한글 이름: 순위 표에 영어 이름 대신 한글이 나오고, 목록에 없는 종목은 영어 이름이 그대로 나옴"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_rank import us_row  # noqa: E402
from us_names_ko import US_NAMES_KO, korean_name  # noqa: E402


class UsNamesTest(unittest.TestCase):
    def test_known_ticker_is_korean(self):
        self.assertEqual(korean_name("NVDA", "NVIDIA Corporation"), "엔비디아")
        self.assertEqual(korean_name("nvda", "x"), "엔비디아")          # 대소문자 무관

    def test_unknown_ticker_keeps_english(self):
        self.assertEqual(korean_name("ZZZZ", "Some Corp"), "Some Corp")
        self.assertEqual(korean_name(None, "Some Corp"), "Some Corp")

    def test_rank_row_uses_korean_name(self):
        q = {"symbol": "TSLA", "shortName": "Tesla, Inc.", "regularMarketPrice": 364.7, "regularMarketVolume": 1000}
        self.assertEqual(us_row(q, 1400.0)["name"], "테슬라")
        q2 = {"symbol": "ZZZZ", "shortName": "Some Corp", "regularMarketPrice": 1.0, "regularMarketVolume": 1}
        self.assertEqual(us_row(q2, 1400.0)["name"], "Some Corp")

    def test_names_are_not_empty(self):
        self.assertTrue(all(k and v.strip() for k, v in US_NAMES_KO.items()))


if __name__ == "__main__":
    unittest.main()
