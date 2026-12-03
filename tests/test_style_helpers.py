"""style_helpers / company_profile 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import style_helpers as sh  # noqa: E402
from company_profile import clean_summary  # noqa: E402


def good_company(**kw):
    """모든 스타일 기준을 넉넉히 통과하는 가상의 회사"""
    m = {"price": 10000.0, "cap_krw": 5e11, "per": 8.0, "pbr": 1.0, "roe": 22.0, "debt_ratio": 40.0, "op_margin": 20.0,
         "rev_growth": 18.0, "ni_growth": 28.0, "eps_growth": 30.0, "div_yield": 2.0, "price_vs_high": -5.0,
         "above_ma20": True, "years": 3, "profit_years": 3}
    m.update(kw)
    return sh.finish(m)


class HelpersTest(unittest.TestCase):
    def test_parse_hangul_money(self):
        self.assertEqual(sh.parse_hangul_money("1,139조 4,397억원"), 1139e12 + 4397e8)
        self.assertEqual(sh.parse_hangul_money("271억원"), 271e8)
        self.assertIsNone(sh.parse_hangul_money("N/A"))
        self.assertIsNone(sh.parse_hangul_money(None))

    def test_clean_number(self):
        self.assertEqual(sh.clean_number(3), 3.0)
        self.assertIsNone(sh.clean_number(float("nan")))
        self.assertIsNone(sh.clean_number(math.inf))
        self.assertIsNone(sh.clean_number(None))
        self.assertIsNone(sh.clean_number("abc"))

    def test_cagr_skips_nan(self):
        self.assertEqual(sh._cagr_of([100, float("nan"), 121]), 21.0)
        self.assertIsNone(sh._cagr_of([float("nan"), float("nan")]))
        self.assertIsNone(sh._cagr_of([-5, 50]))

    def test_finish_derived(self):
        m = sh.finish({"per": 10.0, "ni_growth": 20.0})
        self.assertEqual(m["earnings_yield"], 10.0)
        self.assertEqual(m["peg"], 0.5)
        m2 = sh.finish({"per": None, "ni_growth": -3.0})
        self.assertIsNone(m2["peg"])
        self.assertIsNone(m2["earnings_yield"])

    def test_public_metrics_is_json_safe(self):
        m = good_company(per=float("nan"))
        out = sh.public_metrics(m)
        self.assertIsNone(out["per"])
        self.assertNotIn("above_ma20", out)


class EvaluateTest(unittest.TestCase):
    def test_all_styles_fit_a_great_company(self):
        for sid in sh.STYLE_BY_ID:
            r = sh.evaluate(sid, good_company())
            self.assertEqual(r["verdict"], "fit", sid)
            self.assertEqual(r["failed"], [], sid)
            self.assertTrue(r["action"])

    def test_bad_company_is_skipped(self):
        bad = good_company(roe=2.0, op_margin=1.0, debt_ratio=400.0, per=80.0, pbr=6.0, ni_growth=-30.0, rev_growth=-10.0,
                           eps_growth=-20.0, div_yield=0.0, price_vs_high=-50.0, above_ma20=False, profit_years=1, cap_krw=2e13)
        self.assertEqual(sh.evaluate("buffett", bad)["verdict"], "no")
        self.assertEqual(sh.evaluate("graham", bad)["verdict"], "no")

    def test_must_check_caps_verdict_at_partial(self):
        loss_year = good_company(profit_years=2)                      # 3년 중 2년만 흑자 (버핏·그레이엄의 필수 기준)
        self.assertEqual(sh.evaluate("buffett", loss_year)["verdict"], "partial")
        self.assertEqual(sh.evaluate("graham", loss_year)["verdict"], "partial")

    def test_missing_data_is_not_a_pass(self):
        r = sh.evaluate("buffett", {"price": 1000.0})
        self.assertEqual(r["verdict"], "lack")
        self.assertEqual(r["counted"], 0)
        self.assertTrue(all(c["ok"] is None for c in r["checks"]))
        # 데이터가 일부만 있을 때: 확인된 기준만으로 판정하되 절반 미만이면 판단하지 않음
        half = sh.evaluate("buffett", {"roe": 20.0, "per": 10.0})
        self.assertEqual(half["verdict"], "lack")

    def test_checks_show_values(self):
        r = sh.evaluate("buffett", good_company(roe=18.2))
        roe = next(c for c in r["checks"] if c["id"] == "roe")
        self.assertTrue(roe["ok"])
        self.assertEqual(roe["value"], "18.2%")

    def test_negative_per_never_counts_as_cheap(self):
        r = sh.evaluate("graham", good_company(per=-5.0))
        self.assertFalse(next(c for c in r["checks"] if c["id"] == "per")["ok"])

    def test_catalog_and_evaluate_many(self):
        cat = sh.styles_catalog()
        self.assertEqual({c["id"] for c in cat}, set(sh.STYLE_BY_ID))
        for c in cat:
            self.assertTrue(c["criteria"] and c["philosophy"] and c["reference"])
            self.assertNotIn("checks", c)                              # 함수는 화면으로 보내지 않음
        out = sh.evaluate_many(["buffett", "없는스타일", "lynch"], good_company())
        self.assertEqual([r["id"] for r in out], ["buffett", "lynch"])


class ProfileTest(unittest.TestCase):
    def test_clean_summary_limits_and_splits(self):
        text = "동사는 1969년 설립된 전자 기업임. 매출은 3.5조원이며 증가 중임. 세 번째 문장임. 네 번째 문장임."
        out = clean_summary(text, max_sentences=3)
        self.assertEqual(len(out), 3)
        self.assertIn("3.5조원", out[1])                                  # 소수점에서 문장을 자르지 않음

    def test_clean_summary_dedupes_and_handles_empty(self):
        self.assertEqual(clean_summary(["같은 문장입니다.", "같은 문장입니다."]), ["같은 문장입니다."])
        self.assertEqual(clean_summary(["", None, "  "]), [])
        self.assertEqual(clean_summary(""), [])

    def test_clean_summary_char_limit(self):
        long = " ".join(f"문장 번호 {i}는 꽤 길게 쓰여 있는 설명입니다." for i in range(30))
        out = clean_summary(long, max_sentences=10, max_chars=100)
        self.assertLessEqual(sum(len(s) for s in out), 140)


if __name__ == "__main__":
    unittest.main()
