"""stock_analysis 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stock_analysis import (baseline_returns, classify_headline, compare_to_baseline, compute_outlook, detect_events,  # noqa: E402
                            forward_return, price_range, signal_track_record, summarize_returns)

D0 = dt.date(2026, 1, 1)


def series_from(prices):
    return [(D0 + dt.timedelta(days=i), float(p)) for i, p in enumerate(prices)]


class HeadlineTest(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify_headline("삼성전자, 목표주가 상향…HBM 수혜 기대"), "positive")
        self.assertEqual(classify_headline("목표주가 하향, 실적 부진 우려"), "negative")
        self.assertEqual(classify_headline("수주 기대에도 주가 급락"), "negative")      # 악재가 섞이면 호재로 안 셈
        self.assertEqual(classify_headline("주주총회 개최"), "neutral")


class EventTest(unittest.TestCase):
    def setUp(self):
        prices = [100] * 10 + [110] + [110] * 10 + [99] + [99] * 10 + [150] + [150] * 5
        self.s = series_from(prices)

    def test_detects_big_moves_newest_first(self):
        ev = detect_events(self.s, market="US")
        self.assertEqual([e["change_pct"] for e in ev], [51.52, -10.0, 10.0])

    def test_kr_limit_drops_impossible_move(self):
        ev = detect_events(self.s, market="KR")                     # +51.5%는 한국 가격제한폭(±30%) 밖 → 데이터 오류
        self.assertNotIn(51.52, [e["change_pct"] for e in ev])

    def test_other_source_disagreement_dropped(self):
        other = {d: c for d, c in self.s}
        other[self.s[10][0]] = 100.0                                # 다른 출처에서는 그날 변동 없음 → 제외
        ev = detect_events(self.s, other=other, market="US")
        self.assertNotIn(10.0, [e["change_pct"] for e in ev])

    def test_min_gap(self):
        s = series_from([100, 120, 100, 120, 100] + [100] * 10)
        self.assertEqual(len(detect_events(s, market="US", min_gap_days=5)), 1)


class ReturnTest(unittest.TestCase):
    def test_forward_return_uses_next_trading_day(self):
        s = series_from(list(range(100, 140)))
        self.assertAlmostEqual(forward_return(s, D0, horizon=10), 110 / 100 - 1)
        self.assertIsNone(forward_return(s, D0 + dt.timedelta(days=35), horizon=10))   # 미래 데이터 부족

    def test_summarize_and_baseline(self):
        self.assertEqual(summarize_returns([0.1, -0.05, None, 0.02]),
                         {"count": 3, "up_count": 2, "up_ratio": 66.7, "avg_pct": 2.33})
        b = baseline_returns(series_from(list(range(100, 160))), D0, horizon=20)
        self.assertEqual(b["up_ratio"], 100.0)


class VerdictTest(unittest.TestCase):
    BASE = {"count": 200, "up_ratio": 64.8, "avg_pct": 7.65}

    def test_worse_even_if_average_positive(self):
        # 삼성전자 실제 사례: 호재 뒤 평균 +7.23%였지만 평소(+7.65%, 64.8%)보다 못함 → '덜 올랐다'
        v = compare_to_baseline({"count": 49, "up_ratio": 61.2, "avg_pct": 7.23}, self.BASE)
        self.assertEqual(v["verdict"], "same")
        v = compare_to_baseline({"count": 49, "up_ratio": 55.0, "avg_pct": 5.0}, self.BASE)
        self.assertEqual(v["verdict"], "worse")

    def test_better_and_few(self):
        self.assertEqual(compare_to_baseline({"count": 30, "up_ratio": 75.0, "avg_pct": 9.0}, self.BASE)["verdict"], "better")
        self.assertEqual(compare_to_baseline({"count": 3, "up_ratio": 100.0, "avg_pct": 9.0}, self.BASE)["verdict"], "few")


class RangeAndSignalTest(unittest.TestCase):
    def test_price_range_order_and_grade(self):
        prices = [100 * (1.02 if i % 2 else 0.985) ** (i % 7) for i in range(90)]
        pr = price_range(series_from(prices))
        self.assertLess(pr["low"], pr["mid"])
        self.assertLess(pr["mid"], pr["high"])
        self.assertIn(pr["grade"], ("낮음", "보통", "높음"))

    def test_signal_track_record_counts_breakout(self):
        prices = [100] * 35 + [101 + i for i in range(30)]          # 계속 신고가 → 20일 신고가 돌파가 여러 번
        rec = signal_track_record(series_from(prices), horizon=5)
        self.assertIn("breakout_20d", rec)
        self.assertEqual(rec["breakout_20d"]["label"], "20일 신고가 돌파")
        self.assertEqual(rec["breakout_20d"]["up_ratio"], 100.0)


class OutlookTest(unittest.TestCase):
    SIG = {"breakout_20d": {"label": "20일 신고가 돌파", "verdict": {"verdict": "better"}},
           "oversold": {"label": "과매도", "verdict": {"verdict": "worse"}}}

    def test_better_news_record_is_positive(self):
        o = compute_outlook("better", 0, 0, [], {})
        self.assertTrue(o["positive"])
        self.assertEqual(o["score"], 2)

    def test_same_record_needs_other_good_evidence(self):
        self.assertFalse(compute_outlook("same", 0, 0, [], {})["positive"])           # 아무 근거 없음 → 중립
        self.assertTrue(compute_outlook("same", 3, 1, [], {})["positive"])            # 지금 뉴스가 호재 우세 → 긍정

    def test_any_bad_evidence_blocks_positive(self):
        o = compute_outlook("better", 5, 0, ["oversold"], self.SIG)                   # 점수는 높아도 나쁜 신호가 하나 있으면 탈락
        self.assertFalse(o["positive"])
        self.assertEqual(o["label"], "부정")
        self.assertFalse(compute_outlook("worse", 5, 0, [], {})["positive"])           # 호재가 안 먹힌 종목
        self.assertFalse(compute_outlook("better", 0, 3, [], {})["positive"])          # 지금 악재 우세

    def test_active_signal_with_good_record_adds_score(self):
        o = compute_outlook("same", 1, 1, ["breakout_20d"], self.SIG)
        self.assertEqual(o["score"], 1)
        self.assertTrue(o["positive"])

    def test_few_samples_is_neutral(self):
        self.assertEqual(compute_outlook("few", 0, 0, [], {})["label"], "중립")


if __name__ == "__main__":
    unittest.main()
