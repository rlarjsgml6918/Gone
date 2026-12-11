"""Groq JSON 모드 검사 실패(400 json_validate_failed) 응답에서 버려진 답을 살리는지"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from news_ai_vibe import _recover_failed_json


def body(gen):
    return json.dumps({"error": {"message": "Failed to generate JSON.", "type": "invalid_request_error",
                                 "code": "json_validate_failed", "failed_generation": gen}})


class Recover(unittest.TestCase):
    def test_valid_generation_is_used(self):
        gen = '{\n "trend_summary": ["편입·전문 교육 수요 확대"],\n "categories": []\n}'
        self.assertEqual(json.loads(_recover_failed_json(body(gen)))["trend_summary"], ["편입·전문 교육 수요 확대"])

    def test_broken_generation_returns_none(self):
        self.assertIsNone(_recover_failed_json(body('{"trend_summary": ["잘림')))
        self.assertIsNone(_recover_failed_json("not json"))
        self.assertIsNone(_recover_failed_json(json.dumps({"error": {"message": "x"}})))


if __name__ == "__main__":
    unittest.main()
