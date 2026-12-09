"""종목 상세 뉴스 요약: AI 요약이 실패하면 '기사가 없다'가 아니라 실패 이유(note)를 함께 보냄"""
import asyncio
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402

TARGET = {"ko_name": "엔비디아", "code": "NVDA", "display_name": "엔비디아(NVDA)"}
ARTICLES = [{"title": "엔비디아 기사", "source": "언론", "published_at": "2026-12-09", "url": "https://example.com"}]


def run(articles, summarize):
    with mock.patch.object(main, "get_stock_news", mock.AsyncMock(return_value=articles)), \
         mock.patch.object(main, "summarize_stock_news", summarize):
        return asyncio.run(main._news_section(TARGET))


class NewsSectionTest(unittest.TestCase):
    def test_success_has_no_note(self):
        r = run(ARTICLES, mock.AsyncMock(return_value="요약 한 줄"))
        self.assertEqual(r["news_summary"], "요약 한 줄")
        self.assertIsNone(r["news_summary_note"])

    def test_daily_limit_explains_why(self):
        err = Exception("Rate limit reached ... tokens per day (TPD): Limit 200000")
        r = run(ARTICLES, mock.AsyncMock(side_effect=err))
        self.assertIsNone(r["news_summary"])
        self.assertIn("하루 한도", r["news_summary_note"])

    def test_other_failure_says_ai_failed(self):
        r = run(ARTICLES, mock.AsyncMock(side_effect=Exception("timeout")))
        self.assertIn("AI가 요약하지 못했어요", r["news_summary_note"])
        r2 = run(ARTICLES, mock.AsyncMock(return_value=None))            # 빈 답도 실패로 안내
        self.assertIn("AI가 요약하지 못했어요", r2["news_summary_note"])

    def test_no_articles_is_not_a_failure(self):
        r = run([], mock.AsyncMock())
        self.assertIsNone(r["news_summary"])
        self.assertIsNone(r["news_summary_note"])


if __name__ == "__main__":
    unittest.main()
