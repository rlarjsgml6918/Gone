"""security 모듈 테스트 (네트워크 없이)

실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import security as sec  # noqa: E402


class PasswordTest(unittest.TestCase):
    def test_hash_and_verify(self):
        h = sec.hash_password("맛있는-사과-123", iters=1000)
        self.assertTrue(sec.verify_password("맛있는-사과-123", h))
        self.assertFalse(sec.verify_password("맛있는-사과-124", h))
        self.assertNotIn("맛있는", h)                                         # 평문이 해시에 남지 않음

    def test_same_password_gets_different_hash(self):
        self.assertNotEqual(sec.hash_password("abcd1234!", iters=1000), sec.hash_password("abcd1234!", iters=1000))   # 소금(salt)이 달라서

    def test_broken_stored_values_never_pass(self):
        for bad in (None, "", "plain", "a$b$c", "pbkdf2_sha256$x$zz$yy", "md5$1$00$00", "pbkdf2_sha256$1000$00$"):
            self.assertFalse(sec.verify_password("anything", bad), bad)
        self.assertFalse(sec.verify_password(None, sec.hash_password("abcd1234!", iters=1000)))

    def test_password_strength(self):
        self.assertIsNotNone(sec.password_problem("short"))
        self.assertIsNotNone(sec.password_problem("aaaaaaaaaa"))
        self.assertIsNone(sec.password_problem("good-pass-9"))


class SessionTest(unittest.TestCase):
    S = "s" * 64

    def test_valid_expired_and_tampered(self):
        t = sec.make_session(self.S, now=1000, days=1)
        self.assertTrue(sec.verify_session(t, self.S, now=1000 + 3600))
        self.assertFalse(sec.verify_session(t, self.S, now=1000 + 86400 + 1))      # 만료
        exp, nonce, sig = t.split(".")
        self.assertFalse(sec.verify_session(f"{int(exp) + 999999}.{nonce}.{sig}", self.S, now=1000))   # 만료일을 늘려 보기
        self.assertFalse(sec.verify_session(t, "다른-비밀", now=1000))             # 비밀이 바뀌면 모두 무효 (전 기기 로그아웃)

    def test_garbage_tokens(self):
        for bad in (None, "", "abc", "1.2", "x.y.z", "9999999999.n.", "a.b.c.d"):
            self.assertFalse(sec.verify_session(bad, self.S, now=1000), bad)
        self.assertFalse(sec.verify_session(sec.make_session(self.S), None))        # 비밀이 설정되지 않았으면 무효


class NetworkTest(unittest.TestCase):
    def test_default_allows_only_this_pc_and_tailscale(self):
        for host in ("127.0.0.1", "::1", "100.64.0.1", "100.127.255.254", "fd7a:115c:a1e0::1", "::ffff:100.100.1.5"):
            self.assertTrue(sec.is_trusted_network(host), host)

    def test_home_wifi_blocked_by_default_allowed_when_opted_in(self):
        for host in ("192.168.0.11", "10.1.2.3", "172.16.5.5", "::ffff:192.168.0.5", "fe80::1", "fd00::1"):
            self.assertFalse(sec.is_trusted_network(host), host)                       # 기숙사·카페 와이파이 같은 곳은 기본으로 막음
            self.assertTrue(sec.is_trusted_network(host, allow_lan=True), host)        # 집 모드에서만 허용

    def test_public_and_unknown_are_blocked(self):
        for host in ("8.8.8.8", "203.0.113.9", "100.128.0.1", "2001:4860:4860::8888", "", None, "testclient", "not-an-ip"):
            self.assertFalse(sec.is_trusted_network(host), host)
            self.assertFalse(sec.is_trusted_network(host, allow_lan=True), host)       # 집 모드여도 공개 주소는 막음

    def test_loopback(self):
        self.assertTrue(sec.is_loopback("127.0.0.1"))
        self.assertTrue(sec.is_loopback("::1"))
        self.assertTrue(sec.is_loopback("::ffff:127.0.0.1"))
        self.assertFalse(sec.is_loopback("192.168.0.11"))


class AccessTest(unittest.TestCase):
    def ask(self, host, path="/api/kis/balance", proxied=False, authed=False, configured=True, allow_lan=False):
        return sec.decide_access(host=host, proxied=proxied, path=path, authed=authed, configured=configured, allow_lan=allow_lan)

    def test_local_pc_needs_no_login(self):
        self.assertTrue(self.ask("127.0.0.1")[0])
        self.assertTrue(self.ask("127.0.0.1", configured=False)[0])

    def test_proxied_loopback_is_not_trusted(self):
        # tailscale serve 같은 중계가 앞에 있으면 모든 요청이 127.0.0.1로 보임 → 로그인 없이 통과시키면 안 됨
        self.assertEqual(self.ask("127.0.0.1", proxied=True)[1:], (401, "login_required"))
        self.assertTrue(self.ask("127.0.0.1", proxied=True, authed=True)[0])

    def test_tailscale_device_requires_login_for_api_and_docs(self):
        for path in ("/api/kis/balance", "/api/manual/holdings", "/api/sim/account", "/docs", "/openapi.json"):
            self.assertEqual(self.ask("100.100.1.5", path)[1:], (401, "login_required"), path)
            self.assertTrue(self.ask("100.100.1.5", path, authed=True)[0], path)

    def test_static_files_open_but_data_closed(self):
        self.assertTrue(self.ask("100.100.1.5", "/")[0])                         # 화면 파일은 로그인 화면을 위해 열어 둠
        self.assertTrue(self.ask("100.100.1.5", "/assets/index-abc.js")[0])
        self.assertFalse(self.ask("100.100.1.5", "/api/anything")[0])

    def test_no_password_set_blocks_other_devices(self):
        self.assertEqual(self.ask("100.100.1.5", configured=False)[1:], (403, "password_not_set"))
        self.assertEqual(self.ask("100.100.1.5", "/", configured=False)[1:], (403, "password_not_set"))
        self.assertTrue(self.ask("100.100.1.5", "/api/auth/status", configured=False)[0])   # 상태는 알려 줘야 화면이 안내 가능

    def test_public_internet_always_blocked(self):
        for kw in ({}, {"authed": True}, {"path": "/"}, {"path": "/api/auth/login"}):
            self.assertEqual(self.ask("8.8.8.8", **kw)[1:], (403, "blocked_network"), kw)


    def test_home_wifi_needs_opt_in(self):
        self.assertEqual(self.ask("192.168.0.20", authed=True)[1:], (403, "blocked_network"))          # 로그인해도 기본에서는 집 와이파이 주소는 막음
        self.assertEqual(self.ask("192.168.0.20", allow_lan=True)[1:], (401, "login_required"))          # 집 모드: 들어오되 로그인 필요
        self.assertTrue(self.ask("192.168.0.20", authed=True, allow_lan=True)[0])


class OriginTest(unittest.TestCase):
    def test_same_origin_rules(self):
        self.assertTrue(sec.same_origin_ok("GET", "http://evil.example", "192.168.0.11:8000"))       # 읽기는 상관없음
        self.assertTrue(sec.same_origin_ok("POST", None, "192.168.0.11:8000"))                       # Origin이 없으면 통과(앱 자신의 요청)
        self.assertTrue(sec.same_origin_ok("POST", "http://192.168.0.11:8000", "192.168.0.11:8000"))
        self.assertFalse(sec.same_origin_ok("POST", "http://evil.example", "192.168.0.11:8000"))
        self.assertFalse(sec.same_origin_ok("DELETE", "http://192.168.0.11:9999", "192.168.0.11:8000"))


class LocalRequestTest(unittest.TestCase):
    """이 PC에서 온 요청도 localhost 화면에서 온 것만 (DNS 리바인딩·다른 사이트의 몰래 요청 방지)"""

    def test_normal_local_use(self):
        self.assertTrue(sec.local_request_ok(None, "localhost:8000"))
        self.assertTrue(sec.local_request_ok(None, "127.0.0.1:8000"))
        self.assertTrue(sec.local_request_ok(None, "[::1]:8000"))
        self.assertTrue(sec.local_request_ok("http://localhost:5173", "localhost:8000"))      # 개발할 때 화면 서버

    def test_foreign_host_is_rejected(self):
        self.assertFalse(sec.local_request_ok(None, "evil.example:8000"))                       # DNS 리바인딩
        self.assertFalse(sec.local_request_ok(None, "localhost.evil.example"))
        self.assertFalse(sec.local_request_ok(None, None))

    def test_foreign_origin_is_rejected(self):
        self.assertFalse(sec.local_request_ok("http://evil.example", "localhost:8000"))
        self.assertFalse(sec.local_request_ok("null", "localhost:8000"))
        self.assertFalse(sec.local_request_ok("http://localhost.evil.example", "localhost:8000"))


class LimiterTest(unittest.TestCase):
    def test_login_lock_after_repeated_failures(self):
        lim = sec.LoginLimiter(max_fails=3, window_sec=100, lock_sec=50)
        self.assertEqual(lim.locked_for("1.1.1.1", now=0), 0)
        self.assertFalse(lim.fail("1.1.1.1", now=1))
        self.assertFalse(lim.fail("1.1.1.1", now=2))
        self.assertTrue(lim.fail("1.1.1.1", now=3))                                # 세 번째 실패에 잠김
        self.assertGreater(lim.locked_for("1.1.1.1", now=10), 0)
        self.assertEqual(lim.locked_for("2.2.2.2", now=10), 0)                      # 다른 주소는 영향 없음
        self.assertEqual(lim.locked_for("1.1.1.1", now=60), 0)                      # 시간이 지나면 풀림

    def test_success_clears_failures_and_old_failures_expire(self):
        lim = sec.LoginLimiter(max_fails=3, window_sec=10, lock_sec=50)
        lim.fail("a", now=0)
        lim.fail("a", now=1)
        lim.ok("a")
        self.assertFalse(lim.fail("a", now=2))                                      # 성공하면 처음부터
        self.assertFalse(lim.fail("a", now=100))                                    # 오래된 실패는 잊음
        self.assertFalse(lim.fail("a", now=101))

    def test_rate_limiter(self):
        rl = sec.RateLimiter(limit=3, window_sec=10)
        self.assertTrue(all(rl.allow("x", now=t) for t in (0, 1, 2)))
        self.assertFalse(rl.allow("x", now=3))
        self.assertTrue(rl.allow("y", now=3))
        self.assertTrue(rl.allow("x", now=11))                                      # 창이 지나면 다시 허용


class EnvFileTest(unittest.TestCase):
    def test_upsert_keeps_other_lines(self):
        import set_password as sp
        old = "GROQ_API_KEY=abc\nKIS_APP_KEY=k\nAPP_PASSWORD_HASH=old\n"
        new = sp.upsert_env(old, {"APP_PASSWORD_HASH": "NEW", "APP_SESSION_SECRET": "SEC"})
        self.assertEqual(new, "GROQ_API_KEY=abc\nKIS_APP_KEY=k\nAPP_PASSWORD_HASH=NEW\nAPP_SESSION_SECRET=SEC\n")

    def test_upsert_into_empty_and_crlf(self):
        import set_password as sp
        self.assertEqual(sp.upsert_env("", {"A": "1"}), "A=1\n")
        self.assertEqual(sp.upsert_env("X=1\r\n", {"A": "1"}, "\r\n"), "X=1\r\nA=1\r\n")


if __name__ == "__main__":
    unittest.main()
