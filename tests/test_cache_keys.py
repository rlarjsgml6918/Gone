"""main.py의 캐시 키 충돌 방지 테스트 (파일을 읽기만 함, 네트워크 없음)

같은 캐시 키 이름("quote" 등)을 서로 다른 함수의 결과를 저장하는 데 쓰면, 먼저 저장된 쪽의 값이 다른 쪽에서 엉뚱한 모양으로
읽혀 500 오류가 난다. (실제로 관심목록 시세와 종목 상세 시세가 같은 키를 써서 상세 화면이 깨진 적이 있음)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import re
import unittest

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
# _cached(("키이름", ...), 만료시간, 함수, ...) 에서 키 이름과 함수 이름을 뽑음
PATTERN = re.compile(r'_cached\(\(\s*"([\w-]+)"[^)]*\)\s*,\s*[\w.]+\s*,\s*([\w.]+)')


class CacheKeyTest(unittest.TestCase):
    def test_same_key_name_is_not_used_for_different_functions(self):
        with open(MAIN, encoding="utf-8") as f:
            src = f.read()
        used = {}
        for key, func in PATTERN.findall(src):
            used.setdefault(key, set()).add(func)
        self.assertGreater(len(used), 5, "캐시 호출을 읽지 못했어요 (정규식 확인 필요)")
        clashes = {k: sorted(v) for k, v in used.items() if len(v) > 1}
        self.assertEqual(clashes, {}, f"같은 캐시 키를 서로 다른 함수가 씀: {clashes}")

    def test_known_keys_are_found(self):
        with open(MAIN, encoding="utf-8") as f:
            found = dict(PATTERN.findall(f.read()))
        self.assertEqual(found.get("quote"), "get_quote_and_stats")      # 상세 화면 시세
        self.assertEqual(found.get("qsimple"), "fetch_price")            # 관심목록 시세 (별도 키)


if __name__ == "__main__":
    unittest.main()
