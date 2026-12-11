import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import portfolio_review as pr


def kis(ticker, name, qty, avg, value):
    return {"ticker": ticker, "name": name, "qty": qty, "avg_price": avg, "value": value}


def man(ticker, name, qty, value, cost, market="KR"):
    return {"ticker": ticker, "name": name, "market": market, "qty": qty, "value_krw": value, "cost_krw": cost}


class MergeTest(unittest.TestCase):
    def test_합치고_평가금액_순서로_정렬(self):
        out = pr.merge_positions([kis("005930", "삼성전자", 10, 70000, 800000)], [man("AAPL", "애플", 2, 900000, 800000, "US")])
        self.assertEqual([p["ticker"] for p in out], ["AAPL", "005930"])
        self.assertEqual(out[1]["pnl_krw"], 100000)
        self.assertAlmostEqual(out[1]["pnl_rate"], 100000 / 700000 * 100)

    def test_같은_종목은_수량과_금액을_더함(self):
        out = pr.merge_positions([kis("005930", "삼성전자", 10, 70000, 800000)], [man("005930", "삼성전자", 5, 400000, 350000)])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["qty"], 15)
        self.assertEqual(out[0]["value_krw"], 1200000)
        self.assertEqual(out[0]["source"], "both")

    def test_평단을_모르면_손익은_비워둠(self):
        out = pr.merge_positions([kis("005930", "삼성전자", 10, None, 800000)], [])
        self.assertIsNone(out[0]["pnl_rate"])


class FactsTest(unittest.TestCase):
    def test_비중과_합계(self):
        pos = pr.merge_positions([], [man("A", "가", 1, 600, 500), man("B", "나", 1, 300, 400), man("C", "다", 1, 100, 100, "US")])
        f = pr.portfolio_facts(pos, cash=1000)
        self.assertEqual(f["total_value"], 1000)
        self.assertAlmostEqual(f["top1_weight"], 60)
        self.assertEqual(f["top1_name"], "가")
        self.assertAlmostEqual(f["us_weight"], 10)
        self.assertAlmostEqual(f["cash_weight"], 50)
        self.assertEqual([x["name"] for x in f["losers"]], ["나"])   # -25%

    def test_현재가를_못_받은_종목은_합계에서_빠지고_개수만_알림(self):
        pos = pr.merge_positions([], [man("A", "가", 1, 100, 100), man("B", "나", 1, None, 100)])
        f = pr.portfolio_facts(pos)
        self.assertEqual(f["unpriced"], 1)
        self.assertEqual(f["total_value"], 100)

    def test_빈_계좌도_에러_없이(self):
        f = pr.portfolio_facts([])
        self.assertEqual(f["count"], 0)
        self.assertEqual(pr.checkpoints(f), [])


class CheckpointTest(unittest.TestCase):
    def ids(self, positions, cash=None):
        f = pr.portfolio_facts(pr.merge_positions([], positions), cash)
        return {c["id"]: c for c in pr.checkpoints(f)}

    def test_한_종목_절반_이상이면_쏠림_경고(self):
        c = self.ids([man("A", "가", 1, 700, 700), man("B", "나", 1, 300, 300), man("C", "다", 1, 100, 100)])
        self.assertEqual(c["concentration"]["level"], "watch")

    def test_손실_큰_종목(self):
        c = self.ids([man("A", "가", 1, 80, 100), man("B", "나", 1, 100, 100), man("C", "다", 1, 100, 100)])
        self.assertIn("losers", c)

    def test_모두_국내면_알려줌(self):
        c = self.ids([man("A", "가", 1, 100, 100), man("B", "나", 1, 100, 100), man("C", "다", 1, 100, 100)])
        self.assertIn("market", c)

    def test_예수금_거의_없음(self):
        c = self.ids([man("A", "가", 1, 1000, 1000), man("B", "나", 1, 1000, 1000), man("C", "다", 1, 1000, 1000)], cash=10)
        self.assertIn("cash", c)

    def test_문구에_사고팔라는_지시가_없음(self):
        f = pr.portfolio_facts(pr.merge_positions([], [man("A", "가", 1, 900, 600), man("B", "나", 1, 50, 100)]), 5)
        text = " ".join(c["title"] + c["detail"] for c in pr.checkpoints(f)) + pr.fallback_summary(f, pr.checkpoints(f))
        for bad in ("사세요", "파세요", "매수하", "매도하", "팔아야", "사야"):
            self.assertNotIn(bad, text)


class SummaryTest(unittest.TestCase):
    def test_프롬프트에_제약과_숫자가_담김(self):
        f = pr.portfolio_facts(pr.merge_positions([], [man("A", "가", 1, 600, 500)]))
        items = {"A": {"name": "가", "weight": 100, "pnl_rate": 20.0, "label": "지켜보기", "reasons": ["뉴스 중립"]}}
        prompt = pr.build_prompt(f, pr.checkpoints(f), items)
        self.assertIn("가", prompt)
        self.assertIn("+20.0%", prompt)
        self.assertIn("투자 판단과 책임은 본인에게 있어요", pr.SUMMARY_SYSTEM)
        self.assertIn("예측하지", pr.SUMMARY_SYSTEM)

    def test_대체_요약은_이유를_앞에_붙이고_고지로_끝남(self):
        f = pr.portfolio_facts(pr.merge_positions([], [man("A", "가", 1, 600, 500)]))
        s = pr.fallback_summary(f, pr.checkpoints(f), "AI 하루 한도가 다 찼어요.")
        self.assertTrue(s.startswith("AI 하루 한도"))
        self.assertTrue(s.endswith("본인에게 있어요."))


if __name__ == "__main__":
    unittest.main()


class StressTest(unittest.TestCase):
    def test_risk_stats_beta(self):
        import datetime as dt
        d0 = dt.date(2024, 1, 1)
        rng = __import__("random").Random(1)
        bench, stock, b, s = [], [], 100.0, 100.0
        for i in range(300):
            r = rng.gauss(0, 0.01)
            b *= 1 + r
            s *= 1 + 2 * r          # 시장의 정확히 2배로 움직이는 종목
            bench.append((d0 + dt.timedelta(days=i), b))
            stock.append((d0 + dt.timedelta(days=i), s))
        st = pr.risk_stats(stock, bench)
        self.assertAlmostEqual(st["beta"], 2.0, places=1)
        self.assertEqual(st["low60"], min(c for _, c in stock[-60:]))
        self.assertEqual(pr.risk_stats(stock[:30], bench), {})   # 기록이 짧으면 계산 안 함

    def test_stress(self):
        pos = [{"ticker": "A", "name": "가", "weight": 60.0, "value_krw": 600, "tone": "good"},
               {"ticker": "B", "name": "나", "weight": 30.0, "value_krw": 300, "tone": "bad"},
               {"ticker": "C", "name": "다", "weight": 10.0, "value_krw": 100, "tone": "good"}]
        stats = {"A": {"beta": 1.0, "vol": 20, "low60": 90, "last": 100}, "B": {"beta": 2.0, "vol": 30, "low60": 50, "last": 100}}
        r = pr.stress_test(pos, stats)
        self.assertEqual([h["name"] for h in r["heavy"]], ["가", "나"])
        # 베타 아는 비중 90%: (0.6*1 + 0.3*2) * -10 = -12 → 90% 기준으로 맞추면 -13.3%
        self.assertEqual(r["est_drop_pct"], -13.3)
        self.assertEqual(r["covered_weight"], 90.0)
        self.assertEqual([x["cash_candidate"] for x in r["rows"]], [False, True, False])
        self.assertEqual(r["rows"][1]["low60_pct"], -50.0)
