# market_clock.py
"""한국·미국 증시 장 시간 계산 (개장 전 / 장중 / 마감 / 휴장, 다음 개장·마감 시각).

- 한국(KRX): 정규장 09:00~15:30 (한국 시간). 매년 첫 거래일은 10:00 개장. 12/31은 연말 휴장.
- 미국(NYSE·나스닥): 정규장 09:30~16:00 (뉴욕 시간, 서머타임 자동 반영). 조기 폐장일은 13:00 마감.
  프리마켓 04:00~09:30, 애프터마켓 16:00~20:00.
- 공휴일: `holidays` 라이브러리 (한국 공휴일·대체공휴일·선거일, NYSE 휴장일)
- 미국 조기 폐장일: day-trader-skill trader-scanner의 NYSE 일정 (MIT)

계산 결과는 네이버 실시간 장 상태(marketStatus)와 대조합니다. 장중 판단은 순수 함수라 테스트 가능합니다.
"""
import datetime as dt
from functools import lru_cache
from zoneinfo import ZoneInfo

import holidays
import requests

KST = ZoneInfo("Asia/Seoul")
ET = ZoneInfo("America/New_York")

MARKETS = {
    "KR": {"name": "한국 증시", "sub": "코스피 · 코스닥", "tz": KST, "tz_label": "한국 시간",
           "open": dt.time(9, 0), "close": dt.time(15, 30),
           "live_url": "https://m.stock.naver.com/api/index/KOSPI/basic"},
    "US": {"name": "미국 증시", "sub": "뉴욕 · 나스닥", "tz": ET, "tz_label": "뉴욕 시간",
           "open": dt.time(9, 30), "close": dt.time(16, 0),
           "pre": dt.time(4, 0), "after": dt.time(20, 0),
           "live_url": "https://api.stock.naver.com/index/.INX/basic"},
}

KR_FIRST_DAY_OPEN = dt.time(10, 0)          # 매년 첫 거래일은 1시간 늦게 개장
US_EARLY_CLOSE_TIME = dt.time(13, 0)
US_EARLY_CLOSE = {                           # trader-scanner NYSE_EARLY_CLOSE
    "2026-11-27": "추수감사절 다음 날", "2026-12-24": "크리스마스 이브", "2027-11-26": "추수감사절 다음 날",
}
US_HOLIDAY_KO = {                            # NYSE 휴장일 영문명 → 한국어
    "New Year": "새해 첫날", "Martin Luther King": "마틴 루터 킹 데이", "Washington": "대통령의 날",
    "Good Friday": "성금요일", "Memorial": "메모리얼 데이", "Juneteenth": "준틴스",
    "Independence": "독립기념일", "Labor": "노동절", "Thanksgiving": "추수감사절", "Christmas": "크리스마스",
}
WEEKDAY_KO = "월화수목금토일"


@lru_cache(maxsize=16)
def _holidays(market: str, year: int) -> dict:
    if market == "KR":
        days = dict(holidays.country_holidays("KR", years=year, language="ko"))
        year_end = dt.date(year, 12, 31)
        if year_end.weekday() < 5:
            days.setdefault(year_end, "연말 휴장일")
        return days
    out = {}
    for d, name in holidays.financial_holidays("XNYS", years=year).items():
        out[d] = next((ko for en, ko in US_HOLIDAY_KO.items() if en in name), name)
    return out


def holiday_name(market: str, d: dt.date):
    return _holidays(market, d.year).get(d)


def is_trading_day(market: str, d: dt.date) -> bool:
    return d.weekday() < 5 and holiday_name(market, d) is None


def _first_trading_day_of_year(market: str, year: int) -> dt.date:
    d = dt.date(year, 1, 1)
    while not is_trading_day(market, d):
        d += dt.timedelta(days=1)
    return d


def session(market: str, d: dt.date):
    """그날 정규장 (개장, 마감) — 현지 시간대 datetime. 거래일이 아니면 None"""
    if not is_trading_day(market, d):
        return None
    m = MARKETS[market]
    open_t, close_t = m["open"], m["close"]
    if market == "KR" and d == _first_trading_day_of_year("KR", d.year):
        open_t = KR_FIRST_DAY_OPEN
    if market == "US" and d.isoformat() in US_EARLY_CLOSE:
        close_t = US_EARLY_CLOSE_TIME
    tz = m["tz"]
    return dt.datetime.combine(d, open_t, tz), dt.datetime.combine(d, close_t, tz)


def next_session(market: str, after: dt.date):
    """`after` 다음 날부터 찾은 첫 거래일의 (개장, 마감)"""
    d = after + dt.timedelta(days=1)
    for _ in range(30):
        s = session(market, d)
        if s:
            return s
        d += dt.timedelta(days=1)
    return None


def _fmt_day(local: dt.datetime) -> str:
    return f"{local.month}/{local.day}({WEEKDAY_KO[local.weekday()]})"


