"""AI 추천 성적표 계산 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pick_record as pr  # noqa: E402


def series(start: dt.date, closes: list) -> list:
    return [(start + dt.timedelta(days=i), c) for i, c in enumerate(closes)]


class PickRecordTest(unittest.TestCase):
    def test_same_day_same_ticker_logged_once(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.json")
            pick = {"ticker": "005930", "market": "KR", "display_name": "삼성전자", "current_price": 100}
            self.assertEqual(pr.log_picks("2026-12-01", [pick], path), 1)
            self.assertEqual(pr.log_picks("2026-12-01", [pick], path), 0)
            self.assertEqual(pr.log_picks("2026-12-02", [pick], path), 1)

    def test_excess_return_against_benchmark(self):
        d0 = dt.date(2026, 1, 1)
        stock = series(d0, [100] + [100] * 4 + [110] + [110] * 30)   # 5거래일 뒤 +10%
        bench = series(d0, [100] + [100] * 4 + [104] + [104] * 30)   # 시장 +4%
        s = pr.score_row({"date": "2026-01-01"}, stock, bench)
        self.assertEqual(s[5], {"ret": 10.0, "excess": 6.0})

    def test_not_enough_days_is_unscored(self):
        d0 = dt.date(2026, 1, 1)
        s = pr.score_row({"date": "2026-01-01"}, series(d0, [100] * 10), series(d0, [100] * 10))
        self.assertIsNotNone(s[5])
        self.assertIsNone(s[20])
        self.assertEqual(pr.summarize([s])[20], {"count": 0})


if __name__ == "__main__":
    unittest.main()
