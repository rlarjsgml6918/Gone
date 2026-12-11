"""실시간 순위 · 지금 뜨는 산업 · 외국인·기관 수급 · 미니 차트 데이터.

한국: 네이버 모바일 증권 API (순위 / 업종·테마 / 종목별 투자자 동향 / 일봉 차트)
미국: yfinance 스크리너 (most_actives, day_gainers, day_losers) + 일봉
금액은 모두 원화로 환산해 내려보냄 (미국 종목은 호출한 쪽이 넘겨 준 환율 사용).
"""
import datetime as dt
import re
from concurrent.futures import ThreadPoolExecutor

import requests
import yfinance as yf

from us_names_ko import korean_name

NAVER_M = "https://m.stock.naver.com/api"
NAVER_CHART = "https://api.stock.naver.com/chart/domestic/item"
HEADERS = {"User-Agent": "Mozilla/5.0"}
PAGE_MAX = 100                    # 네이버 API 한 페이지 상한 (초과하면 400 오류)

SORT_KR = {"value": "priceTop", "volume": "quantTop", "up": "up", "down": "down", "cap": "marketValue"}
SORTS = tuple(SORT_KR)
MARKETS = ("ALL", "KR", "US")


def num(text):
    """'1,234' '+5,140,224' '-1.5' '3.2%' → float, 못 읽으면 None"""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    m = re.search(r"[-+]?\d[\d,]*\.?\d*", str(text))
    return float(m.group(0).replace(",", "")) if m else None


def fmt_krw(v):
    """원 → '2.4조원' / '466억원' / '3,200만원'"""
    if v is None:
        return "—"
    a = abs(v)
    if a >= 1e12:
        return f"{v / 1e12:,.1f}조원"
    if a >= 1e8:
        return f"{v / 1e8:,.0f}억원"
    if a >= 1e4:
        return f"{v / 1e4:,.0f}만원"
    return f"{v:,.0f}원"


# 연결을 재사용해야 2,600종목 수집이 빨라짐 (요청마다 새 연결이면 약 7배 느림). 스크리너가 12스레드로 같이 씀
_session = requests.Session()
_session.mount("https://", requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=16))


def _get(url, timeout=10):
    r = _session.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


# ───────────────────────────── 실시간 순위 ─────────────────────────────

def kr_row(s: dict, exchange: str) -> dict | None:
    """네이버 순위 한 줄 → 공통 행. 가격을 못 읽으면 None"""
    price = num(s.get("closePrice"))
    code = s.get("itemCode")
    if price is None or not code:
        return None
    rate = num(s.get("fluctuationsRatio"))
    change = num(s.get("compareToPreviousClosePrice"))
    # 'compareToPreviousClosePrice'는 하락일 때도 부호가 붙어 오지만, 안전하게 등락률 부호에 맞춤
    if change is not None and rate is not None and rate < 0 < change:
        change = -change
    value = (num(s.get("accumulatedTradingValue")) or 0) * 1e6     # 백만원 단위
    cap = (num(s.get("marketValue")) or 0) * 1e8                    # 억원 단위
    return {
        "ticker": code, "name": s.get("stockName") or code, "market": "KR", "exchange": exchange,
        "is_etf": s.get("stockEndType") != "stock",
        "price": price, "price_text": f"{price:,.0f}원", "change": change, "change_rate": rate,
        "volume": num(s.get("accumulatedTradingVolume")) or 0,
        "value_krw": value, "value_text": fmt_krw(value), "cap_krw": cap, "cap_text": fmt_krw(cap),
        "traded_at": s.get("localTradedAt"),
    }


def kr_rank(sort: str, exchange: str = "ALL", include_etf: bool = False) -> list:
    cats = ["KOSPI", "KOSDAQ"] if exchange == "ALL" else [exchange]

    def one(cat):
        data = _get(f"{NAVER_M}/stocks/{SORT_KR[sort]}/{cat}?page=1&pageSize={PAGE_MAX}")
        return [r for r in (kr_row(s, cat) for s in data.get("stocks", [])) if r]

    with ThreadPoolExecutor(len(cats)) as ex:
        rows = [r for part in ex.map(one, cats) for r in part]
    return rows if include_etf else [r for r in rows if not r["is_etf"]]


