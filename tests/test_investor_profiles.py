import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import investor_profiles as ip
import style_helpers as sh


class ProfilesTest(unittest.TestCase):
    def test_분야마다_정확히_7명(self):
        for c in ip.CATEGORIES:
            n = sum(1 for p in ip.INVESTORS if p["category"] == c["id"])
            self.assertEqual(n, 7, f"{c['name']}: {n}명")

    def test_아이디는_겹치지_않고_분야는_존재함(self):
        ids = [p["id"] for p in ip.INVESTORS]
        self.assertEqual(len(ids), len(set(ids)))
        cats = {c["id"] for c in ip.CATEGORIES}
        self.assertTrue(all(p["category"] in cats for p in ip.INVESTORS))

    def test_필수_항목이_모두_채워짐(self):
        for p in ip.INVESTORS:
            for k in ("name", "en", "tagline", "known_for", "watch"):
                self.assertTrue(p[k].strip(), f"{p['id']}.{k}")
            self.assertEqual(len(p["ideas"]), 3, p["id"])

    def test_점검_규칙과_연결된_투자자는_실제_스타일이_있음(self):
        linked = {p["style_id"] for p in ip.INVESTORS if p["style_id"]}
        self.assertEqual(linked, set(sh.STYLE_BY_ID))

    def test_사고팔라는_지시나_수익률_단정이_없음(self):
        text = " ".join(p["tagline"] + p["known_for"] + " ".join(p["ideas"]) + p["watch"] for p in ip.INVESTORS)
        for bad in ("사세요", "파세요", "반드시 오", "수익률 보장"):
            self.assertNotIn(bad, text)

    def test_도감은_분야_순서대로_정렬됨(self):
        cat = ip.catalog()
        order = [c["id"] for c in cat["categories"]]
        seq = [order.index(p["category"]) for p in cat["investors"]]
        self.assertEqual(seq, sorted(seq))


if __name__ == "__main__":
    unittest.main()
