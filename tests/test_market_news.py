"""오늘의 추천용 시장 뉴스 고르기: 최신순으로 자르되 미국 뉴스는 최소 개수를 남김 (미국 종목도 근거를 갖고 추천되게)"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from news_ai_vibe import MARKET_NEWS_QUERIES, US_NEWS_QUERIES, merge_market_picks, pick_recent_news  # noqa: E402


def news(n, us, start, kr=None):
    kr = (not us) if kr is None else kr
    return [{"title": f"{'US' if us else 'KR'}{i}", "_ts": start - i, "_us": us, "_kr": kr} for i in range(n)]


class PickRecentNewsTest(unittest.TestCase):
    def test_keeps_minimum_us_even_if_older(self):
        items = news(60, False, 1000) + news(20, True, 500)       # 미국 뉴스가 모두 더 오래됨
        out = pick_recent_news(items, limit=50, us_min=15)
        self.assertEqual(len(out), 50)
        self.assertEqual(sum(a["_us"] for a in out), 15)
        self.assertEqual([a["_ts"] for a in out], sorted((a["_ts"] for a in out), reverse=True))   # 여전히 최신순

    def test_fewer_us_than_minimum_fills_with_korean(self):
        out = pick_recent_news(news(60, False, 1000) + news(3, True, 500), limit=50, us_min=15)
        self.assertEqual((len(out), sum(a["_us"] for a in out)), (50, 3))

    def test_newer_us_news_is_not_capped(self):
        out = pick_recent_news(news(10, True, 2000) + news(60, False, 1000), limit=50, us_min=5)
        self.assertEqual(sum(a["_us"] for a in out), 10)

    def test_keeps_minimum_korean_when_us_news_is_newer(self):
        # 한국 밤: 미국 기사가 더 최신이라 한국 회사 기사가 밀려나던 문제
        items = news(60, True, 2000) + news(60, False, 1000)
        out = pick_recent_news(items, limit=50, us_min=15, kr_min=30)
        self.assertEqual(len(out), 50)
        self.assertGreaterEqual(sum(not a["_us"] for a in out), 30)
        self.assertGreaterEqual(sum(a["_us"] for a in out), 15)

    def test_general_news_does_not_count_as_korean(self):
        # 일반 검색어(특징주 등)는 밤에 미국 기사로 채워지므로 한국 몫으로 치지 않음
        items = news(60, False, 3000, kr=False) + news(40, False, 1000, kr=True)
        out = pick_recent_news(items, limit=50, us_min=0, kr_min=30)
        self.assertEqual(sum(a["_kr"] for a in out), 30)

    def test_us_and_kr_queries_are_part_of_market_queries(self):
        from news_ai_vibe import KR_NEWS_QUERIES
        self.assertTrue(US_NEWS_QUERIES and KR_NEWS_QUERIES)
        self.assertTrue(set(US_NEWS_QUERIES) <= set(MARKET_NEWS_QUERIES))
        self.assertTrue(set(KR_NEWS_QUERIES) <= set(MARKET_NEWS_QUERIES))
        self.assertFalse(set(US_NEWS_QUERIES) & set(KR_NEWS_QUERIES))


class MergeMarketPicksTest(unittest.TestCase):
    def test_caps_each_market_so_one_side_cannot_crowd_out(self):
        data = {"kr_picks": [{"company_name": f"한{i}"} for i in range(3)],
                "us_picks": [{"company_name": f"US{i}"} for i in range(11)]}     # AI가 미국을 잔뜩 줘도
        out = merge_market_picks(data, kr_n=8, us_n=4)
        self.assertEqual([p["company_name"] for p in out], ["한0", "한1", "한2", "US0", "US1", "US2", "US3"])

    def test_old_single_list_format_still_works(self):
        self.assertEqual(len(merge_market_picks({"picks": [{"company_name": "A"}, {"x": 1}]}, 8, 4)), 1)

    def test_bad_values_are_ignored(self):
        self.assertEqual(merge_market_picks({"kr_picks": "oops", "us_picks": [None, {"company_name": "B"}]}, 8, 4),
                         [{"company_name": "B"}])


class PickTodayRetryTest(unittest.TestCase):
    """AI가 한국 칸을 비워 보내면 한 번만 다시 물어봄"""

    ARTS = [{"id": 1, "title": "기사", "source": "언론", "published_at": "2026-12-10"}]

    def run_with(self, answers):
        import asyncio
        import json
        from unittest import mock
        import news_ai_vibe as n
        fake = mock.AsyncMock(side_effect=[json.dumps(a) for a in answers])
        with mock.patch.object(n, "call_groq", fake):
            out = asyncio.run(n.pick_today_stocks(self.ARTS, n=12))
        return out, fake.await_count

    def test_empty_korean_list_is_retried_once(self):
        empty = {"kr_picks": [], "us_picks": [{"company_name": "엔비디아(NVIDIA Corporation, NVDA)"}]}
        good = {"kr_picks": [{"company_name": "삼성전자"}], "us_picks": [{"company_name": "애플(Apple Inc., AAPL)"}]}
        out, calls = self.run_with([empty, good])
        self.assertEqual(calls, 2)
        self.assertEqual([p["company_name"] for p in out["picks"]], ["삼성전자", "애플(Apple Inc., AAPL)"])

    def test_normal_answer_needs_no_retry(self):
        good = {"kr_picks": [{"company_name": "삼성전자"}], "us_picks": []}
        _, calls = self.run_with([good])
        self.assertEqual(calls, 1)

    def test_retry_still_empty_keeps_first_answer(self):
        empty = {"kr_picks": [], "us_picks": [{"company_name": "엔비디아(NVIDIA Corporation, NVDA)"}]}
        out, calls = self.run_with([empty, {"kr_picks": [], "us_picks": []}])
        self.assertEqual((calls, len(out["picks"])), (2, 1))


if __name__ == "__main__":
    unittest.main()
