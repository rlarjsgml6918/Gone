"""manual_holdings 테스트 (네트워크 없이, 임시 폴더에만 저장)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import manual_holdings as mh  # noqa: E402


def entry(ticker="005930", name="삼성전자", market="KR", qty=10, avg=70000):
    return mh.make_entry(ticker, name, market, qty, avg, now="2026-12-08 10:00")


class EntryTest(unittest.TestCase):
    def test_valid_entry(self):
        e = entry(" aapl ", "애플", "US", "3", "150.5")
        self.assertEqual((e["ticker"], e["qty"], e["avg_price"], e["market"]), ("AAPL", 3, 150.5, "US"))

    def test_rejects_bad_numbers_and_market(self):
        for qty, avg in ((0, 100), (-1, 100), (1.5, 100), ("abc", 100), (10, 0), (10, -5), (10, "x"), (10, float("nan")), (mh.MAX_QTY + 1, 100)):
            with self.assertRaises(mh.ManualError, msg=f"{qty}/{avg}"):
                entry(qty=qty, avg=avg)
        with self.assertRaises(mh.ManualError):
            mh.make_entry("", "이름", "KR", 1, 100)
        with self.assertRaises(mh.ManualError):
            mh.make_entry("005930", "이름", "JP", 1, 100)

    def test_name_falls_back_to_ticker_and_is_trimmed(self):
        self.assertEqual(mh.make_entry("KO", None, "US", 1, 60)["name"], "KO")
        self.assertEqual(len(mh.make_entry("KO", "가" * 100, "US", 1, 60)["name"]), 40)


class ListTest(unittest.TestCase):
    def test_upsert_replaces_same_ticker(self):
        rows = mh.upsert([], entry(qty=10))
        rows = mh.upsert(rows, entry(qty=25))
        self.assertEqual([(r["ticker"], r["qty"]) for r in rows], [("005930", 25)])

    def test_limit_blocks_new_ticker_but_allows_edit(self):
        rows = [entry(ticker=f"{i:06d}") for i in range(mh.MAX_HOLDINGS)]
        with self.assertRaises(mh.ManualError):
            mh.upsert(rows, entry(ticker="999999"))
        self.assertEqual(len(mh.upsert(rows, entry(ticker="000001", qty=2))), mh.MAX_HOLDINGS)      # 이미 있는 종목을 고치는 건 가능

    def test_remove(self):
        rows = mh.upsert(mh.upsert([], entry()), entry("AAPL", "애플", "US", 1, 100))
        self.assertEqual([r["ticker"] for r in mh.remove(rows, "aapl")], ["005930"])
        self.assertEqual(len(mh.remove(rows, "없는종목")), 2)


class StorageTest(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sub", "m.json")
            self.assertEqual(mh.load(path), [])                                          # 파일이 없으면 빈 목록
            mh.save([entry()], path)
            self.assertEqual(mh.load(path)[0]["name"], "삼성전자")

    def test_broken_file_is_empty_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.json")
            for bad in ("", "not json", '{"holdings": "x"}', '[1,2]', '{"holdings": [1, {"no": "ticker"}]}'):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(bad)
                self.assertEqual(mh.load(path), [], bad)


class ValuationTest(unittest.TestCase):
    def test_kr_and_us_with_missing_quote(self):
        rows = [entry(qty=10, avg=70000), entry("AAPL", "애플", "US", 2, 100), entry("000660", "SK하이닉스", "KR", 1, 100000)]
        quotes = {"005930": {"price": 77000, "change_rate": 10.0}, "AAPL": {"price": 150, "change_rate": 0.0}}   # SK하이닉스는 시세 없음
        v = mh.valuation(rows, quotes, 1300.0)
        s, by = v["summary"], {p["ticker"]: p for p in v["positions"]}
        self.assertEqual(by["005930"]["value_krw"], 770000)
        self.assertAlmostEqual(by["005930"]["pnl_rate"], 10.0)
        self.assertAlmostEqual(by["005930"]["day_change_krw"], 70000.0)                  # 10% 올라 770,000이 됐다면 하루 +70,000
        self.assertEqual(by["AAPL"]["value_krw"], 150 * 1300 * 2)
        self.assertIsNone(by["000660"]["value_krw"])                                      # 시세 없는 종목은 지어내지 않음
        self.assertFalse(s["priced_all"])
        self.assertEqual(s["cost"], 700000 + 100 * 1300 * 2)                             # 시세 없는 종목의 원가는 합계에서 뺌
        self.assertEqual([p["ticker"] for p in v["positions"]], ["005930", "AAPL", "000660"])      # 평가금액이 큰 순서, 시세 없는 종목은 맨 뒤

    def test_empty(self):
        v = mh.valuation([], {}, 1300.0)
        self.assertEqual(v["positions"], [])
        self.assertIsNone(v["summary"]["pnl_rate"])
        self.assertTrue(v["summary"]["priced_all"])


if __name__ == "__main__":
    unittest.main()
