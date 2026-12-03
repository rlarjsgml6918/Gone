"""simulator 계산 함수 테스트 (네트워크 없이, 계좌 파일은 임시 폴더에)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import simulator as sim  # noqa: E402


class AccountTest(unittest.TestCase):
    def test_new_account_has_2_million(self):
        a = sim.new_account()
        self.assertEqual(a["cash"], 2_000_000)
        self.assertEqual(a["positions"], {})

    def test_buy_kr_deducts_cash_and_fee(self):
        a = sim.new_account()
        t = sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=10, price=100_000.0, fx=1400.0)
        self.assertEqual(t["gross_krw"], 1_000_000)
        self.assertEqual(t["fee_krw"], 150)                          # 0.015%
        self.assertAlmostEqual(a["cash"], 2_000_000 - 1_000_150)
        self.assertEqual(a["positions"]["005930"]["qty"], 10)
        self.assertAlmostEqual(a["positions"]["005930"]["cost_krw"], 1_000_150)   # 수수료가 원가에 포함

    def test_buy_us_uses_fx(self):
        a = sim.new_account()
        sim.buy(a, ticker="NVDA", name="엔비디아", market="US", qty=2, price=150.0, fx=1400.0)
        self.assertAlmostEqual(a["positions"]["NVDA"]["cost_krw"], 2 * 150 * 1400 * 1.001)

    def test_cannot_buy_more_than_cash(self):
        a = sim.new_account()
        with self.assertRaises(sim.OrderError):
            sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=30, price=100_000.0, fx=1400.0)
        self.assertEqual(a["cash"], 2_000_000)                         # 실패한 주문은 계좌를 건드리지 않음
        self.assertEqual(a["trades"], [])

    def test_bad_orders(self):
        a = sim.new_account()
        for bad in (0, -1, 1.5, "3"):
            with self.assertRaises(sim.OrderError):
                sim.buy(a, ticker="005930", name="X", market="KR", qty=bad, price=1000.0, fx=1400.0)
        with self.assertRaises(sim.OrderError):
            sim.buy(a, ticker="005930", name="X", market="KR", qty=1, price=None, fx=1400.0)
        with self.assertRaises(sim.OrderError):
            sim.sell(a, ticker="005930", qty=1, price=1000.0, fx=1400.0)          # 안 가진 종목

    def test_sell_realizes_pnl_with_tax(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=10, price=100_000.0, fx=1400.0)
        t = sim.sell(a, ticker="005930", qty=4, price=110_000.0, fx=1400.0)
        gross = 440_000
        self.assertEqual(t["gross_krw"], gross)
        self.assertEqual(t["tax_krw"], round(gross * 0.002))
        cost_part = 1_000_150 * 4 / 10
        proceeds = gross - gross * 0.00015 - gross * 0.002
        self.assertAlmostEqual(t["pnl_krw"], proceeds - cost_part, delta=1)
        self.assertEqual(a["positions"]["005930"]["qty"], 6)
        self.assertAlmostEqual(a["positions"]["005930"]["cost_krw"], 1_000_150 - cost_part)
        self.assertAlmostEqual(a["realized"], proceeds - cost_part)

    def test_sell_all_removes_position_and_cannot_oversell(self):
        a = sim.new_account()
        sim.buy(a, ticker="000660", name="SK하이닉스", market="KR", qty=2, price=500_000.0, fx=1400.0)
        with self.assertRaises(sim.OrderError):
            sim.sell(a, ticker="000660", qty=3, price=500_000.0, fx=1400.0)
        sim.sell(a, ticker="000660", qty=2, price=500_000.0, fx=1400.0)
        self.assertNotIn("000660", a["positions"])

    def test_us_sell_has_no_kr_tax(self):
        a = sim.new_account()
        sim.buy(a, ticker="NVDA", name="엔비디아", market="US", qty=1, price=100.0, fx=1400.0)
        t = sim.sell(a, ticker="NVDA", qty=1, price=100.0, fx=1400.0)
        self.assertEqual(t["tax_krw"], 0)
        self.assertLess(t["pnl_krw"], 0)                               # 같은 가격이면 수수료만큼 손실

    def test_roundtrip_storage(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=1, price=100_000.0, fx=1400.0)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sub", "acct.json")
            sim.save_account(a, p)
            self.assertEqual(sim.load_account(p)["positions"]["005930"]["qty"], 1)
            self.assertEqual(os.listdir(os.path.dirname(p)), ["acct.json"])     # 임시 파일이 남지 않음
            with open(p, "w", encoding="utf-8") as f:
                f.write("깨진 파일{")
            self.assertEqual(sim.load_account(p)["cash"], 2_000_000)             # 깨지면 새 계좌
        self.assertEqual(sim.load_account("없는/경로.json")["cash"], 2_000_000)

    def test_trade_history_is_capped(self):
        a = sim.new_account()
        a["cash"] = 1e12
        for i in range(sim.MAX_TRADES_KEPT + 20):      # 같은 주문을 연달아 넣어도 중복으로 막히지 않게 시각을 충분히 벌려서 넣음
            sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=1, price=1000.0, fx=1400.0, now=1_000_000.0 + i * 10)
        self.assertEqual(len(a["trades"]), sim.MAX_TRADES_KEPT)


class DuplicateGuardTest(unittest.TestCase):
    def test_same_order_within_seconds_is_rejected(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0)
        with self.assertRaises(sim.OrderError) as cm:
            sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0)
        self.assertIn("똑같은 주문", str(cm.exception))
        self.assertEqual(a["positions"]["005930"]["qty"], 3)                 # 두 번째는 반영되지 않음
        self.assertEqual(len(a["trades"]), 1)

    def test_different_quantity_side_or_ticker_is_allowed(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0)
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=2, price=10_000.0, fx=1400.0)     # 수량이 다름
        sim.buy(a, ticker="000660", name="SK하이닉스", market="KR", qty=3, price=10_000.0, fx=1400.0)   # 종목이 다름
        sim.sell(a, ticker="005930", qty=3, price=10_000.0, fx=1400.0)                                   # 방향이 다름
        self.assertEqual(a["positions"]["005930"]["qty"], 2)

    def test_same_order_after_window_is_allowed(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0)
        later = a["trades"][-1]["ts"] + sim.DUPLICATE_WINDOW_SEC + 1
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0, now=later)
        self.assertEqual(a["positions"]["005930"]["qty"], 6)

    def test_old_trades_without_timestamp_never_block(self):
        a = sim.new_account()
        a["trades"].append({"side": "buy", "ticker": "005930", "qty": 3, "at": "2026-01-01 00:00:00"})   # 예전 형식 기록
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=3, price=10_000.0, fx=1400.0)
        self.assertEqual(a["positions"]["005930"]["qty"], 3)

    def test_sell_double_click_is_blocked_too(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=4, price=10_000.0, fx=1400.0,
                now=1000.0)
        sim.sell(a, ticker="005930", qty=2, price=10_000.0, fx=1400.0, now=2000.0)
        with self.assertRaises(sim.OrderError):
            sim.sell(a, ticker="005930", qty=2, price=10_000.0, fx=1400.0, now=a["trades"][-1]["ts"] + 1)
        self.assertEqual(a["positions"]["005930"]["qty"], 2)


class ValuationTest(unittest.TestCase):
    def _account(self):
        a = sim.new_account()
        sim.buy(a, ticker="005930", name="삼성전자", market="KR", qty=10, price=100_000.0, fx=1400.0)
        return a

    def test_profit_and_totals(self):
        a = self._account()
        v = sim.valuation(a, {"005930": {"price": 110_000.0, "change_rate": 10.0}}, 1400.0)
        p = v["positions"][0]
        self.assertEqual(p["value_krw"], 1_100_000)
        self.assertAlmostEqual(p["pnl_krw"], 1_100_000 - 1_000_150)
        self.assertAlmostEqual(v["total"], a["cash"] + 1_100_000)
        self.assertAlmostEqual(v["pnl_krw"], v["total"] - 2_000_000)
        self.assertAlmostEqual(p["day_change_krw"], 100_000, delta=1)            # 어제 100만원 → 오늘 110만원
        self.assertTrue(v["priced_all"])

    def test_missing_quote_is_not_counted_as_zero(self):
        a = self._account()
        v = sim.valuation(a, {"005930": {"price": None, "change_rate": None}}, 1400.0)
        self.assertFalse(v["priced_all"])
        self.assertEqual(v["stock_value"], 0)
        self.assertIsNone(v["positions"][0]["pnl_krw"])

    def test_us_position_follows_fx(self):
        a = sim.new_account()
        sim.buy(a, ticker="NVDA", name="엔비디아", market="US", qty=2, price=100.0, fx=1400.0)
        v1 = sim.valuation(a, {"NVDA": {"price": 100.0, "change_rate": 0.0}}, 1400.0)
        v2 = sim.valuation(a, {"NVDA": {"price": 100.0, "change_rate": 0.0}}, 1500.0)   # 주가 그대로, 환율만 상승
        self.assertGreater(v2["positions"][0]["value_krw"], v1["positions"][0]["value_krw"])

    def test_visit_changes(self):
        a = self._account()
        v = sim.valuation(a, {"005930": {"price": 100_000.0, "change_rate": 0.0}}, 1400.0)
        self.assertIsNone(sim.visit_changes(a, {})["since"])                     # 첫 접속
        a["snapshot"] = sim.make_snapshot(v)
        out = sim.visit_changes(a, {"005930": {"price": 105_000.0}})
        self.assertEqual(out["changes"]["005930"], 5.0)


class JudgeTest(unittest.TestCase):
    UP = [100 + i for i in range(30)]
    DOWN = [130 - i for i in range(30)]

    def test_good_signals_hold(self):
        j = sim.judge({"pnl_rate": 3.0}, self.UP, ["positive", "positive", "negative"], 60.0)
        self.assertEqual(j["stance"], "hold")
        self.assertEqual(j["score"], 2)
        self.assertEqual(j["notes"], [])

    def test_bad_signals_reduce_and_loss_note(self):
        j = sim.judge({"pnl_rate": -15.0}, self.DOWN, ["negative", "negative", "positive"], 40.0)
        self.assertEqual(j["stance"], "reduce")
        self.assertTrue(any("손절" in n for n in j["notes"]))

    def test_overheated_rsi_lowers_score(self):
        j = sim.judge({"pnl_rate": 25.0}, self.UP, [], 80.0)
        self.assertEqual(j["score"], 0)                                           # 추세 +1, 과열 -1
        self.assertTrue(any("이익" in n for n in j["notes"]))

    def test_no_data_is_safe(self):
        j = sim.judge({"pnl_rate": None}, [], [], None)
        self.assertIn(j["stance"], sim.STANCES)
        self.assertEqual(j["notes"], [])


if __name__ == "__main__":
    unittest.main()