US_SCREEN = {"value": "most_actives", "volume": "most_actives", "cap": "most_actives",
             "up": "day_gainers", "down": "day_losers"}


def us_row(q: dict, fx: float) -> dict | None:
    price, sym = q.get("regularMarketPrice"), q.get("symbol")
    if price is None or not sym:
        return None
    vol = q.get("regularMarketVolume") or 0
    cap = q.get("marketCap") or 0
    return {
        "ticker": sym, "name": korean_name(sym, q.get("shortName") or q.get("longName") or sym), "market": "US",
        "exchange": q.get("fullExchangeName") or "US", "is_etf": q.get("quoteType") == "ETF",
        "price": float(price), "price_text": f"${price:,.2f}", "change": q.get("regularMarketChange"),
        "change_rate": q.get("regularMarketChangePercent"), "volume": vol,
        "value_krw": price * vol * fx, "value_text": fmt_krw(price * vol * fx),
        "cap_krw": cap * fx, "cap_text": fmt_krw(cap * fx) if cap else "—", "traded_at": None,
    }


def us_rank(sort: str, fx: float, include_etf: bool = False) -> list:
    res = yf.screen(US_SCREEN[sort], count=100)
    rows = [r for r in (us_row(q, fx) for q in res.get("quotes", [])) if r]
    return rows if include_etf else [r for r in rows if not r["is_etf"]]


def sort_rows(rows: list, sort: str) -> list:
    key = {"value": lambda r: r["value_krw"], "volume": lambda r: r["volume"], "cap": lambda r: r["cap_krw"],
           "up": lambda r: r["change_rate"] if r["change_rate"] is not None else -1e9,
           "down": lambda r: -(r["change_rate"] if r["change_rate"] is not None else 1e9)}[sort]
    return sorted(rows, key=key, reverse=True)


def rank(sort: str = "value", market: str = "ALL", include_etf: bool = False, limit: int = 50, fx: float = 1400.0) -> list:
    """실시간 순위. market: ALL(국내+해외) | KR | US. 미국 쪽이 실패해도 국내만으로 보여줌"""
    rows = []
    if market in ("ALL", "KR"):
        rows += kr_rank(sort, "ALL", include_etf)
    if market in ("ALL", "US"):
        try:
            rows += us_rank(sort, fx, include_etf)
        except Exception as e:
            if market == "US":
                raise
            print(f"⚠️ 미국 순위 조회 실패(국내만 표시): {e}")
    return [{**r, "rank": i + 1} for i, r in enumerate(sort_rows(rows, sort)[:limit])]


# ───────────────────────────── 지금 뜨는 산업·테마 ─────────────────────────────

def _leaders(kind: str, no: int, n: int = 3) -> list:
    try:
        data = _get(f"{NAVER_M}/stocks/{kind}/{no}?page=1&pageSize={PAGE_MAX}")
    except Exception:
        return []
    stocks = [s for s in data.get("stocks", []) if s.get("stockEndType") == "stock"]
    stocks.sort(key=lambda s: num(s.get("marketValue")) or 0, reverse=True)
    return [{"ticker": s["itemCode"], "name": s["stockName"], "change_rate": num(s.get("fluctuationsRatio"))}
            for s in stocks[:n]]


def hot_groups(kind: str = "industry", limit: int = 20) -> list:
    """등락률 높은 업종/테마. kind: industry | theme"""
    data = _get(f"{NAVER_M}/stocks/{kind}?page=1&pageSize={PAGE_MAX}")
    groups = [g for g in data.get("groups", []) if num(g.get("changeRate")) is not None and (g.get("totalCount") or 0) >= 3]
    groups.sort(key=lambda g: num(g["changeRate"]), reverse=True)
    groups = groups[:limit]
    with ThreadPoolExecutor(8) as ex:
        leaders = list(ex.map(lambda g: _leaders(kind, g["no"]), groups))
    return [{"no": g["no"], "name": g["name"], "change_rate": num(g["changeRate"]), "count": g.get("totalCount"),
             "rise": g.get("riseCount"), "fall": g.get("fallCount"), "leaders": ld}
            for g, ld in zip(groups, leaders)]


# ───────────────────────────── 외국인·기관 수급 ─────────────────────────────

