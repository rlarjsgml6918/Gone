"""portal 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from portal import EDU_BY_ID, calendar_month, clean_lesson, edu_topics, lesson_prompt, market_of  # noqa: E402


class CalendarTest(unittest.TestCase):
    def test_christmas_2026(self):
        ev = calendar_month(2026, 12)["events"]
        kinds = {(e["date"], e["market"]): e["kind"] for e in ev}
        self.assertEqual(kinds[("2026-12-25", "KR")], "holiday")
        self.assertEqual(kinds[("2026-12-25", "US")], "holiday")
        self.assertEqual(kinds[("2026-12-24", "US")], "early")      # 미국 크리스마스 이브는 조기 폐장

    def test_weekend_holidays_not_listed(self):
        # 2026-07-04는 토요일 → 주말 자체는 표시하지 않음
        days = [e["date"] for e in calendar_month(2026, 7)["events"] if e["market"] == "US"]
        self.assertNotIn("2026-07-04", days)

    def test_new_year_late_open(self):
        ev = calendar_month(2027, 1)["events"]
        self.assertTrue(any(e["kind"] == "late" and e["market"] == "KR" for e in ev))
        self.assertTrue(any(e["kind"] == "holiday" and e["date"] == "2027-01-01" for e in ev))


class TickerTest(unittest.TestCase):
    def test_market_of(self):
        self.assertEqual(market_of("005930"), "KR")
        self.assertEqual(market_of("nvda"), "US")
        self.assertEqual(market_of("BRK.B"), "US")
        self.assertIsNone(market_of("삼성전자"))
        self.assertIsNone(market_of("'; DROP"))


class LessonTest(unittest.TestCase):
    def test_topics_have_unique_ids_and_prompt(self):
        ids = [t["id"] for g in edu_topics()["groups"] for t in g["topics"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(EDU_BY_ID))
        self.assertIn("초보자용", lesson_prompt(ids[0]))

    def test_clean_lesson_drops_bad_quiz(self):
        raw = {"intro": "소개", "sections": [{"title": "t", "body": "본문", "example": "예"}, {"title": "빈 것"}],
               "mistakes": ["실수", ""],
               "quiz": [{"q": "문제", "choices": ["a", "b"], "answer": 1, "why": "이유"},
                        {"q": "정답 범위 밖", "choices": ["a", "b"], "answer": 5},
                        {"q": "보기가 하나", "choices": ["a"], "answer": 0}],
               "caution": "주의"}
        out = clean_lesson(raw)
        self.assertEqual(len(out["sections"]), 1)
        self.assertEqual(len(out["quiz"]), 1)
        self.assertEqual(out["mistakes"], ["실수"])

    def test_clean_lesson_rejects_garbage(self):
        self.assertIsNone(clean_lesson("문자열"))
        self.assertIsNone(clean_lesson({"sections": []}))


if __name__ == "__main__":
    unittest.main()
