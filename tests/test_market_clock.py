"""market_clock 장 시간 계산 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_clock import ET, KST, market_state, parse_index, session  # noqa: E402


def kst(y, mo, d, h, mi=0):
    return dt.datetime(y, mo, d, h, mi, tzinfo=KST)


def et(y, mo, d, h, mi=0):
    return dt.datetime(y, mo, d, h, mi, tzinfo=ET)


class KoreaTest(unittest.TestCase):
    def test_before_open(self):
        s = market_state("KR", kst(2026, 12, 1, 8, 30))      # 화요일
        self.assertEqual(s["status"], "pre")
        self.assertEqual(s["target_kind"], "open")
        self.assertTrue(s["target_at"].startswith("2026-12-01T09:00"))

    def test_open_with_progress(self):
        s = market_state("KR", kst(2026, 12, 1, 12, 15))
        self.assertEqual(s["status"], "open")
        self.assertTrue(s["target_at"].startswith("2026-12-01T15:30"))
        self.assertEqual(s["progress"], 50.0)                 # 09:00~15:30의 절반

    def test_after_close_points_to_next_day(self):
        s = market_state("KR", kst(2026, 12, 1, 16, 0))
        self.assertEqual(s["status"], "closed")
        self.assertTrue(s["target_at"].startswith("2026-12-02T09:00"))

    def test_friday_evening_skips_weekend(self):
        s = market_state("KR", kst(2026, 12, 4, 20, 0))       # 금요일 밤
        self.assertTrue(s["target_at"].startswith("2026-12-07T09:00"))  # 월요일

    def test_weekend(self):
        s = market_state("KR", kst(2026, 12, 5, 10, 0))       # 토요일
        self.assertEqual(s["status"], "weekend")

    def test_holiday_and_skip(self):
        s = market_state("KR", kst(2026, 9, 24, 10, 0))       # 추석 전날
        self.assertEqual(s["status"], "holiday")
        self.assertIn("추석", s["label"])
        self.assertTrue(s["target_at"].startswith("2026-09-28T09:00"))  # 추석 연휴 뒤 월요일

    def test_year_end_closed_and_first_day_opens_late(self):
        self.assertIsNone(session("KR", dt.date(2026, 12, 31)))     # 연말 휴장
        o, _ = session("KR", dt.date(2027, 1, 4))                    # 2027년 첫 거래일(월)
        self.assertEqual(o.strftime("%H:%M"), "10:00")


class UsTest(unittest.TestCase):
    def test_premarket_and_kst_display_winter(self):
        s = market_state("US", et(2026, 12, 1, 8, 0))
        self.assertEqual((s["status"], s["phase"]), ("pre", "premarket"))
        self.assertEqual(s["session"]["open_kst"], "23:30")   # 겨울: 한국 시간 23:30 개장
        self.assertEqual(s["session"]["close_kst"], "06:00")

    def test_summer_dst_kst_display(self):
        s = market_state("US", et(2026, 7, 7, 10, 0))
        self.assertEqual(s["status"], "open")
        self.assertEqual(s["session"]["open_kst"], "22:30")   # 서머타임: 한국 시간 22:30 개장

    def test_afterhours(self):
        s = market_state("US", et(2026, 12, 1, 17, 0))
        self.assertEqual((s["status"], s["phase"]), ("closed", "afterhours"))

    def test_holiday_thanksgiving_and_early_close(self):
        s = market_state("US", et(2026, 11, 26, 11, 0))       # 추수감사절
        self.assertEqual(s["status"], "holiday")
        self.assertIn("추수감사절", s["label"])
        _, close = session("US", dt.date(2026, 11, 27))       # 다음 날 13:00 조기 폐장
        self.assertEqual(close.strftime("%H:%M"), "13:00")
        self.assertEqual(s["session"]["early_close"], "추수감사절 다음 날")

    def test_kst_input_is_converted(self):
        # 한국 시간 화요일 00:30 = 뉴욕 월요일 10:30 → 장중
        s = market_state("US", kst(2026, 12, 1, 0, 30))
        self.assertEqual(s["status"], "open")


class IndexParseTest(unittest.TestCase):
    def test_parses_naver_index_response(self):
        d = {"closePrice": "5,271.76", "compareToPreviousClosePrice": "-56.65", "fluctuationsRatio": "-1.06"}
        r = parse_index(d, "KOSPI", "코스피")
        self.assertEqual((r["price"], r["change"], r["change_rate"]), (5271.76, -56.65, -1.06))

    def test_missing_or_broken_values_become_none(self):
        for bad in ({}, {"closePrice": "abc", "compareToPreviousClosePrice": "1", "fluctuationsRatio": "1"}, None):
            self.assertIsNone(parse_index(bad or {}, "KOSPI", "코스피")["price"])


if __name__ == "__main__":
    unittest.main()