FLOW_UNIVERSE = 120     # 거래대금 상위 이만큼의 종목에서 수급을 계산


def flow_days(code: str, days: int = 5) -> list:
    """종목의 최근 거래일별 외국인·기관·개인 순매수 수량 [{date, foreign, organ, person, price}] (최신순)"""
    out = []
    for d in _get(f"{NAVER_M}/stock/{code}/trend?pageSize={days}"):
        out.append({"date": d.get("bizdate"), "foreign": num(d.get("foreignerPureBuyQuant")) or 0,
                    "organ": num(d.get("organPureBuyQuant")) or 0, "person": num(d.get("individualPureBuyQuant")) or 0,
                    "price": num(d.get("closePrice")) or 0})
    return out


def flow_summary(row: dict, days: list) -> dict | None:
    """수급 한 종목 요약. 금액 = 순매수 수량 × 그날 종가. 두 주체가 모두 3일 연속 순매수면 쌍끌이"""
    if not days:
        return None
    d0 = days[0]
    last3 = days[:3]
    both3 = len(last3) == 3 and all(x["foreign"] > 0 and x["organ"] > 0 for x in last3)
    return {"ticker": row["ticker"], "name": row["name"], "price": row["price"], "price_text": row["price_text"],
            "change_rate": row["change_rate"], "date": d0["date"],
            "foreign_krw": d0["foreign"] * d0["price"], "organ_krw": d0["organ"] * d0["price"],
            "person_krw": d0["person"] * d0["price"],
            "foreign_text": fmt_krw(d0["foreign"] * d0["price"]), "organ_text": fmt_krw(d0["organ"] * d0["price"]),
            "both3": both3,
            "foreign_streak": _streak([x["foreign"] for x in days]), "organ_streak": _streak([x["organ"] for x in days])}


def _streak(vals: list) -> int:
    """최신일부터 연속으로 순매수(+)였던 일수. 순매도 연속이면 음수"""
    if not vals or vals[0] == 0:
        return 0
    sign = 1 if vals[0] > 0 else -1
    n = 0
    for v in vals:
        if v * sign > 0:
            n += 1
        else:
            break
    return n * sign


def investor_flows() -> dict:
    """거래대금 상위 종목의 외국인·기관 순매수 (직전 거래일 확정 기준)"""
    rows = sort_rows(kr_rank("value", "ALL", include_etf=False), "value")[:FLOW_UNIVERSE]

    def one(r):
        try:
            return flow_summary(r, flow_days(r["ticker"]))
        except Exception:
            return None

    with ThreadPoolExecutor(12) as ex:
        items = [x for x in ex.map(one, rows) if x]
    return {"items": items, "date": max((x["date"] for x in items), default=None), "universe": len(rows)}


# ───────────────────────────── 미니 차트 ─────────────────────────────

def candles(ticker: str, market: str, days: int = 90) -> list:
    """일봉 [{d, o, h, l, c, v}] (오래된 순)"""
    if market == "KR":
        end = dt.date.today()
        start = end - dt.timedelta(days=int(days * 1.6) + 7)
        data = _get(f"{NAVER_CHART}/{ticker}?periodType=dayCandle&startDateTime={start:%Y%m%d}&endDateTime={end:%Y%m%d}")
        rows = [{"d": p["localDate"], "o": p.get("openPrice"), "h": p.get("highPrice"), "l": p.get("lowPrice"),
                 "c": p.get("closePrice"), "v": p.get("accumulatedTradingVolume") or 0}
                for p in data.get("priceInfos", [])]
    else:
        hist = yf.Ticker(ticker).history(period="6mo", auto_adjust=False).dropna(subset=["Close"])
        rows = [{"d": i.strftime("%Y%m%d"), "o": float(r.Open), "h": float(r.High), "l": float(r.Low),
                 "c": float(r.Close), "v": float(r.Volume)} for i, r in hist.iterrows()]
    rows = [r for r in rows if None not in (r["o"], r["h"], r["l"], r["c"])]
    return rows[-days:]


# ───────────────────────────── 상세 화면 캔들 차트 (기간별) ─────────────────────────────

DAILY_PERIODS = ("1m", "6m", "ytd", "1y")
INTRADAY = {"1d": ("1d", "5m"), "5d": ("5d", "15m")}      # 기간 → (yfinance period, 봉 간격)
CANDLE_PERIODS = DAILY_PERIODS + tuple(INTRADAY)


