"""market_rank / screener 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import datetime as dt  # noqa: E402

from market_rank import _streak, daily_start, flow_summary, fmt_krw, kr_row, normalize_candles, num, sort_rows  # noqa: E402
from screener import (SCREENS, apply_screen, build_pick_prompt, cagr, caution_flags, derive, filter_items,  # noqa: E402
                      parse_finance, screen_list, size_of, up_streak, up_years, validate_picks)


class NumberTest(unittest.TestCase):
    def test_num(self):
        self.assertEqual(num("1,234"), 1234.0)
        self.assertEqual(num("+5,140,224"), 5140224.0)
        self.assertEqual(num("-1.5"), -1.5)
        self.assertEqual(num("3.09%"), 3.09)
        self.assertEqual(num("6.13배"), 6.13)
        self.assertIsNone(num("N/A"))
        self.assertIsNone(num(None))

    def test_fmt_krw(self):
        self.assertEqual(fmt_krw(2.4e12), "2.4조원")
        self.assertEqual(fmt_krw(4.66e10), "466억원")
        self.assertEqual(fmt_krw(32_000_000), "3,200만원")
        self.assertEqual(fmt_krw(None), "—")


class RankRowTest(unittest.TestCase):
    RAW = {"itemCode": "000660", "stockName": "SK하이닉스", "stockEndType": "stock", "closePrice": "1,293,000",
           "compareToPreviousClosePrice": "56,000", "fluctuationsRatio": "4.53",
           "accumulatedTradingVolume": "1,926,323", "accumulatedTradingValue": "2,447,141", "marketValue": "9,138,912"}

    def test_units(self):
        r = kr_row(self.RAW, "KOSPI")
        self.assertEqual(r["price"], 1293000.0)
        self.assertAlmostEqual(r["value_krw"], 2_447_141e6)          # 거래대금은 백만원 단위
        self.assertAlmostEqual(r["cap_krw"], 9_138_912e8)            # 시가총액은 억원 단위
        self.assertEqual(r["value_text"], "2.4조원")
        self.assertFalse(r["is_etf"])

    def test_down_sign(self):
        r = kr_row({**self.RAW, "fluctuationsRatio": "-2.0", "compareToPreviousClosePrice": "26,000"}, "KOSPI")
        self.assertLess(r["change"], 0)

    def test_bad_rows_skipped(self):
        self.assertIsNone(kr_row({"itemCode": "1", "closePrice": "N/A"}, "KOSPI"))

    def test_sort_rows(self):
        rows = [{"value_krw": 1, "volume": 1, "cap_krw": 1, "change_rate": 5.0},
                {"value_krw": 3, "volume": 9, "cap_krw": 2, "change_rate": -7.0},
                {"value_krw": 2, "volume": 5, "cap_krw": 3, "change_rate": None}]
        self.assertEqual([r["value_krw"] for r in sort_rows(rows, "value")], [3, 2, 1])
        self.assertEqual(sort_rows(rows, "up")[0]["change_rate"], 5.0)
        self.assertEqual(sort_rows(rows, "down")[0]["change_rate"], -7.0)
        self.assertIsNone(sort_rows(rows, "up")[-1]["change_rate"])    # 값이 없는 종목은 맨 뒤


class CandleTest(unittest.TestCase):
    def test_normalize_drops_bad_rows_sorts_and_fixes_wicks(self):
        rows = [{"t": "2026-12-03", "o": 100, "h": 105, "l": 99, "c": 104, "v": 1000},
                {"t": "2026-12-01", "o": 90, "h": 95, "l": 88, "c": 92, "v": None},                 # 거래량이 없어도 봉은 살림
                {"t": "2026-12-02", "o": float("nan"), "h": 1, "l": 1, "c": 1, "v": 1},             # NaN 제외
                {"t": "2026-11-30", "o": 0, "h": 0, "l": 0, "c": 0, "v": 5},                        # 0 이하 제외
                {"t": "2026-11-29", "o": "x", "h": 1, "l": 1, "c": 1},                              # 숫자가 아님
                {"t": "2026-11-28"},                                                               # 열이 빠짐
                {"t": "2026-12-04", "o": 100, "h": 100, "l": 100, "c": 108, "v": -5}]               # 고가가 종가보다 낮음 → 보정, 음수 거래량 → 0
        out = normalize_candles(rows)
        self.assertEqual([c["t"] for c in out], ["2026-12-01", "2026-12-03", "2026-12-04"])         # 시간순
        self.assertEqual(out[0]["v"], 0.0)
        self.assertEqual(out[2]["h"], 108)                                                         # 고가가 종가를 포함하도록
        self.assertEqual(out[2]["v"], 0.0)
        self.assertTrue(all(c["l"] <= min(c["o"], c["c"]) and c["h"] >= max(c["o"], c["c"]) for c in out))

    def test_daily_start(self):
        today = dt.date(2026, 12, 3)
        self.assertEqual(daily_start("1m", today), dt.date(2026, 11, 2))
        self.assertEqual(daily_start("ytd", today), dt.date(2026, 1, 1))
        self.assertEqual(daily_start("1y", today), dt.date(2025, 12, 3))
        with self.assertRaises(KeyError):
            daily_start("5d", today)                                                               # 분봉 기간은 일봉 시작일이 없음


class FlowTest(unittest.TestCase):
    def test_streak(self):
        self.assertEqual(_streak([5, 3, 1, -2]), 3)
        self.assertEqual(_streak([-1, -4, 2]), -2)
        self.assertEqual(_streak([0, 1]), 0)
        self.assertEqual(_streak([]), 0)

    def test_flow_summary_and_double_buy(self):
        day = lambda f, o: {"date": "20261130", "foreign": f, "organ": o, "person": -(f + o), "price": 1000}
        row = {"ticker": "000660", "name": "X", "price": 1000, "price_text": "1,000원", "change_rate": 1.0}
        s = flow_summary(row, [day(10, 5), day(3, 2), day(1, 1)])
        self.assertTrue(s["both3"])
        self.assertEqual(s["foreign_krw"], 10_000)
        self.assertFalse(flow_summary(row, [day(10, 5), day(3, -2), day(1, 1)])["both3"])
        self.assertIsNone(flow_summary(row, []))


class ScreenerTest(unittest.TestCase):
    FIN_RAW = {"financeInfo": {
        "trTitleList": [{"key": "202312", "isConsensus": "N"}, {"key": "202412", "isConsensus": "N"},
                        {"key": "202512", "isConsensus": "N"}, {"key": "202612", "isConsensus": "Y"}],
        "rowList": [
            {"title": "매출액", "columns": {"202312": {"value": "1,000"}, "202412": {"value": "1,300"}, "202512": {"value": "1,690"}, "202612": {"value": "2,000"}}},
            {"title": "당기순이익", "columns": {"202312": {"value": "100"}, "202412": {"value": "120"}, "202512": {"value": "144"}, "202612": {"value": "-"}}},
            {"title": "ROE", "columns": {"202312": {"value": "10"}, "202412": {"value": "12"}, "202512": {"value": "16.5"}}},
            {"title": "부채비율", "columns": {"202512": {"value": "45.2"}}},
            {"title": "영업이익률", "columns": {"202512": {"value": "18.0"}}},
            {"title": "EPS", "columns": {"202512": {"value": "1,000"}, "202612": {"value": "1,500"}}},
            {"title": "BPS", "columns": {"202512": {"value": "10,000"}}},
            {"title": "주당배당금", "columns": {"202312": {"value": "100"}, "202412": {"value": "150"}, "202512": {"value": "200"}}},
        ]}}

    def test_up_streak(self):
        self.assertEqual(up_streak([110, 108, 105, 100, 101]), 3)      # 최신순: 3일 연속 상승
        self.assertEqual(up_streak([100, 101, 90]), 0)
        self.assertEqual(up_streak([100]), 0)

    def test_growth_helpers(self):
        self.assertEqual(cagr([100, 121]), 21.0)
        self.assertEqual(cagr([100, 110, 121]), 10.0)
        self.assertIsNone(cagr([-10, 50]))                 # 적자에서 시작하면 계산하지 않음
        self.assertIsNone(cagr([100]))
        self.assertEqual(up_years([1, 2, 3]), 2)
        self.assertEqual(up_years([3, 2, 4]), 1)
        self.assertEqual(up_years([None, 2, 4]), 1)
        self.assertEqual(size_of(2e12), "large")
        self.assertEqual(size_of(5e11), "mid")
        self.assertEqual(size_of(5e10), "small")

    def test_parse_finance(self):
        f = parse_finance(self.FIN_RAW)
        self.assertEqual(f["years"], ["202312", "202412", "202512"])   # 예상치 연도는 실적 목록에서 빠짐
        self.assertEqual(f["rev"], [1000, 1300, 1690])
        self.assertEqual(f["eps_cns"], 1500)
        self.assertEqual(f["debt"], [None, None, 45.2])

    def _stock(self, price=8000.0, cap=2e11, fin=None, closes=None, flows=None):
        base = {"ticker": "000001", "name": "테스트", "exchange": "KOSDAQ", "price": price, "change_rate": 1.0, "cap": cap}
        closes = closes if closes is not None else [110, 108, 106, 104, 102, 100, 98, 96, 94, 92, 90, 88, 86, 84, 82, 80, 78, 76, 74, 72, 70, 68]
        return derive(base, fin if fin is not None else parse_finance(self.FIN_RAW), closes,
                      flows if flows is not None else [{"foreign": 1, "organ": 1}] * 3)

    def test_derive(self):
        s = self._stock()
        self.assertEqual(s["per"], 8.0)                    # 8,000원 ÷ EPS 1,000
        self.assertEqual(s["pbr"], 0.8)
        self.assertEqual(s["div_yield"], 2.5)              # 배당 200 ÷ 8,000
        self.assertEqual(s["payout"], 20.0)
        self.assertEqual(s["rev_growth"], 30.0)            # 1,000 → 1,690 (2년) = 연 30%
        self.assertEqual(s["ni_growth"], 20.0)
        self.assertEqual(s["ni_up_years"], 2)
        self.assertEqual(s["dps_up_years"], 2)
        self.assertEqual(s["profit_years"], 3)
        self.assertEqual(s["eps_growth"], 50.0)
        self.assertEqual(s["size"], "mid")
        self.assertEqual(s["streak"], 21)
        self.assertTrue(s["both3"])

    def test_missing_finance_is_safe(self):
        s = self._stock(fin={}, closes=[], flows=[])
        for k in ("per", "pbr", "payout", "roe", "rev_growth", "ni_growth", "eps_growth", "streak", "ret20"):
            self.assertIsNone(s[k], k)
        self.assertEqual(s["div_yield"], 0.0)
        self.assertFalse(s["both3"])

    def test_small_growth_screen_and_sort(self):
        fast = self._stock()
        slow_fin = parse_finance(self.FIN_RAW)
        slow_fin["rev"] = [1000, 1100, 1250]                 # 매출 연 11.8% → 20% 조건 미달
        slow = {**self._stock(fin=slow_fin), "ticker": "000002"}
        big = {**self._stock(cap=5e12), "ticker": "000003"}  # 시가총액 3,000억 초과
        res = apply_screen([slow, fast, big], "small-growth")
        self.assertEqual([i["ticker"] for i in res["items"]], ["000001"])
        self.assertEqual(res["universe"], 3)
        self.assertEqual(res["sort"], {"key": "rev_growth", "dir": "desc"})
        self.assertIn("size", res["items"][0])

    def test_under_10k_needs_cheap_price(self):
        self.assertEqual(apply_screen([self._stock(price=8000.0)], "under-10k")["total"], 1)
        self.assertEqual(apply_screen([self._stock(price=12000.0)], "under-10k")["total"], 0)

    def test_every_screen_runs_on_missing_data(self):
        empty = self._stock(fin={}, closes=[], flows=[])
        for sc in SCREENS:
            self.assertEqual(apply_screen([empty], sc["id"])["total"], 0, sc["id"])   # 값이 없으면 어떤 조건도 통과하지 않음
        self.assertEqual(len(screen_list()), len(SCREENS))
        self.assertEqual(len({sc["id"] for sc in SCREENS}), len(SCREENS))


class PicksTest(unittest.TestCase):
    def _it(self, n, **kw):
        base = {"ticker": f"{n:06d}", "name": f"종목{n}", "exchange": "KOSPI", "size": "mid", "price": 5000.0, "change_rate": 1.0,
                "cap": 3e11, "cap_text": "3,000억원", "per": 8.0, "pbr": 1.0, "roe": 12.0, "rev_growth": 15.0, "ni_growth": 20.0,
                "op_margin": 10.0, "debt_ratio": 50.0, "div_yield": 2.0, "ret20": 1.0}
        return {**base, **kw}

    def test_filter_items(self):
        items = [self._it(1), self._it(2, size="small", exchange="KOSDAQ", price=900.0), self._it(3, price=30000.0)]
        self.assertEqual(len(filter_items(items)), 3)
        self.assertEqual([i["ticker"] for i in filter_items(items, size="small")], ["000002"])
        self.assertEqual([i["ticker"] for i in filter_items(items, exchange="KOSPI", max_price=10000)], ["000001"])
        self.assertEqual([i["ticker"] for i in filter_items(items, min_price=10000)], ["000003"])

    def test_caution_flags(self):
        self.assertEqual(caution_flags(self._it(1)), [])
        flags = caution_flags(self._it(2, cap=5e10, ni_growth=465.7, per=0.9, debt_ratio=200.0, price=800.0))
        self.assertEqual(len(flags), 5)

    def test_validate_picks_drops_bad_ids_and_duplicates(self):
        cands = [self._it(i) for i in range(1, 9)]
        raw = {"picks": [{"id": 2, "reason": "좋아요", "risk": "조심"}, {"id": 2, "reason": "중복"}, {"id": 99, "reason": "없는 번호"},
                         {"id": "3", "reason": "문자 번호"}, {"id": 4, "reason": ""}, {"id": 5, "reason": "정상"},
                         {"id": 6, "reason": "6"}, {"id": 7, "reason": "7"}, {"id": 8, "reason": "8"}, {"id": 1, "reason": "1"}]}
        out = validate_picks(raw, cands)
        self.assertEqual([p["ticker"] for p in out], ["000002", "000005", "000006", "000007", "000008"])   # 최대 5개
        self.assertEqual(out[0]["risk"], "조심")
        self.assertIsNone(out[1]["risk"])
        self.assertEqual(validate_picks("깨진 응답", cands), [])
        self.assertEqual(validate_picks({"picks": "x"}, cands), [])

    def test_prompt_lists_every_candidate(self):
        cands = [self._it(1), self._it(2, per=None)]
        text = build_pick_prompt("제목", "설명", ["조건A"], cands)
        self.assertIn("[1] 종목1", text)
        self.assertIn("[2] 종목2", text)
        self.assertIn("PER -", text)             # 값이 없으면 '-'
        self.assertIn("조건A", text)


if __name__ == "__main__":
    unittest.main()
