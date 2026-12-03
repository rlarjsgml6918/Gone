"""stock_search 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stock_search import clean_query, norm_ticker, parse_ac, rank_local  # noqa: E402


def ac(code, name, nation="KOR", type_code="KOSPI", category="stock"):
    return {"code": code, "name": name, "typeCode": type_code, "typeName": "x", "nationCode": nation, "category": category}


class ParseTest(unittest.TestCase):
    def test_keeps_only_korea_and_usa(self):
        data = {"items": [ac("005930", "삼성전자"), ac("6178", "일본우정", "JPN", "TOKYO"), ac("02812", "홍콩", "HKG", "HONG_KONG"),
                          ac("AAPL", "애플", "USA", "NASDAQ")]}
        out = parse_ac(data)
        self.assertEqual([(i["ticker"], i["market"]) for i in out], [("005930", "KR"), ("AAPL", "US")])
        self.assertEqual(out[0]["exchange"], "코스피")
        self.assertEqual(out[1]["exchange"], "나스닥")

    def test_us_ticker_with_space_becomes_dot(self):
        self.assertEqual(norm_ticker("BRK B", "US"), "BRK.B")
        self.assertEqual(norm_ticker("brk b", "US"), "BRK.B")
        self.assertEqual(norm_ticker("0126Z0", "KR"), "0126Z0")          # 국내 코드는 글자가 섞여도 그대로
        out = parse_ac({"items": [ac("BRK B", "버크셔 해서웨이", "USA", "NYSE")]})
        self.assertEqual(out[0]["ticker"], "BRK.B")

    def test_dedupes_limits_and_skips_bad_rows(self):
        data = {"items": [ac("005930", "삼성전자"), ac("005930", "삼성전자"), {"code": "X"}, "문자열", None,
                          ac("", "이름만"), ac("A", "")] + [ac(f"{i:06d}", f"종목{i}") for i in range(20)]}
        out = parse_ac(data, limit=5)
        self.assertEqual(len(out), 5)
        self.assertEqual(len({i["ticker"] for i in out}), 5)

    def test_broken_responses(self):
        for bad in (None, {}, {"items": None}, {"items": "x"}, [], "문자열"):
            self.assertEqual(parse_ac(bad), [])


class LocalSearchTest(unittest.TestCase):
    ROWS = [{"ticker": "005930", "name": "삼성전자", "market": "KR"}, {"ticker": "005935", "name": "삼성전자우", "market": "KR"},
            {"ticker": "009150", "name": "삼성전기", "market": "KR"}, {"ticker": "028260", "name": "삼성물산", "market": "KR"},
            {"ticker": "NVDA", "name": "엔비디아", "market": "US"}, {"ticker": "035720", "name": "카카오", "market": "KR"},
            {"ticker": "377300", "name": "카카오페이", "market": "KR"}]

    def test_exact_then_prefix_then_contains(self):
        out = rank_local("카카오", self.ROWS)
        self.assertEqual([r["ticker"] for r in out], ["035720", "377300"])         # 이름이 정확히 같은 쪽이 먼저
        out = rank_local("전자", self.ROWS)
        self.assertEqual({r["ticker"] for r in out}, {"005930", "005935"})         # 중간에 포함돼도 찾음

    def test_code_and_ticker_and_spaces(self):
        self.assertEqual(rank_local("005930", self.ROWS)[0]["ticker"], "005930")
        self.assertEqual(rank_local("nvda", self.ROWS)[0]["ticker"], "NVDA")
        self.assertEqual(rank_local("삼성 전자", self.ROWS)[0]["ticker"], "005930")  # 띄어쓰기는 무시

    def test_empty_and_no_match(self):
        self.assertEqual(rank_local("", self.ROWS), [])
        self.assertEqual(rank_local("없는종목", self.ROWS), [])
        self.assertEqual(len(rank_local("삼성", self.ROWS, limit=2)), 2)

    def test_clean_query(self):
        self.assertEqual(clean_query("  삼성   전자  "), "삼성 전자")
        self.assertEqual(clean_query(None), "")
        self.assertEqual(len(clean_query("가" * 100)), 30)


if __name__ == "__main__":
    unittest.main()
