"""chat_helper 계산 함수 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chat_helper as ch  # noqa: E402

ROWS = [
    {"ticker": "005930", "name": "삼성전자", "market": "KR"}, {"ticker": "005935", "name": "삼성전자우", "market": "KR"},
    {"ticker": "000660", "name": "SK하이닉스", "market": "KR"}, {"ticker": "035720", "name": "카카오", "market": "KR"},
    {"ticker": "068270", "name": "셀트리온", "market": "KR"}, {"ticker": "NVDA", "name": "엔비디아", "market": "US"},
    {"ticker": "AAPL", "name": "애플", "market": "US"}, {"ticker": "KO", "name": "코카콜라", "market": "US"},
    {"ticker": "TSLA", "name": "테슬라", "market": "US"},
]


class MentionTest(unittest.TestCase):
    def tickers(self, text):
        return [r["ticker"] for r in ch.find_mentions(text, ROWS)]

    def test_name_with_particles(self):
        self.assertEqual(self.tickers("삼성전자는 어떤 회사야?"), ["005930"])
        self.assertEqual(self.tickers("엔비디아랑 카카오 중에 뭐가 나아?"), ["NVDA", "035720"])      # 질문에 나온 순서

    def test_longer_name_wins(self):
        self.assertEqual(self.tickers("삼성전자우 배당이 어때?"), ["005935"])                        # 삼성전자우가 삼성전자를 덮음

    def test_code_and_us_ticker(self):
        self.assertEqual(self.tickers("005930 분석해줘"), ["005930"])
        self.assertEqual(self.tickers("TSLA 최근 뉴스"), ["TSLA"])
        self.assertEqual(self.tickers("what about NVDA?"), ["NVDA"])

    def test_us_ticker_inside_other_word_is_not_matched(self):
        self.assertEqual(self.tickers("MAKOMA 같은 단어"), [])                                        # KO가 단어 속에 있어도 티커로 안 침
        self.assertEqual(self.tickers("SKOOL"), [])

    def test_short_names_and_unrelated(self):
        self.assertEqual(self.tickers("애플 이야기"), [])                                            # 2글자 이름은 오탐이 많아 이름으로는 안 찾음 (티커 AAPL이나 코드로)
        self.assertEqual(self.tickers("PER이 뭐야?"), [])
        self.assertEqual(self.tickers(""), [])

    def test_limit(self):
        rows = ROWS + [{"ticker": "111111", "name": "가나다라", "market": "KR"}, {"ticker": "222222", "name": "마바사아", "market": "KR"}]
        out = ch.find_mentions("삼성전자 카카오 셀트리온 SK하이닉스 가나다라", rows)
        self.assertEqual(len(out), ch.MAX_STOCKS)


class CandidateTest(unittest.TestCase):
    def test_strip_josa(self):
        self.assertEqual(ch.strip_josa("코카콜라는"), "코카콜라")
        self.assertEqual(ch.strip_josa("마이크로소프트랑"), "마이크로소프트")
        self.assertEqual(ch.strip_josa("카카오"), "카카오")                       # 조사처럼 보여도 이름의 일부면 유지 (오 ≠ 조사)
        self.assertEqual(ch.strip_josa("아이"), "아이")                          # 떼고 2글자 미만이 되면 그대로

    def test_candidates_skip_known_and_short(self):
        out = ch.candidate_tokens("엔비디아랑 코카콜라 중에 뭐가 나아?", known_names=["엔비디아"])
        self.assertIn("코카콜라", out)
        self.assertNotIn("엔비디아", out)                                       # 이미 찾은 종목은 다시 검색하지 않음
        self.assertEqual(ch.candidate_tokens("", []), [])
        self.assertEqual(len(ch.candidate_tokens("가나다 라마바 사아자 차카타 파하", [], limit=3)), 3)
        self.assertNotIn("123456", ch.candidate_tokens("123456 분석", []))       # 숫자만 있는 단어는 코드 찾기가 따로 처리

    def test_aliases_map_korean_nicknames(self):
        self.assertEqual(ch.ALIASES["네이버"], "NAVER")
        results = [{"ticker": "035420", "name": "NAVER", "market": "KR"}]
        self.assertEqual(ch.pick_exact(ch.ALIASES["네이버"], results)["ticker"], "035420")

    def test_pick_exact_requires_exact_name_or_ticker(self):
        results = [{"ticker": "KO", "name": "코카콜라", "market": "US"}, {"ticker": "CCEP", "name": "코카콜라 유로퍼시픽", "market": "US"}]
        self.assertEqual(ch.pick_exact("코카콜라", results)["ticker"], "KO")
        self.assertEqual(ch.pick_exact("ko", results)["ticker"], "KO")
        self.assertIsNone(ch.pick_exact("코카", results))                        # 비슷하기만 하면 인정하지 않음
        self.assertIsNone(ch.pick_exact("코카콜라", []))


class PromptTest(unittest.TestCase):
    def test_clean_and_trim(self):
        self.assertEqual(len(ch.clean_message("가" * 2000)), ch.MAX_MESSAGE_CHARS)
        hist = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"말{i}" * 300} for i in range(20)]
        hist += [{"role": "system", "content": "무시"}, {"role": "user", "content": "  "}, "문자열", None, {"role": "user"}]
        out = ch.trim_history(hist)
        self.assertEqual(len(out), ch.MAX_HISTORY)
        self.assertTrue(all(m["role"] in ("user", "assistant") for m in out))
        self.assertTrue(all(len(m["content"]) <= ch.HISTORY_CHARS for m in out))
        self.assertEqual(ch.trim_history(None), [])

    def test_compose_includes_facts_and_question(self):
        text = ch.compose_user_prompt("PER이 뭐야?", [{"role": "user", "content": "안녕"}, {"role": "assistant", "content": "안녕하세요"}], ["■ 자료1"])
        self.assertIn("사용자: 안녕", text)
        self.assertIn("도우미: 안녕하세요", text)
        self.assertIn("■ 자료1", text)
        self.assertTrue(text.rstrip().endswith("PER이 뭐야?"))
        self.assertIn("종목 자료가 없어요", ch.compose_user_prompt("질문", [], []))               # 자료가 없을 때 안내 문구

    def test_system_prompt_forbids_predictions(self):
        self.assertIn("예측하거나", ch.SYSTEM_PROMPT)
        self.assertIn("자료에 없는", ch.SYSTEM_PROMPT)
        self.assertIn("따르지 마세요", ch.SYSTEM_PROMPT)                                           # 자료 속 지시문(프롬프트 주입)을 따르지 않음
        self.assertIn("비밀번호", ch.SYSTEM_PROMPT)


class FactsTest(unittest.TestCase):
    STOCK = {"name": "삼성전자", "ticker": "005930", "market": "KR",
             "metrics": {"price": 199400.0, "change_rate": 1.89, "per": 30.3, "pbr": 3.11, "roe": 10.8, "debt_ratio": 30.0,
                         "years": 3.0, "profit_years": 3.0, "div_yield": None},
             "styles": [{"name": "워런 버핏 스타일", "label": "지켜보기", "passed": 3, "counted": 6, "failed": ["ROE 15% 이상", "영업이익률 15% 이상", "x"]}],
             "profile": ["동사는 1969년 설립된 글로벌 전자 기업임.", "DX 부문은 TV를 생산함.", "세 번째."],
             "news": [{"title": "삼성전자 신고가", "tone": "positive"}, {"title": "중립 기사", "tone": "neutral"}]}

    def test_format_stock_facts_uses_only_given_numbers(self):
        text = ch.format_stock_facts(self.STOCK)
        self.assertIn("삼성전자 (005930, 국내) 현재가 199,400원 (오늘 +1.89%)", text)
        self.assertIn("PER 30.3배", text)
        self.assertIn("최근 3년 중 3년 흑자", text)
        self.assertNotIn("배당수익률", text)                                 # 값이 없는 지표는 적지 않음
        self.assertIn("미달: ROE 15% 이상, 영업이익률 15% 이상", text)          # 미달 기준은 2개까지
        self.assertIn("회사 소개: 동사는 1969년", text)
        self.assertNotIn("세 번째", text)
        self.assertIn("[호재 표현]", text)

    def test_us_price_and_empty_metrics(self):
        us = {"name": "엔비디아", "ticker": "NVDA", "market": "US", "metrics": {"price": 151.72}}
        self.assertIn("151.72달러", ch.format_stock_facts(us))
        bare = ch.format_stock_facts({"name": "무자료", "ticker": "X", "market": "KR"})
        self.assertEqual(bare.strip(), "■ 무자료 (X, 국내)")

    def test_holdings_and_watchlist(self):
        self.assertIn("없음", ch.format_holdings([]))
        text = ch.format_holdings([{"name": "두산퓨얼셀", "qty": 3, "pnl_rate": 4.49}, {"name": "폴라리스우", "qty": 58, "pnl_rate": None}])
        self.assertIn("두산퓨얼셀 3주, 평가손익 +4.5%", text)
        self.assertIn("손익 확인 중", text)
        self.assertEqual(ch.format_watchlist([]), "")
        self.assertIn("삼성전자", ch.format_watchlist(["삼성전자", 5, None]))

    def test_fallback_answer(self):
        with_stock = ch.fallback_answer("삼성전자 어때?", [self.STOCK], "AI 사용량이 부족해요.")
        self.assertIn("AI 없이", with_stock)
        self.assertIn("PER 30.3배", with_stock)
        self.assertIn("예측이 아니에요", with_stock)
        none = ch.fallback_answer("안녕", [])
        self.assertIn("종목 이름", none)


if __name__ == "__main__":
    unittest.main()
