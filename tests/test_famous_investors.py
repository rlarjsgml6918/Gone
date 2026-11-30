"""famous_investors 13F 해석·분기 변화 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from famous_investors import diff_holdings, normalize_units, parse_info_table  # noqa: E402

# 실제 13F 정보표와 같은 구조 (네임스페이스 포함, 같은 종목이 계좌별로 여러 줄, 옵션 행 포함)
SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">
  <infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>037833100</cusip>
    <value>1000000</value><shrsOrPrnAmt><sshPrnamt>5000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt></infoTable>
  <infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>037833100</cusip>
    <value>200000</value><shrsOrPrnAmt><sshPrnamt>1000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt></infoTable>
  <infoTable><nameOfIssuer>NVIDIA CORP</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>67066G104</cusip>
    <value>300000</value><shrsOrPrnAmt><sshPrnamt>2000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
    <putCall>Call</putCall></infoTable>
  <infoTable><nameOfIssuer>SOME BOND</nameOfIssuer><titleOfClass>NOTE</titleOfClass><cusip>000000AA1</cusip>
    <value>50000</value><shrsOrPrnAmt><sshPrnamt>50000</sshPrnamt><sshPrnamtType>PRN</sshPrnamtType></shrsOrPrnAmt></infoTable>
</informationTable>"""


class ParseTest(unittest.TestCase):
    def test_aggregates_same_cusip_and_skips_options_and_bonds(self):
        h = parse_info_table(SAMPLE)
        self.assertEqual(list(h), ["037833100"])                       # 옵션(NVDA call)·채권(PRN) 제외
        self.assertEqual(h["037833100"], {"name": "APPLE INC", "value": 1200000, "shares": 6000})


class UnitTest(unittest.TestCase):
    def test_thousands_are_scaled(self):
        h = normalize_units({"A": {"name": "A", "value": 3_000_000, "shares": 1}})   # 30억 달러를 천 달러 단위로 낸 경우
        self.assertEqual(h["A"]["value"], 3_000_000_000)

    def test_dollars_unchanged(self):
        h = {"A": {"name": "A", "value": 3_000_000_000, "shares": 1}}
        self.assertIs(normalize_units(h), h)


class DiffTest(unittest.TestCase):
    def setUp(self):
        prev = {"A": {"name": "AAA", "value": 100, "shares": 100},
                "B": {"name": "BBB", "value": 100, "shares": 100},
                "C": {"name": "CCC", "value": 100, "shares": 100},
                "D": {"name": "DDD", "value": 100, "shares": 100}}
        cur = {"A": {"name": "AAA", "value": 150, "shares": 130},    # +30% → 추가 매수
               "B": {"name": "BBB", "value": 60, "shares": 60},      # -40% → 일부 매도
               "D": {"name": "DDD", "value": 102, "shares": 102},    # +2% → 유지
               "E": {"name": "EEE", "value": 80, "shares": 40}}      # 신규 매수 (C는 전량 매도)
        self.by = {c["cusip"]: c for c in diff_holdings(cur, prev)}

    def test_kinds(self):
        self.assertEqual({k: v["kind"] for k, v in self.by.items()},
                         {"A": "add", "B": "reduce", "C": "exit", "D": "hold", "E": "new"})

    def test_numbers(self):
        self.assertEqual(self.by["A"]["change_pct"], 30.0)
        self.assertEqual(self.by["C"]["change_pct"], -100.0)
        self.assertIsNone(self.by["E"]["change_pct"])
        self.assertEqual(self.by["C"]["value_delta"], -100)
        self.assertEqual(self.by["C"]["name"], "CCC")                 # 전량 매도도 이름 유지


if __name__ == "__main__":
    unittest.main()
