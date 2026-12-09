"""주식 카테고리 · 미국: 야후 결과 한 줄 해석, 받은 값으로 한 번 더 거르기, 카테고리 정의 (네트워크 없음)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from screener import build_pick_prompt, caution_flags, filter_items  # noqa: E402
from us_screener import US_COLUMNS, US_SCREEN_BY_ID, US_SCREENS, build_query, shape_result, us_item  # noqa: E402

FX = 1400.0


def q(sym="NVDA", **kw):
    base = {"symbol": sym, "quoteType": "EQUITY", "regularMarketPrice": 100.0, "regularMarketChangePercent": 1.5,
            "marketCap": 2e10, "trailingPE": 15.0, "priceToBook": 2.0, "dividendYield": 4.0,
            "epsTrailingTwelveMonths": 5.0, "epsForward": 6.0, "fiftyTwoWeekHigh": 125.0, "exchange": "NMS", "shortName": "X Corp"}
    base.update(kw)
    return base


class UsItemTest(unittest.TestCase):
    def test_parses_yahoo_row(self):
        it = us_item(q(), FX)
        self.assertEqual(it["name"], "엔비디아")                     # 한글 이름
        self.assertEqual((it["exchange"], it["market"], it["price_text"]), ("NASDAQ", "US", "$100.00"))
        self.assertEqual(it["price_krw"], 140000.0)
        self.assertEqual(it["size"], "mid")                          # 100억~1,000억 달러
        self.assertEqual((it["per"], it["pbr"], it["div_yield"]), (15.0, 2.0, 4.0))
        self.assertEqual(it["eps_growth"], 20.0)                     # 6 / 5 - 1
        self.assertEqual(it["from_high"], -20.0)                     # 100 / 125 - 1

    def test_loss_and_non_equity(self):
        self.assertIsNone(us_item(q(trailingPE=-3.0), FX)["per"])    # 적자면 PER 없음
        self.assertIsNone(us_item(q(quoteType="ETF"), FX))
        self.assertIsNone(us_item(q(regularMarketPrice=None), FX))
        self.assertEqual(us_item(q(exchange="NYQ"), FX)["exchange"], "NYSE")


class ShapeResultTest(unittest.TestCase):
    def test_local_check_drops_bad_rows_and_ranks(self):
        s = US_SCREEN_BY_ID["dividend"]                               # 배당 3.5~12%, PER 0.1~25
        quotes = [q("A", dividendYield=5.0), q("B", dividendYield=84.0), q("C", trailingPE=None), q("D", dividendYield=3.6)]
        r = shape_result(s, quotes, FX, 428)
        self.assertEqual([it["ticker"] for it in r["items"]], ["A", "D"])
        self.assertEqual([it["rank"] for it in r["items"]], [1, 2])
        self.assertEqual((r["total"], r["universe"], r["market"]), (2, 428, "US"))
        self.assertEqual(r["columns"][0]["fmt"], "usd")

    def test_us_items_work_with_shared_helpers(self):
        items = [us_item(q("A", exchange="NMS", regularMarketPrice=5.0), FX), us_item(q("B", exchange="NYQ"), FX)]
        self.assertEqual([i["ticker"] for i in filter_items(items, exchange="NYSE")], ["B"])
        self.assertEqual([i["ticker"] for i in filter_items(items, max_price=10)], ["A"])     # 달러 기준
        self.assertNotIn("주가가 1,000원 미만이라 등락이 클 수 있어요", caution_flags(items[0]))  # $5는 7,000원
        self.assertIn("$5.00", build_pick_prompt("t", "d", ["f"], items[:1], basis="야후"))


class UsScreensTest(unittest.TestCase):
    def test_definitions_are_complete(self):
        self.assertEqual(len({s["id"] for s in US_SCREENS}), len(US_SCREENS))
        for s in US_SCREENS:
            for k in ("title", "desc", "filters", "cols", "sort", "conds", "local"):
                self.assertIn(k, s, s["id"])
            self.assertTrue(set(s["cols"]) <= set(US_COLUMNS), s["id"])
            self.assertIsNotNone(build_query(s["conds"]))


if __name__ == "__main__":
    unittest.main()
