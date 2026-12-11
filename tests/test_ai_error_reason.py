"""AI 실패 이유 안내 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("GROQ_API_KEY", "test")

from news_ai_vibe import ai_error_reason  # noqa: E402


class AiErrorReasonTest(unittest.TestCase):
    def test_invalid_key_is_named(self):
        e = Exception('Groq API 서버 응답 에러 (코드: 401): {"error":{"code":"invalid_api_key"}}')
        self.assertIn("GROQ_API_KEY", ai_error_reason(e))

    def test_daily_limit_beats_generic_429(self):
        e = Exception("Groq API 서버 응답 에러 (코드: 429): Rate limit reached ... tokens per day (TPD)")
        self.assertIn("하루 한도", ai_error_reason(e))

    def test_non_ai_error_is_none(self):
        self.assertIsNone(ai_error_reason(ValueError("boom")))


if __name__ == "__main__":
    unittest.main()
