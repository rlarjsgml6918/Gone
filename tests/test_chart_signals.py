"""chart_signals 규칙 테스트 (표준 라이브러리 unittest — 별도 설치 불필요)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chart_signals import MIN_BARS, find_setups, find_signals, rsi  # noqa: E402


def flat(n, price=100.0):
    return [price] * n


class RsiTest(unittest.TestCase):
    def test_too_short_returns_none(self):
        self.assertIsNone(rsi([1.0] * 14))

    def test_only_gains_is_100(self):
        self.assertEqual(rsi([float(i) for i in range(1, 30)]), 100.0)

    def test_only_losses_is_0(self):
        self.assertAlmostEqual(rsi([float(i) for i in range(30, 0, -1)]), 0.0)


class SetupTest(unittest.TestCase):
    def test_breakout_20d(self):
        closes = flat(35) + [101.0]
        tags, nums = find_setups(closes)
        self.assertIn("breakout_20d", tags)
        self.assertEqual(nums["high20"], 100.0)

    def test_no_breakout_when_equal_to_high(self):
        tags, _ = find_setups(flat(36))
        self.assertNotIn("breakout_20d", tags)

    def test_bull_flag(self):
        # 15일 전 100 → 5일 전 115 (+15%), 최근 5일은 115~117 사이에서 횡보
        closes = flat(20) + [100, 102, 104, 106, 108, 109, 110, 111, 113, 115] + [116, 115, 117, 116, 116]
        tags, nums = find_setups([float(x) for x in closes])
        self.assertIn("bull_flag", tags)
        self.assertGreater(nums["run_pct"], 10)
        self.assertLess(nums["range5_pct"], 5)

    def test_reclaim_ma20(self):
        closes = flat(30) + [95.0, 103.0]   # 전날 20일선 아래 → 오늘 위
        tags, _ = find_setups(closes)
        self.assertIn("reclaim_ma20", tags)

    def test_oversold_and_bounce(self):
        falling = [100.0 - i * 2 for i in range(31)]          # 계속 하락 → RSI < 30
        tags, nums = find_setups(falling)
        self.assertIn("oversold", tags)
        self.assertLess(nums["rsi"], 30)
        tags2, _ = find_setups(falling + [falling[-1] + 1])   # 전날 과매도 + 오늘 상승
        self.assertIn("oversold_bounce", tags2)


class FindSignalsTest(unittest.TestCase):
    def test_not_enough_bars(self):
        res = find_signals(flat(MIN_BARS - 1))
        self.assertFalse(res["available"])
        self.assertEqual(res["signals"], [])

    def test_labels_and_numbers(self):
        res = find_signals(flat(35) + [101.0], close_date="2026-11-25")
        self.assertTrue(res["available"])
        self.assertEqual([s["key"] for s in res["signals"]], ["breakout_20d"])
        self.assertEqual(res["signals"][0]["label"], "20일 신고가 돌파")
        self.assertEqual(res["close_date"], "2026-11-25")
        self.assertTrue(res["above_ma20"])

    def test_none_values_are_ignored(self):
        res = find_signals([None] + flat(35) + [101.0])
        self.assertTrue(res["available"])


if __name__ == "__main__":
    unittest.main()
