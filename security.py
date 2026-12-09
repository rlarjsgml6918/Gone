"""접속 보안: 폰·다른 기기에서 이 앱에 들어올 때를 위한 순수 함수 모음 (네트워크 없음, 테스트 가능).

원칙
- 이 PC에서 직접(127.0.0.1) 쓸 때는 지금처럼 로그인 없이 쓴다.
- 다른 기기는 (1) Tailscale 주소에서만 허용하고(집 와이파이 등 내부망은 APP_ALLOW_LAN=1일 때만), (2) 비밀번호 로그인을 거쳐야 하며, (3) 비밀번호를 설정하지 않았다면 아예 막는다.
- 비밀번호는 PBKDF2 해시로만 저장하고, 로그인 상태는 서명된 쿠키 토큰(서버에 저장하지 않음)으로 확인한다.
  APP_SESSION_SECRET을 바꾸면 모든 기기가 로그아웃된다.
"""
import base64
import hashlib
import hmac
import ipaddress
import math
import secrets
import time
from urllib.parse import urlparse

COOKIE_NAME = "gsv_session"
SESSION_DAYS = 30
MIN_PASSWORD_LEN = 8
PBKDF2_ITERS = 240_000
# 접속을 허용하는 주소 대역. 파이썬의 is_private는 시험용·예약 대역까지 '사설'로 쳐서 쓰지 않고 직접 적음.
# 기본은 이 PC + Tailscale(암호화된 개인 통로)만. 집 와이파이 같은 내부망은 APP_ALLOW_LAN=1일 때만 (학교·카페처럼 여러 사람이 쓰는 와이파이에서는 켜지 말 것)
_nets = lambda *n: tuple(ipaddress.ip_network(x) for x in n)
LOCAL_NETS = _nets("127.0.0.0/8", "::1/128")
TAILSCALE_NETS = _nets("100.64.0.0/10", "fd7a:115c:a1e0::/48")
LAN_NETS = _nets("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "fc00::/7", "fe80::/10")
DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


# ───────────────────────────── 비밀번호 ─────────────────────────────

def hash_password(password: str, salt: bytes | None = None, iters: int = PBKDF2_ITERS) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return f"pbkdf2_sha256${iters}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    """저장된 해시와 비교. 형식이 이상하거나 비어 있으면 항상 False (시간차로 길이를 알아내지 못하게 상수 시간 비교)"""
    try:
        scheme, iters, salt_hex, hash_hex = (stored or "").split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", (password or "").encode("utf-8"), bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def password_problem(password: str) -> str | None:
    """새 비밀번호가 너무 약하면 이유를, 괜찮으면 None"""
    if len(password or "") < MIN_PASSWORD_LEN:
        return f"비밀번호는 {MIN_PASSWORD_LEN}자 이상이어야 해요."
    if len(set(password)) < 4:
        return "같은 글자를 반복한 비밀번호는 쓸 수 없어요."
    return None


def new_secret() -> str:
    return secrets.token_hex(32)


# ───────────────────────────── 로그인 상태(서명된 토큰) ─────────────────────────────

def _sign(secret: str, payload: str) -> str:
    return base64.urlsafe_b64encode(hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).digest()).decode().rstrip("=")


def make_session(secret: str, now: float | None = None, days: int = SESSION_DAYS) -> str:
    expires = int((now if now is not None else time.time()) + days * 86400)
    payload = f"{expires}.{secrets.token_urlsafe(8)}"
    return f"{payload}.{_sign(secret, payload)}"


def verify_session(token: str | None, secret: str | None, now: float | None = None) -> bool:
    if not token or not secret:
        return False
    try:
        expires, nonce, sig = token.split(".")
        if not hmac.compare_digest(sig, _sign(secret, f"{expires}.{nonce}")):
            return False
        return int(expires) > (now if now is not None else time.time())
    except (ValueError, TypeError):
        return False


# ───────────────────────────── 어디서 온 요청인가 ─────────────────────────────

def _addr(host: str | None):
    try:
        a = ipaddress.ip_address((host or "").strip().strip("[]"))
    except ValueError:
        return None
    return a.ipv4_mapped if getattr(a, "ipv4_mapped", None) else a


def is_loopback(host: str | None) -> bool:
    a = _addr(host)
    return bool(a and a.is_loopback)


def is_trusted_network(host: str | None, allow_lan: bool = False) -> bool:
    """이 PC와 Tailscale 주소만 True. allow_lan=True면 집·회사 내부망도 허용. 공개 인터넷 주소와 알 수 없는 값은 항상 False"""
    a = _addr(host)
    if a is None:
        return False
    nets = LOCAL_NETS + TAILSCALE_NETS + (LAN_NETS if allow_lan else ())
    return any(a.version == n.version and a in n for n in nets)


def is_protected_path(path: str) -> bool:
    return path.startswith("/api/") or path in DOC_PATHS


def decide_access(*, host: str | None, proxied: bool, path: str, authed: bool, configured: bool, allow_lan: bool = False) -> tuple[bool, int, str]:
    """(허용 여부, 거절 상태코드, 이유). 서버 미들웨어가 요청마다 부름.
    proxied: 요청에 X-Forwarded-For 같은 중계 표시가 있음 → 이 PC에서 온 것처럼 보이는 요청이라도 믿지 않음"""
    if not is_trusted_network(host, allow_lan):
        return False, 403, "blocked_network"
    if is_loopback(host) and not proxied:
        return True, 200, "local"
    if path == "/api/auth/status":
        return True, 200, "auth_status"
    if not configured:
        return False, 403, "password_not_set"
    if path in ("/api/auth/login", "/api/auth/logout"):
        return True, 200, "auth"
    if not is_protected_path(path):
        return True, 200, "static"          # 화면 파일은 비밀이 없으므로 로그인 화면을 보여 주려고 열어 둠
    return (True, 200, "authed") if authed else (False, 401, "login_required")


_LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")


def _hostname(netloc: str | None) -> str:
    n = (netloc or "").strip().lower()
    return n.rsplit(":", 1)[0] if n.count(":") == 1 else n    # 포트 떼기 ([::1]:8000은 그대로 둠)


def local_request_ok(origin: str | None, host: str | None) -> bool:
    """이 PC에서 직접 온 요청도 '주소창에 localhost로 연 우리 화면'에서 온 것만 허용.
    - Host가 localhost류가 아니면 거절: 악성 사이트가 자기 도메인을 127.0.0.1로 돌려 놓고(DNS 리바인딩) 계좌·보유 종목을 읽어 가는 것 방지
    - Origin이 있는데 localhost가 아니면 거절: 아무 웹사이트가 reset 같은 요청을 몰래 보내는 것 방지"""
    h = (host or "").strip().lower()
    if _hostname(h) not in _LOCAL_HOSTS and not h.startswith("[::1]"):
        return False
    if not origin:
        return True
    try:
        o = urlparse(origin)
    except ValueError:
        return False
    return o.scheme in ("http", "https") and (_hostname(o.netloc) in _LOCAL_HOSTS or o.netloc.lower().startswith("[::1]"))


def same_origin_ok(method: str, origin: str | None, host: str | None) -> bool:
    """로그인 쿠키로 값을 바꾸는 요청(POST 등)은, Origin이 있다면 이 서버 주소와 같아야 함 (다른 사이트가 몰래 요청하는 것 방지)"""
    if method.upper() in ("GET", "HEAD", "OPTIONS") or not origin:
        return True
    try:
        return urlparse(origin).netloc.lower() == (host or "").lower()
    except ValueError:
        return False


# ───────────────────────────── 횟수 제한 ─────────────────────────────

class LoginLimiter:
    """같은 주소에서 비밀번호를 연달아 틀리면 잠깐 막음 (무차별 대입 방지). 서버를 다시 켜면 초기화됨"""

    def __init__(self, max_fails: int = 5, window_sec: int = 900, lock_sec: int = 900):
        self.max_fails, self.window, self.lock = max_fails, window_sec, lock_sec
        self._fails: dict[str, list[float]] = {}
        self._locked: dict[str, float] = {}

    def locked_for(self, ip: str, now: float | None = None) -> int:
        now = time.time() if now is None else now
        until = self._locked.get(ip, 0)
        if until > now:
            return math.ceil(until - now)
        self._locked.pop(ip, None)
        return 0

    def fail(self, ip: str, now: float | None = None) -> bool:
        """실패 기록. 이번 실패로 잠기면 True"""
        now = time.time() if now is None else now
        recent = [t for t in self._fails.get(ip, []) if now - t < self.window] + [now]
        self._fails[ip] = recent
        if len(self._fails) > 500:                                   # 메모리가 무한히 늘지 않게 오래된 것부터 정리
            for k in list(self._fails)[:100]:
                self._fails.pop(k, None)
        if len(recent) >= self.max_fails:
            self._locked[ip] = now + self.lock
            self._fails.pop(ip, None)
            return True
        return False

    def ok(self, ip: str) -> None:
        self._fails.pop(ip, None)


class RateLimiter:
    """주소별 분당 요청 수 제한 (이 PC에서 오는 요청은 제외하고 쓴다). 폭주하는 기기가 서버를 막는 것을 방지"""

    def __init__(self, limit: int = 300, window_sec: int = 60):
        self.limit, self.window = limit, window_sec
        self._hits: dict[str, list[float]] = {}

    def allow(self, ip: str, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        hits = [t for t in self._hits.get(ip, []) if now - t < self.window]
        if len(hits) >= self.limit:
            self._hits[ip] = hits
            return False
        hits.append(now)
        self._hits[ip] = hits
        if len(self._hits) > 500:
            for k in list(self._hits)[:100]:
                self._hits.pop(k, None)
        return True
