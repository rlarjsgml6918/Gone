"""AI 추천용 실제 종목 후보 만들기 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from news_ai_vibe import _retry_after_seconds, rank_themes, valid_theme_ids  # noqa: E402

THEMES = [{"no": i, "name": n} for i, n in enumerate(
    ["원자력발전", "원자력발전소 해체", "2차전지", "2차전지(전고체)", "피지컬 AI/휴머노이드 로봇", "로봇(산업용/협동로봇 등)", "제지", "카지노"])]


class RankThemesTest(unittest.TestCase):
    def names(self, keyword, texts=()):
        return [t["name"] for t in rank_themes(keyword, list(texts), THEMES)]

    def test_alias_maps_wonjeon_to_nuclear(self):
        self.assertEqual(self.names("원전")[:2], ["원자력발전", "원자력발전소 해체"])   # '원전' ↔ '원자력' 동의어

    def test_battery_alias(self):
        self.assertIn("2차전지", self.names("배터리"))

    def test_unrelated_themes_dropped(self):
        self.assertNotIn("카지노", self.names("로봇"))
        self.assertIn("피지컬 AI/휴머노이드 로봇", self.names("로봇"))


class RetryAfterTest(unittest.TestCase):
    def test_parse(self):
        self.assertAlmostEqual(_retry_after_seconds("Please try again in 5.12s. Need more"), 5.12)
        self.assertAlmostEqual(_retry_after_seconds("Please try again in 480ms."), 0.48)
        self.assertIsNone(_retry_after_seconds("other error"))
        # 하루 한도 메시지는 분·시간 단위가 붙음 → 55초로 잘못 읽으면 쓸데없이 재시도함
        self.assertAlmostEqual(_retry_after_seconds("Please try again in 1m55.776s. Need"), 115.776)
        self.assertAlmostEqual(_retry_after_seconds("try again in 2h3m1s."), 7381)
        self.assertAlmostEqual(_retry_after_seconds("try again in 23.47s."), 23.47)
from stock_price import krx_names_in_text  # noqa: E402

LISTING = [{"Name": n, "Code": "000000"} for n in ["두산에너빌리티", "한전기술", "대상", "삼성전자", "삼성전자우", "LS ELECTRIC"]]


class NamesInTextTest(unittest.TestCase):
    def test_finds_names_in_order(self):
        titles = ["한전기술·두산에너빌리티, 체코 원전 수주 기대", "LS ELECTRIC 신고가"]
        self.assertEqual(krx_names_in_text(titles, LISTING), ["한전기술", "두산에너빌리티", "LS ELECTRIC"])

    def test_skips_two_letter_names(self):
        # '대상'은 '수혜 대상' 같은 일반 단어와 헷갈리므로 제외
        self.assertEqual(krx_names_in_text(["원전 수혜 대상 종목"], LISTING), [])

    def test_longer_name_also_matches(self):
        self.assertEqual(krx_names_in_text(["삼성전자우 강세"], LISTING), ["삼성전자", "삼성전자우"])


class ThemeIdTest(unittest.TestCase):
    def test_keeps_only_allowed_unique_ids(self):
        self.assertEqual(valid_theme_ids([205, "205", 999, "abc", 12, 7], {205, 12, 7}, max_n=2), [205, 12])

    def test_non_list(self):
        self.assertEqual(valid_theme_ids(None, {1}), [])


if __name__ == "__main__":
    unittest.main()
