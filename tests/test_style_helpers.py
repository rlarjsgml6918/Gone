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


class StyleGateTest(unittest.TestCase):
    def test_all_fit_needs_every_style_to_fit(self):
        good = sh.evaluate_many(["buffett", "graham"], good_company())
        self.assertTrue(sh.all_fit(good))
        one_bad = sh.evaluate_many(["buffett", "graham"], good_company(per=40.0, pbr=4.0))   # 그레이엄은 비싸서 탈락
        self.assertFalse(sh.all_fit(one_bad))
        self.assertFalse(sh.all_fit([]))                                   # 켜 둔 스타일이 없으면 '전부 합격'이 아님
        lack = sh.evaluate_many(["buffett"], {"price": 1.0})
        self.assertFalse(sh.all_fit(lack))                                 # 판단 어려움은 합격이 아님

    def test_one_failed_criterion_is_not_all_pass_even_if_style_says_fit(self):
        near = good_company(roe=12.0)                                     # 6개 기준 중 ROE만 미달 → 스타일 판정은 fit(80%↑)
        res = sh.evaluate_many(["buffett"], near)
        self.assertEqual(res[0]["verdict"], "fit")
        self.assertEqual(len(res[0]["failed"]), 1)
        self.assertFalse(sh.all_fit(res))                                  # 하지만 추천 거르기에서는 탈락

    def test_apply_style_gate_keeps_only_all_pass_and_attaches_results(self):
        a = {"ticker": "A", "m": good_company()}
        b = {"ticker": "B", "m": good_company(roe=3.0, op_margin=2.0, debt_ratio=300.0)}
        c = {"ticker": "C", "m": None}                                     # 지표를 못 구한 종목
        out = sh.apply_style_gate([a, b, c], ["buffett", "oneil"], lambda it: it["m"])
        self.assertEqual([i["ticker"] for i in out], ["A"])
        self.assertEqual({r["id"] for r in out[0]["style_results"]}, {"buffett", "oneil"})
        self.assertTrue(all(r["verdict"] == "fit" for r in out[0]["style_results"]))
        self.assertNotIn("checks", out[0]["style_results"][0])             # 요약만 화면으로 보냄

    def test_split_reports_why_rejected_and_near_misses(self):
        a = {"ticker": "A", "name": "합격", "m": good_company()}
        b = {"ticker": "B", "name": "근접", "m": good_company(roe=12.0)}                      # ROE만 모자람
        c = {"ticker": "C", "name": "멀음", "m": good_company(roe=2.0, op_margin=1.0, debt_ratio=500.0, per=90.0)}
        kept, rejected = sh.split_style_gate([a, b, c], ["buffett"], lambda it: it["m"])
        self.assertEqual([i["ticker"] for i in kept], ["A"])
        self.assertEqual({r["ticker"] for r in rejected}, {"B", "C"})
        near = sh.near_misses(rejected)
        self.assertEqual(near[0]["ticker"], "B")                                              # 더 많이 채운 쪽이 먼저
        self.assertTrue(any("ROE" in m for m in near[0]["missing"]))
        self.assertTrue(near[0]["missing"][0].startswith("워런 버핏 스타일"))

    def test_metrics_from_item_and_missing_fields(self):
        item = {"ticker": "X", "price": 5000.0, "cap": 3e11, "per": 8.0, "pbr": 1.0, "roe": 20.0, "debt_ratio": 40.0,
                "op_margin": 20.0, "rev_growth": 12.0, "ni_growth": 20.0, "div_yield": 2.0, "years": 3, "profit_years": 3}
        m = sh.metrics_from_item(item)
        self.assertEqual(m["cap_krw"], 3e11)
        self.assertEqual(m["earnings_yield"], 12.5)
        r = sh.evaluate("buffett", m)
        self.assertEqual(r["verdict"], "fit")
        # 52주 고가·20일선이 없는 카테고리 항목으로 오닐 스타일을 판정하면 그 기준은 '정보 없음'
        o = sh.evaluate("oneil", m)
        self.assertIsNone(next(c for c in o["checks"] if c["id"] == "high")["ok"])

    def test_rule_reason_uses_only_real_numbers(self):
        text = sh.rule_reason({"per": 8.0, "roe": 22.5, "rev_growth": 12.0, "debt_ratio": 40.0})
        self.assertIn("PER 8.0배", text)
        self.assertIn("ROE 22.5%", text)
        self.assertIn("모두 통과", text)
        self.assertTrue(sh.rule_reason({}).endswith("모두 통과했어요"))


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


class AllStylesTest(unittest.TestCase):
    """모든 스타일(규칙)이 같은 틀로 동작하는지: 좋은 회사는 후보, 나쁜 회사는 건너뛰기"""

    def test_every_style_judges_good_and_bad_companies(self):
        good = good_company(per=9.0, pbr=0.9, div_yield=2.5, price_vs_high=-3.0, fcf=1e9, current_ratio=1.8, debt_ratio=30.0)
        bad = sh.finish({"cap_krw": 5e10, "per": 60.0, "pbr": 8.0, "roe": 3.0, "debt_ratio": 300.0, "op_margin": 2.0, "rev_growth": -5.0,
                         "ni_growth": -10.0, "div_yield": 0.0, "price_vs_high": -40.0, "above_ma20": False, "fcf": -1.0,
                         "current_ratio": 0.5, "years": 5, "profit_years": 2})
        for s in sh.STYLES:
            self.assertEqual(sh.evaluate(s["id"], good)["verdict"], "fit", s["id"])
            self.assertEqual(sh.evaluate(s["id"], bad)["verdict"], "no", s["id"])
            self.assertTrue(all(s["howto"].get(k) for k in ("fit", "partial", "no")), s["id"])

    def test_catalog_lists_every_style(self):
        self.assertEqual({c["id"] for c in sh.styles_catalog()}, set(sh.STYLE_BY_ID))
        self.assertGreaterEqual(len(sh.STYLES), 15)


if __name__ == "__main__":
    unittest.main()