def daily_start(period: str, today: dt.date) -> dt.date:
    """일봉 기간의 시작 날짜"""
    return {"1m": today - dt.timedelta(days=31), "6m": today - dt.timedelta(days=183),
            "ytd": dt.date(today.year, 1, 1), "1y": today - dt.timedelta(days=365)}[period]


def normalize_candles(rows: list) -> list:
    """캔들 목록 정리: 값이 빠진 봉 제거, 시간순 정렬, 고가·저가가 시가·종가를 포함하도록 보정, 거래량은 0 이상 숫자"""
    out = []
    for r in rows:
        try:
            o, h, l, c = (float(r[k]) for k in ("o", "h", "l", "c"))
        except (TypeError, ValueError, KeyError):
            continue
        if any(v != v or v <= 0 for v in (o, h, l, c)):       # NaN·0 이하 제외
            continue
        v = r.get("v")
        v = float(v) if isinstance(v, (int, float)) and v == v and v > 0 else 0.0
        out.append({"t": r["t"], "o": o, "h": max(h, o, c), "l": min(l, o, c), "c": c, "v": v})
    out.sort(key=lambda x: x["t"])
    return out


def _kr_daily_rows(code: str, start: dt.date, today: dt.date) -> list:
    """국내 일봉: pykrx(기간을 정확히 줌)를 먼저, 안 되면 네이버 차트(최근 약 110거래일만 줌)를 시작일로 잘라서 씀"""
    try:
        from stock_price import _pykrx_daily
        df = _pykrx_daily(code, start=start)
        if df is not None and len(df):
            return [{"t": i.strftime("%Y-%m-%d"), "o": r["Open"], "h": r["High"], "l": r["Low"], "c": r["Close"], "v": r.iloc[4]}
                    for i, r in df.iterrows()]
    except Exception as e:
        print(f"⚠️ pykrx 캔들 실패({code}), 네이버 차트로 대체: {e}")
    data = _get(f"{NAVER_CHART}/{code}?periodType=dayCandle&startDateTime={start:%Y%m%d}&endDateTime={today:%Y%m%d}")
    rows = [{"t": f"{p['localDate'][:4]}-{p['localDate'][4:6]}-{p['localDate'][6:]}", "o": p.get("openPrice"),
             "h": p.get("highPrice"), "l": p.get("lowPrice"), "c": p.get("closePrice"), "v": p.get("accumulatedTradingVolume")}
            for p in data.get("priceInfos", [])]
    return [r for r in rows if r["t"] >= start.isoformat()]


def candles_for_period(ticker: str, market: str, period: str, yf_symbol: str | None = None) -> list:
    """상세 화면용 캔들 [{t, o, h, l, c, v}] (t는 'YYYY-MM-DD' 또는 분봉이면 'YYYY-MM-DD HH:MM', 거래소 현지 시각).
    일봉: 국내는 네이버 차트, 미국은 yfinance / 분봉(1d·5d): yfinance (국내는 .KS/.KQ 심볼)"""
    if period not in CANDLE_PERIODS:
        raise ValueError("지원하지 않는 기간이에요.")
    today = dt.date.today()
    rows = []
    if period in DAILY_PERIODS:
        start = daily_start(period, today)
        if market == "KR":
            rows = _kr_daily_rows(ticker, start, today)
        else:
            hist = yf.Ticker(ticker).history(start=start.isoformat(), auto_adjust=False).dropna(subset=["Close"])
            rows = [{"t": i.strftime("%Y-%m-%d"), "o": r.Open, "h": r.High, "l": r.Low, "c": r.Close, "v": r.Volume} for i, r in hist.iterrows()]
    else:
        sym = ticker if market == "US" else yf_symbol
        if not sym:
            return []
        yf_period, interval = INTRADAY[period]
        hist = yf.Ticker(sym).history(period=yf_period, interval=interval, auto_adjust=False).dropna(subset=["Close"])
        rows = [{"t": i.strftime("%Y-%m-%d %H:%M"), "o": r.Open, "h": r.High, "l": r.Low, "c": r.Close, "v": r.Volume} for i, r in hist.iterrows()]
    return normalize_candles(rows)
