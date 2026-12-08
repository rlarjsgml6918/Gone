"""서버의 접속 보안(미들웨어·로그인 API) 요청 단위 테스트. 네트워크 호출 없이 /api/auth/*와 /api/kis/status만 사용.

필요: pip install httpx  (테스트용)
실행: venv\\Scripts\\python -m unittest discover -s tests -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from starlette.testclient import TestClient  # noqa: E402

import main  # noqa: E402
import security as sec  # noqa: E402

PASSWORD = "테스트-비밀번호-1234"
SECRET = "t" * 64
LAN, PUBLIC, LOCAL, HOME = ("100.101.102.103", 50000), ("8.8.8.8", 50000), ("127.0.0.1", 50000), ("192.168.0.20", 50000)   # LAN = Tailscale로 들어오는 폰, HOME = 집 와이파이


class AuthApiTest(unittest.TestCase):
    def setUp(self):
        env = {"APP_PASSWORD_HASH": sec.hash_password(PASSWORD, iters=1000), "APP_SESSION_SECRET": SECRET}
        patches = [mock.patch.dict(os.environ, env), mock.patch.object(main, "_login_limiter", sec.LoginLimiter()),
                   mock.patch.object(main, "_rate_limiter", sec.RateLimiter(limit=300, window_sec=60))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def client(self, addr):
        return TestClient(main.app, client=addr, base_url=f"http://{addr[0]}:8000")

    def login(self, c, password=PASSWORD):
        return c.post("/api/auth/login", json={"password": password})

    # ── 이 PC ──
    def test_local_pc_works_without_login(self):
        c = self.client(LOCAL)
        self.assertEqual(c.get("/api/kis/status").status_code, 200)
        st = c.get("/api/auth/status").json()
        self.assertEqual((st["required"], st["authenticated"]), (False, True))

    def test_local_pc_behind_proxy_must_log_in(self):
        c = self.client(LOCAL)
        r = c.get("/api/kis/status", headers={"X-Forwarded-For": "100.64.0.9"})
        self.assertEqual(r.status_code, 401)

    # ── 다른 기기(집 와이파이) ──
    def test_lan_device_needs_login(self):
        c = self.client(LAN)
        self.assertEqual(c.get("/api/kis/status").status_code, 401)
        self.assertEqual(c.get("/docs").status_code, 401)
        st = c.get("/api/auth/status").json()
        self.assertEqual((st["required"], st["authenticated"], st["configured"]), (True, False, True))

    def test_lan_device_blocked_when_no_password_set(self):
        with mock.patch.dict(os.environ, {"APP_PASSWORD_HASH": "", "APP_SESSION_SECRET": ""}):
            c = self.client(LAN)
            r = c.get("/api/kis/status")
            self.assertEqual((r.status_code, r.json()["code"]), (403, "password_not_set"))
            self.assertEqual(self.login(c).status_code, 403)                       # 비밀번호가 없는데 로그인이 되면 안 됨
            self.assertFalse(c.get("/api/auth/status").json()["configured"])

    def test_wrong_then_right_password(self):
        c = self.client(LAN)
        self.assertEqual(self.login(c, "틀린-비밀번호").status_code, 401)
        self.assertEqual(c.get("/api/kis/status").status_code, 401)
        r = self.login(c)
        self.assertEqual(r.status_code, 200)
        cookie = r.headers.get("set-cookie", "").lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertEqual(c.get("/api/kis/status").status_code, 200)               # 쿠키가 있으면 통과
        self.assertTrue(c.get("/api/auth/status").json()["authenticated"])

    def test_logout_removes_access(self):
        c = self.client(LAN)
        self.login(c)
        self.assertEqual(c.post("/api/auth/logout").status_code, 200)
        c.cookies.clear()
        self.assertEqual(c.get("/api/kis/status").status_code, 401)

    def test_lockout_after_repeated_failures(self):
        c = self.client(LAN)
        codes = [self.login(c, f"틀림-{i}").status_code for i in range(5)]
        self.assertEqual(codes, [401, 401, 401, 401, 401])
        r = self.login(c)                                                          # 맞는 비밀번호여도 잠겨 있는 동안은 거절
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.json()["code"], "locked")
        self.assertIn("Retry-After", r.headers)

    def test_forged_or_other_secret_cookie_rejected(self):
        c = self.client(LAN)
        c.cookies.set(sec.COOKIE_NAME, sec.make_session("다른-비밀"))
        self.assertEqual(c.get("/api/kis/status").status_code, 401)
        c.cookies.set(sec.COOKIE_NAME, "1.2.3")
        self.assertEqual(c.get("/api/kis/status").status_code, 401)

    def test_cross_site_post_with_valid_cookie_is_blocked(self):
        c = self.client(LAN)
        self.login(c)
        r = c.post("/api/auth/logout", headers={"Origin": "http://evil.example"})
        self.assertEqual((r.status_code, r.json()["code"]), (403, "bad_origin"))

    # ── 집 와이파이(기본은 차단, 집 모드에서만 허용) ──
    def test_home_wifi_blocked_by_default(self):
        c = self.client(HOME)
        r = c.get("/api/kis/status")
        self.assertEqual((r.status_code, r.json()["code"]), (403, "blocked_network"))
        self.assertEqual(self.login(c).status_code, 403)

    def test_home_wifi_works_in_home_mode_with_login(self):
        with mock.patch.dict(os.environ, {"APP_ALLOW_LAN": "1"}):
            c = self.client(HOME)
            self.assertEqual(c.get("/api/kis/status").status_code, 401)
            self.assertEqual(self.login(c).status_code, 200)
            self.assertEqual(c.get("/api/kis/status").status_code, 200)

    # ── 공개 인터넷 ──
    def test_public_ip_is_always_blocked(self):
        c = self.client(PUBLIC)
        for path in ("/", "/api/kis/status", "/api/auth/status"):
            r = c.get(path)
            self.assertEqual((r.status_code, r.json()["code"]), (403, "blocked_network"), path)
        c.cookies.set(sec.COOKIE_NAME, sec.make_session(SECRET))                  # 유효한 로그인 쿠키가 있어도 공개 주소는 막음
        self.assertEqual(c.get("/api/kis/status").status_code, 403)

    # ── 설정 ──
    def test_cors_allows_only_local_dev_origin(self):
        c = self.client(LOCAL)
        ok = c.options("/api/kis/status", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
        self.assertEqual(ok.headers.get("access-control-allow-origin"), "http://localhost:5173")
        bad = c.options("/api/kis/status", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
        self.assertNotIn("access-control-allow-origin", bad.headers)

    def test_security_headers_present(self):
        r = self.client(LOCAL).get("/api/kis/status")
        self.assertEqual(r.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(r.headers.get("x-frame-options"), "DENY")
        self.assertEqual(r.headers.get("cache-control"), "no-store")

    def test_login_body_is_length_limited(self):
        c = self.client(LAN)
        self.assertEqual(c.post("/api/auth/login", json={"password": "가" * 500}).status_code, 422)


class EnvReloadTest(unittest.TestCase):
    """비밀번호 설정.bat으로 .env가 바뀌면 서버를 다시 켜지 않아도 새 비밀번호가 적용되고 예전 로그인은 풀림"""

    @staticmethod
    def write_env(path, password, secret_char):
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"APP_PASSWORD_HASH={sec.hash_password(password, iters=1000)}\nAPP_SESSION_SECRET={secret_char * 64}\n")

    def test_changed_env_file_is_reloaded_and_old_sessions_die(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, ".env")
            self.write_env(path, "첫번째-비밀번호-1", "a")
            with mock.patch.dict(os.environ, {"APP_PASSWORD_HASH": "", "APP_SESSION_SECRET": ""}), mock.patch.object(main, "_env_mtime", None):
                self.assertTrue(main._sync_auth_env(path))
                old_token = sec.make_session(os.environ["APP_SESSION_SECRET"])
                self.assertTrue(sec.verify_session(old_token, os.environ["APP_SESSION_SECRET"]))
                self.assertTrue(sec.verify_password("첫번째-비밀번호-1", os.environ["APP_PASSWORD_HASH"]))
                self.assertFalse(main._sync_auth_env(path))                                  # 안 바뀌었으면 아무것도 안 함
                self.write_env(path, "두번째-비밀번호-2", "b")
                t = os.path.getmtime(path) + 10
                os.utime(path, (t, t))
                self.assertTrue(main._sync_auth_env(path))                                   # 바뀌었으니 다시 읽음
                self.assertTrue(sec.verify_password("두번째-비밀번호-2", os.environ["APP_PASSWORD_HASH"]))
                self.assertFalse(sec.verify_password("첫번째-비밀번호-1", os.environ["APP_PASSWORD_HASH"]))
                self.assertFalse(sec.verify_session(old_token, os.environ["APP_SESSION_SECRET"]))   # 예전 로그인은 무효


if __name__ == "__main__":
    unittest.main()
