"""종목 한눈에 보기(5개 축 점수)와 컨센서스 해석 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scorecard import scorecard  # noqa: E402
from street import parse_kr, parse_us  # noqa: E402


class ScorecardTest(unittest.TestCase):
    def test_axes_and_missing_values(self):
        s = {a["id"]: a["score"] for a in scorecard({"rev_growth": 25, "ni_growth": 12, "roe": 22, "op_margin": 3,
                                                       "debt_ratio": 250, "per": -5, "pbr": None, "div_yield": None})}
        self.assertEqual(s["growth"], 4.5)     # 5점 + 4점
        self.assertEqual(s["profit"], 3.5)     # ROE 5점 + 영업이익률 3%는 2점
        self.assertEqual(s["safety"], 1)       # 부채비율 250%
        self.assertEqual(s["value"], 1)        # 적자 PER은 1점, PBR 없음은 빼고 평균
        self.assertIsNone(s["dividend"])       # 배당 정보 없음

    def test_zero_dividend_is_lowest_not_missing(self):
        s = {a["id"]: a["score"] for a in scorecard({"div_yield": 0})}
        self.assertEqual(s["dividend"], 1)


class StreetTest(unittest.TestCase):
    def test_kr_consensus_and_reports(self):
        d = {"consensusInfo": {"recommMean": "4.00", "priceTargetMean": "460,952", "createDate": "2026-12-10"},
             "researches": [{"bnm": "미래에셋증권", "tit": "제목", "wdt": "20261030"}]}
        r = parse_kr(d, 230476)
        self.assertEqual(r["consensus"]["opinion"], "매수")
        self.assertEqual(r["consensus"]["upside_pct"], 100.0)
        self.assertEqual(r["reports"][0]["date"], "2026-10-30")

    def test_kr_without_consensus(self):
        self.assertIsNone(parse_kr({}, 1000)["consensus"])

    def test_us_events_only_future_earnings(self):
        today = dt.date(2026, 12, 11)
        cal = {"Earnings Date": [dt.date(2027, 2, 25)], "Ex-Dividend Date": dt.date(2026, 12, 2)}
        r = parse_us({"targetMeanPrice": 232.6, "recommendationKey": "buy", "numberOfAnalystOpinions": 59}, cal, 200, today)
        self.assertEqual(r["consensus"]["opinion"], "매수")
        self.assertEqual([e["label"] for e in r["events"]], ["실적 발표 예정", "배당락일 (지남)"])
        past = parse_us({}, {"Earnings Date": [dt.date(2026, 11, 1)]}, 200, today)
        self.assertEqual(past["events"], [])
        self.assertIsNone(past["consensus"])


if __name__ == "__main__":
    unittest.main()