def market_state(market: str, now: dt.datetime) -> dict:
    """현재 시각 기준 장 상태. now는 시간대 정보가 있는 datetime"""
    m = MARKETS[market]
    local = now.astimezone(m["tz"])
    today = local.date()
    s = session(market, today)
    phase = None
    progress = None

    if s and local < s[0]:
        status, label = "pre", "장 시작 전"
        target_kind, target = "open", s[0]
        if market == "US" and local.time() >= m["pre"]:
            phase, label = "premarket", "프리마켓"
        shown = s
    elif s and local < s[1]:
        status, label = "open", "장 운영 중"
        target_kind, target = "close", s[1]
        progress = round((local - s[0]) / (s[1] - s[0]) * 100, 1)
        shown = s
    else:
        nxt = next_session(market, today)
        target_kind, target = "open", nxt[0]
        shown = nxt
        if s:   # 오늘 장은 끝남
            status, label = "closed", "장 마감"
            if market == "US" and local.time() < m["after"]:
                phase, label = "afterhours", "애프터마켓"
        elif today.weekday() >= 5:
            status, label = "weekend", "주말 휴장"
        else:
            status, label = "holiday", f"휴장 · {holiday_name(market, today)}"

    open_kst, close_kst = shown[0].astimezone(KST), shown[1].astimezone(KST)
    is_today = shown[0].date() == today
    return {
        "market": market, "name": m["name"], "sub": m["sub"],
        "status": status, "label": label, "phase": phase, "progress": progress,
        "holiday_name": holiday_name(market, today),
        "target_kind": target_kind,                 # 다음에 일어날 일: open | close
        "target_at": target.isoformat(),            # 카운트다운 대상 시각
        "session": {
            "is_today": is_today,
            "day_label": "오늘" if is_today else _fmt_day(shown[0]),
            "open_local": shown[0].strftime("%H:%M"), "close_local": shown[1].strftime("%H:%M"),
            "open_kst": open_kst.strftime("%H:%M"), "close_kst": close_kst.strftime("%H:%M"),
            "kst_day_label": _fmt_day(open_kst),
            "tz_label": m["tz_label"],
            "early_close": US_EARLY_CLOSE.get(shown[0].date().isoformat()) if market == "US" else None,
            "late_open": market == "KR" and shown[0].time() == KR_FIRST_DAY_OPEN,
            "open_at": shown[0].isoformat(), "close_at": shown[1].isoformat(),   # 화면에서 진행률 계산용
        },
        "local_time": local.strftime("%H:%M"),
        "local_day_label": _fmt_day(local),
    }


def live_status(market: str):
    """네이버 실시간 장 상태 (OPEN / CLOSE / PREOPEN 등). 실패하면 None"""
    try:
        r = requests.get(MARKETS[market]["live_url"], headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
        return r.json().get("marketStatus")
    except Exception:
        return None


# 시장 홈 맨 위 지수 카드: (키, 이름, 네이버 주소). 환율은 따로 받는 환율 값을 합쳐서 씀
INDEXES = [
    ("KOSPI", "코스피", "https://m.stock.naver.com/api/index/KOSPI/basic"),
    ("KOSDAQ", "코스닥", "https://m.stock.naver.com/api/index/KOSDAQ/basic"),
    ("NASDAQ", "나스닥", "https://api.stock.naver.com/index/.IXIC/basic"),
]


def parse_index(d: dict, key: str, name: str) -> dict:
    """네이버 지수 응답 → {key, name, price, change, change_rate}. 값이 없거나 이상하면 price=None"""
    def num(s):
        return float(str(s).replace(",", ""))
    try:
        return {"key": key, "name": name, "price": num(d["closePrice"]), "change": num(d["compareToPreviousClosePrice"]),
                "change_rate": num(d["fluctuationsRatio"])}
    except (KeyError, TypeError, ValueError):
        return {"key": key, "name": name, "price": None, "change": None, "change_rate": None}


def get_market_indices() -> list:
    out = []
    for key, name, url in INDEXES:
        item = parse_index({}, key, name)
        for attempt in (1, 2):                   # 서버가 막 켜져 요청이 몰릴 때 한 번 실패해도 바로 한 번 더 시도 (실패 값이 1분 동안 남지 않게)
            try:
                item = parse_index(requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5).json(), key, name)
                if item["price"] is not None:
                    break
            except Exception as e:
                print(f"⚠️ 지수 조회 실패({key}, {attempt}번째): {e}")
        out.append(item)
    return out


def get_market_clock() -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    out = {"server_now": now.isoformat(), "markets": []}
    for market in ("KR", "US"):
        state = market_state(market, now)
        live = live_status(market)
        state["live_status"] = live
        # 일정상 장중인데 실시간 상태가 마감(또는 그 반대)이면 표시 (임시 휴장, 데이터 지연 등)
        if live in ("OPEN", "CLOSE"):
            state["live_mismatch"] = (live == "OPEN") != (state["status"] == "open")
        else:
            state["live_mismatch"] = False
        out["markets"].append(state)
    return out
