"""kis_client 계산·설정 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import kis_client as kc  # noqa: E402

OUT1 = [
    {"pdno": "005930", "prdt_name": "삼성전자", "hldg_qty": "10", "pchs_avg_pric": "70000.0000", "prpr": "75000", "evlu_amt": "750000", "evlu_pfls_amt": "50000", "evlu_pfls_rt": "7.14"},
    {"pdno": "000660", "prdt_name": "SK하이닉스", "hldg_qty": "0", "pchs_avg_pric": "0", "prpr": "200000", "evlu_amt": "0", "evlu_pfls_amt": "0", "evlu_pfls_rt": "0"},
    {"pdno": "035720", "prdt_name": "카카오", "hldg_qty": "1,000", "pchs_avg_pric": "50000", "prpr": "", "evlu_amt": "", "evlu_pfls_amt": "", "evlu_pfls_rt": ""},
]
OUT2 = [{"dnca_tot_amt": "1500000", "scts_evlu_amt": "750000", "tot_evlu_amt": "2250000", "evlu_pfls_smtl_amt": "50000", "pchs_amt_smtl_amt": "700000"}]


class ParseTest(unittest.TestCase):
    def test_positions_skip_zero_and_convert_numbers(self):
        d = kc.parse_balance(OUT1, OUT2)
        self.assertEqual([p["ticker"] for p in d["positions"]], ["005930", "035720"])       # 수량 0인 종목은 뺌
        p = d["positions"][0]
        self.assertEqual((p["name"], p["qty"], p["avg_price"], p["price"], p["pnl_rate"]), ("삼성전자", 10, 70000.0, 75000.0, 7.14))
        self.assertEqual(d["positions"][1]["qty"], 1000)                                     # 쉼표가 있어도 읽음
        self.assertIsNone(d["positions"][1]["price"])                                        # 빈 값은 None (0으로 지어내지 않음)

    def test_summary(self):
        s = kc.parse_balance(OUT1, OUT2)["summary"]
        self.assertEqual((s["cash"], s["total"], s["pnl"]), (1500000.0, 2250000.0, 50000.0))
        self.assertAlmostEqual(s["pnl_rate"], 7.14, places=2)                                # 50,000 / 700,000

    def test_empty_response(self):
        d = kc.parse_balance([], [])
        self.assertEqual(d["positions"], [])
        self.assertIsNone(d["summary"]["pnl_rate"])
        self.assertEqual(kc.parse_balance(None, None)["positions"], [])


class TokenTest(unittest.TestCase):
    def saved(self, delta_hours):
        exp = (datetime.now(kc.KST) + timedelta(hours=delta_hours)).strftime("%Y-%m-%d %H:%M:%S")
        return {"token": "t", "expires": exp}

    def test_valid_and_expired(self):
        self.assertTrue(kc.token_valid(self.saved(5)))
        self.assertFalse(kc.token_valid(self.saved(-1)))
        self.assertFalse(kc.token_valid(self.saved(0.05)))                                    # 만료 10분 안쪽이면 새로 받음

    def test_broken_saved_token(self):
        for bad in (None, {}, {"token": "t"}, {"token": "t", "expires": "어제"}, {"token": "", "expires": "2999-01-01 00:00:00"}):
            self.assertFalse(kc.token_valid(bad))


class ConfigTest(unittest.TestCase):
    def test_load_config(self):
        env = {"KIS_APP_KEY": ' "abc" ', "KIS_APP_SECRET": "sec", "KIS_ACCOUNT_NO": "12345678", "KIS_ACCOUNT_PROD": "",
               "KIS_PAPER_APP_KEY": "", "KIS_PAPER_APP_SECRET": "", "KIS_PAPER_ACCOUNT_NO": ""}
        with mock.patch.dict(os.environ, env, clear=False):
            real = kc.load_config("real")
            self.assertEqual((real["key"], real["prod"]), ("abc", "01"))                       # 따옴표·공백 제거, 비면 01
            self.assertIsNone(kc.load_config("paper"))                                         # 모의 값이 비어 있으면 없음
            self.assertEqual(kc.configured(), {"real": True, "paper": False})

    def test_mask_account_hides_most_digits(self):
        self.assertEqual(kc.mask_account("12345678"), "******78")
        self.assertEqual(kc.mask_account(""), "")

    def test_missing_keys_error_has_no_secret(self):
        with mock.patch.dict(os.environ, {"KIS_APP_KEY": "", "KIS_APP_SECRET": "", "KIS_ACCOUNT_NO": ""}, clear=False):
            with self.assertRaises(kc.KisError) as cm:
                kc.fetch_balance("real")
        self.assertIn("KIS_", str(cm.exception))


class NoOrderTest(unittest.TestCase):
    def test_module_has_no_order_endpoint(self):
        with open(kc.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("order-cash", src)                                                    # 조회 전용: 주문 경로가 들어오면 이 테스트가 막아 줌
        self.assertNotIn("TTTC0012U", src)


if __name__ == "__main__":
    unittest.main()
