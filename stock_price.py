# stock_price.py
import asyncio, json, math, os, re, threading, time, warnings
import yfinance as yf
import pandas as pd
import requests
from bs4 import BeautifulSoup

warnings.filterwarnings("ignore", category=UserWarning, module="bs4")

# 캐시 파일
CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
KRX_LISTING_CACHE_FILE = os.path.join(CACHE_DIR, "krx_listing_v6.json")
os.makedirs(CACHE_DIR, exist_ok=True)

TICKER_MAP = {
    "NVIDIA": {"name": "엔비디아", "ticker": "NVDA", "market": "US"},
    "APPLE": {"name": "애플", "ticker": "AAPL", "market": "US"},
    "TESLA": {"name": "테슬라", "ticker": "TSLA", "market": "US"},
    "MICROSOFT": {"name": "마이크로소프트", "ticker": "MSFT", "market": "US"},
    "GOOGLE": {"name": "구글", "ticker": "GOOGL", "market": "US"},
    "ALPHABET": {"name": "알파벳", "ticker": "GOOGL", "market": "US"},
    "AMAZON": {"name": "아마존", "ticker": "AMZN", "market": "US"},
    "META": {"name": "메타", "ticker": "META", "market": "US"},
    "TSMC": {"name": "TSMC", "ticker": "TSM", "market": "US"},
    "AMD": {"name": "AMD", "ticker": "AMD", "market": "US"},
    "PALANTIR": {"name": "팔란티어", "ticker": "PLTR", "market": "US"},
    "INTEL": {"name": "인텔", "ticker": "INTC", "market": "US"},
    "QUALCOMM": {"name": "퀄컴", "ticker": "QCOM", "market": "US"},
    "BROADCOM": {"name": "브로드컴", "ticker": "AVGO", "market": "US"},
    "MICRON": {"name": "마이크론", "ticker": "MU", "market": "US"},
    "NETFLIX": {"name": "넷플릭스", "ticker": "NFLX", "market": "US"},
    "ASML": {"name": "ASML", "ticker": "ASML", "market": "US"},
    "ARM": {"name": "ARM", "ticker": "ARM", "market": "US"},
    "UBER": {"name": "우버", "ticker": "UBER", "market": "US"},
}
# 한글 이름으로도 찾을 수 있게 역방향 사전 (예: "아마존" → AMZN)
KO_TICKER_MAP = {v["name"]: v for v in TICKER_MAP.values()}

# 회사명 비교 시 무시할 단어 (Inc., Corp. 등)
_NAME_STOPWORDS = {"inc", "corp", "corporation", "co", "ltd", "plc", "company",
                   "holdings", "holding", "group", "the", "com", "class", "sa", "nv", "ag"}

def _name_tokens(text: str) -> list:
    return [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w and w not in _NAME_STOPWORDS]

def names_match(expected: str, actual: str) -> bool:
    """AI가 적은 영문 회사명과 yfinance가 알려준 실제 회사명이 같은 회사인지 대략 비교"""
    exp, act = _name_tokens(expected), _name_tokens(actual or "")
    if not exp or not act:
        return False
    return exp[0] == act[0] or exp[0] in act[0] or act[0] in exp[0]

def _ticker_entry(entry):
    return {"code": entry["ticker"], "market": "US",
            "display_name": f"{entry['name']}({entry['ticker']})", "expect_name": None}

# KRX 상장목록은 한 번 읽으면 메모리에 보관 (여러 스레드가 동시에 불러도 1번만 로딩)
_krx_listing = None
_krx_lock = threading.Lock()

def get_krx_listing():
    global _krx_listing
    if _krx_listing is not None:
        return _krx_listing
    with _krx_lock:
        if _krx_listing is None:
            _krx_listing = _load_krx_listing()
        return _krx_listing

def _load_krx_listing():
    if os.path.exists(KRX_LISTING_CACHE_FILE):
        try:
            with open(KRX_LISTING_CACHE_FILE, "r", encoding="utf-8") as f: return json.load(f)["data"]
        except: pass
    try:
        url = "http://kind.krx.co.kr/corpgeneral/corpList.do?method=download&searchType=13"
        df = pd.read_html(url, header=0, encoding="euc-kr")[0]
        df = df.rename(columns={"회사명": "Name", "종목코드": "Code"})
        df["Code"] = df["Code"].astype(str).str.zfill(6)
        listing = df[["Code", "Name"]].dropna().to_dict("records")
        with open(KRX_LISTING_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"timestamp": time.time(), "data": listing}, f, ensure_ascii=False)
        return listing
    except: return []

def resolve_stock(name: str):
    """AI가 준 종목명을 (코드, 시장)으로 바꿉니다.
    예) "삼성전자", "005930", "NVDA", "아마존(Amazon.com Inc., AMZN)", "삼성전자(005930)"
    반환값의 expect_name이 있으면, 실제 조회된 회사명과 비교해 검증해야 합니다."""
    name = (name or "").strip()
    base = re.sub(r'\([^)]*\)|\[[^\]]*\]', '', name).strip()
    inner = ",".join(a or b for a, b in re.findall(r'\(([^)]*)\)|\[([^\]]*)\]', name))
    parts = [p.strip() for p in re.split(r'[,/]', inner) if p.strip()]
    # AI가 괄호 없이 "Ford Motor Company, F"처럼 줄 때가 있어 → 괄호 형식과 똑같이 처리
    if not parts and "," in base:
        parts = [p.strip() for p in base.split(",") if p.strip()]
        base = parts[0]

    # 1. 미리 아는 해외 종목 (영문/한글 이름)
    for cand in [base] + parts:
        words = _name_tokens(cand)
        key = cand.upper()
        if key in TICKER_MAP:
            return _ticker_entry(TICKER_MAP[key])
        if words and words[0].upper() in TICKER_MAP:
            return _ticker_entry(TICKER_MAP[words[0].upper()])
        if cand in KO_TICKER_MAP:
            return _ticker_entry(KO_TICKER_MAP[cand])

    # 2. 국내 종목: KRX 상장명(공백 무시)이 일치하면 최우선 (AI가 쓴 코드는 틀릴 때가 많음)
    listing = get_krx_listing()
    target = base.replace(" ", "")
    for item in listing:
        if item["Name"].replace(" ", "") == target:
            return {"code": item["Code"], "market": "KR", "display_name": item["Name"], "expect_name": None}
    # 네이버 표기 이름(예: 'LS ELECTRIC' — KRX 정식 명칭은 '엘에스일렉트릭')이면 네이버에서 받은 코드로
    if target in NAVER_NAME_TO_CODE:
        return {"code": NAVER_NAME_TO_CODE[target], "market": "KR", "display_name": base, "expect_name": None}
    # 이름이 안 맞으면 6자리 코드 사용 — 단, 실제 상장목록에 있는 코드만
    code_to_name = {item["Code"]: item["Name"] for item in listing}
    for cand in [base] + parts:
        if re.fullmatch(r'\d{6}', cand) and (cand in code_to_name or not listing):
            return {"code": cand, "market": "KR", "display_name": code_to_name.get(cand, cand), "expect_name": None}

    # 3. 이름 자체가 영문 티커 (예: "PLTR")
    if re.fullmatch(r'[A-Z]{1,5}', base):
        return {"code": base, "market": "US", "display_name": base, "expect_name": None}

    # 4. 괄호 안 티커 (예: "아마존(Amazon.com Inc., AMZN)")
    #    엉뚱한 회사 주가가 나오지 않도록, 괄호 안 영문 회사명과 실제 회사명이 맞을 때만 사용
    tickers = [p for p in parts if re.fullmatch(r'[A-Z]{1,5}', p)]
    eng_names = [p for p in parts if p not in tickers and re.search(r'[A-Za-z]{2,}', p)]
    if tickers and eng_names:
        return {"code": tickers[0], "market": "US",
                # 한글명은 AI가 잘못 붙일 수 있어 검증된 영문명을 함께 표시
                "display_name": f"{base}({eng_names[0]}, {tickers[0]})", "expect_name": eng_names[0]}

    return {"code": None, "market": None, "display_name": name, "expect_name": None}

def _num(text):
    try:
        return float(str(text).replace(",", "").strip())
    except (TypeError, ValueError):
        return None

def naver_quote(code: str):
    """네이버 실시간 시세 API. 현재가·등락률·시가·고가·저가·전일종가를 반환 (실패 시 None)"""
    try:
        url = f"https://polling.finance.naver.com/api/realtime/domestic/stock/{code}"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5).json()
        s = (r.get("datas") or [None])[0]
        if not s:
            return None
        price = _num(s.get("closePrice"))
        diff = _num(s.get("compareToPreviousClosePrice")) or 0.0
        rate = _num(s.get("fluctuationsRatio"))
        direction = (s.get("compareToPreviousPrice") or {}).get("name", "")
        sign = -1 if direction in ("FALLING", "LOWER_LIMIT") else 1
        if rate is not None:
            rate = abs(rate) * sign
        return {
            "current_price": price, "change_rate": rate,
            "open": _num(s.get("openPrice")), "high": _num(s.get("highPrice")), "low": _num(s.get("lowPrice")),
            "prev_close": price - sign * abs(diff) if price is not None else None,
        }
    except Exception:
        return None

def fetch_price(code, market, expect_name=None):
    if not code:
        return {"current_price": None, "change_rate": None}
    try:
        if market == "US":
            tk = yf.Ticker(code)
            # 장중에는 오늘 행이 빈 값(NaN)으로 올 때가 있어 제거
            closes = tk.history(period="5d")["Close"].dropna()
            if len(closes) < 2:
                return {"current_price": None, "change_rate": None}
            if expect_name:
                meta = tk.history_metadata or {}
                actual = meta.get("longName") or meta.get("shortName")
                if not names_match(expect_name, actual):
                    print(f"⚠️ 티커 불일치로 제외: {code} (AI: {expect_name} / 실제: {actual})")
                    return {"current_price": None, "change_rate": None}
            # 일봉 데이터는 최근 행이 비어 올 때가 있어, 현재가는 메타데이터의 최근 체결가를 우선 사용
            meta = tk.history_metadata or {}
            live, live_time = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
            if live and live_time is not None:
                live_date = pd.Timestamp(live_time).date()
                before = closes[[d.date() < live_date for d in closes.index]]
                if len(before) >= 1:
                    price, prev = float(live), float(before.iloc[-1])
                    return {"current_price": price, "change_rate": round(((price-prev)/prev)*100, 2)}
            price, prev = float(closes.iloc[-1]), float(closes.iloc[-2])
            return {"current_price": price, "change_rate": round(((price-prev)/prev)*100, 2)}
        else:
            # 1순위: 네이버 실시간 API (가장 안정적)
            nq = naver_quote(code)
            if nq and nq["current_price"] is not None:
                return {"current_price": nq["current_price"], "change_rate": nq["change_rate"]}

            # 2순위: 네이버 금융 HTML 파싱 (다중 선택자 시도)
            try:
                url = f"https://finance.naver.com/item/sise.naver?code={code}"
                resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5)
                resp.encoding = 'euc-kr'
                soup = BeautifulSoup(resp.text, "html.parser")

                # 현재가 - 여러 선택자 시도
                price = None
                for sel in ["#_nowVal", ".no_today .blind", "#chart_area .no_today .blind"]:
                    tag = soup.select_one(sel)
                    if tag:
                        price = float(tag.text.replace(",", ""))
                        break

                # 등락률 - 여러 선택자 시도
                rate = None
                for sel in ["#_rate", ".no_exday .blind", ".rate_info .blind"]:
                    tag = soup.select_one(sel)
                    if tag:
                        txt = tag.text.strip().replace("%", "").replace("+", "").replace(" ", "")
                        rate = float(txt)
                        break

                if price is not None:
                    return {"current_price": price, "change_rate": rate}
            except: pass

            # 3순위: yfinance fallback (.KS/.KQ)
            try:
                for suffix in [".KS", ".KQ"]:
                    hist = yf.Ticker(code + suffix).history(period="5d")["Close"].dropna()
                    if len(hist) >= 2:
                        price = float(hist.iloc[-1])
                        prev = float(hist.iloc[-2])
                        return {"current_price": price, "change_rate": round(((price-prev)/prev)*100, 2)}
            except: pass

    except Exception as e:
        print(f"DEBUG: {code} 조회실패 {e}")
    return {"current_price": None, "change_rate": None}

def get_stock_price(name: str):
    res = resolve_stock(name)
    data = fetch_price(res["code"], res["market"], res.get("expect_name"))
    # NaN/무한대 값은 조회 실패로 처리 (JSON에 NaN이 들어가면 프론트에서 파싱 에러)
    for k in ("current_price", "change_rate"):
        if data.get(k) is not None and not math.isfinite(data[k]):
            data[k] = None
    if data["current_price"] is None:
        data["change_rate"] = None
    # 검증이 필요한 티커인데 조회에 실패했다면 티커를 믿을 수 없으므로 숨김
    unverified = res.get("expect_name") and data["current_price"] is None
    return {
        "company_name": name if unverified else res["display_name"],
        "ticker": None if unverified else res["code"],
        "market": None if unverified else res["market"],
        "price_text": format_price(data["current_price"], res["market"]),
        "change_text": format_change(data["change_rate"]),
        **data
    }

def format_price(price, market):
    if price is None:
        return "조회 불가"
    return f"${price:,.2f}" if market == "US" else f"{int(round(price)):,}원"

def format_change(rate):
    if rate is None:
        return "조회 불가"
    return f"{'+' if rate > 0 else ''}{rate:.2f}%"

async def enrich_categories_with_price(categories: list) -> list:
    """모든 종목의 주가를 동시에(병렬로) 조회해 각 종목 dict에 붙입니다.
    주가 조회는 동기 라이브러리(requests, yfinance)라서 스레드로 돌려
    FastAPI 서버의 다른 요청이 막히지 않게 합니다."""
    stocks = [s for cat in categories for s in cat.get("stocks", [])]
    names = [s.get("company_name") or s.get("name") or "" for s in stocks]
    results = await asyncio.gather(
        *(asyncio.to_thread(get_stock_price, n) for n in names),
        return_exceptions=True,
    )
    for stock, res in zip(stocks, results):
        if isinstance(res, Exception):
            print(f"⚠️ 주가 조회 실패: {stock.get('company_name')} ({res})")
            continue
        stock.update(res)
    return categories

# ──────────────────────────────────────────────────────────────
# 종목 상세 화면용: 차트 시계열 + 핵심 지표
# ──────────────────────────────────────────────────────────────
import datetime as dt

KST = dt.timezone(dt.timedelta(hours=9))
VALID_PERIODS = ("1d", "5d", "1m", "6m", "ytd", "1y")

# 기간별 yfinance 설정: (period, interval)
_YF_PERIOD = {
    "1d": ("5d", "5m"),      # 장이 쉬는 날에도 마지막 거래일을 보여주려고 5일치를 받아 마지막 날만 사용
    "5d": ("5d", "30m"),
    "1m": ("1mo", "1d"),
    "6m": ("6mo", "1d"),
    "ytd": ("ytd", "1d"),
    "1y": ("1y", "1d"),
}

# pykrx는 import 시 "KRX 로그인 실패" 경고를 출력해서 조용히 불러옵니다.
# (일봉 OHLCV는 로그인 없이도 조회됨)
# ⚠️ redirect_stdout은 프로세스 전체에 영향을 주므로, 여러 스레드에서 동시에 하면
#    sys.stdout이 복구되지 않는 문제가 생깁니다 → 모듈 로드 시 메인 스레드에서 1번만 수행.
import contextlib, io
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        from pykrx import stock as _pykrx_stock
except Exception as _e:   # pykrx가 없거나 실패해도 yfinance로 대체
    _pykrx_stock = None

def _pykrx():
    if _pykrx_stock is None:
        raise RuntimeError("pykrx를 사용할 수 없습니다.")
    return _pykrx_stock

def _f(v):
    """numpy/pandas 숫자를 순수 float로. NaN·무한대·None은 None."""
    try:
        v = float(v)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

_kr_symbol_cache = {}
def kr_yf_symbol(code: str):
    """국내 종목코드 → yfinance 심볼(.KS/.KQ). 잘못된 접미사도 오래된 데이터를 줄 때가 있어
    두 개를 다 조회한 뒤 데이터가 더 많은(=실제 상장 시장) 쪽을 고릅니다."""
    if code in _kr_symbol_cache:
        return _kr_symbol_cache[code]
    best = (None, -1)
    for suffix in (".KS", ".KQ"):
        try:
            n = len(yf.Ticker(code + suffix).history(period="1mo")["Close"].dropna())
        except Exception:
            n = 0
        if n > best[1]:
            best = (code + suffix, n)
    symbol = best[0] if best[1] > 0 else None
    _kr_symbol_cache[code] = symbol
    return symbol

def resolve_detail_target(ticker: str, name: str):
    """상세 화면 대상 종목을 확정합니다. 카드에서 넘어온 티커를 우선 사용."""
    ticker = (ticker or "").strip().upper()
    name = (name or "").strip()
    if re.fullmatch(r"\d{6}", ticker):
        code, market = ticker, "KR"
    elif re.fullmatch(r"[A-Z][A-Z.\-]{0,6}", ticker):
        code, market = ticker, "US"
    else:
        res = resolve_stock(name)
        code, market = res["code"], res["market"]
    if not code:
        return None

    # 한국어 이름
    if market == "KR":
        ko = next((i["Name"] for i in get_krx_listing() if i["Code"] == code), None) or re.sub(r"\(.*\)", "", name).strip() or code
    else:
        entry = next((v for v in TICKER_MAP.values() if v["ticker"] == code), None)
        ko = entry["name"] if entry else (re.sub(r"\(.*\)", "", name).strip() or code)

    # 영어 이름 (yfinance 메타데이터)
    yf_symbol = code if market == "US" else kr_yf_symbol(code)
    en = None
    if yf_symbol:
        try:
            t = yf.Ticker(yf_symbol)
            t.history(period="5d")
            meta = t.history_metadata or {}
            en = meta.get("longName") or meta.get("shortName")
        except Exception:
            pass
    if en and en.strip().lower() == ko.strip().lower():
        en = None
    return {
        "code": code, "market": market, "yf_symbol": yf_symbol,
        "ko_name": ko, "en_name": en,
        "display_name": f"{ko}({en})" if en else ko,
    }

def _yf_series(symbol: str, period: str):
    yf_period, interval = _YF_PERIOD[period]
    tk = yf.Ticker(symbol)
    df = tk.history(period=yf_period, interval=interval)
    df = df[df["Close"].notna()]
    if df.empty:
        return []
    if period == "1d":   # 마지막 거래일만
        last_day = df.index[-1].date()
        df = df[[d.date() == last_day for d in df.index]]
    intraday = interval.endswith("m")
    fmt = "%Y-%m-%d %H:%M" if intraday else "%Y-%m-%d"
    series = [{"time": idx.strftime(fmt), "price": _f(row["Close"])} for idx, row in df.iterrows()]
    # 일봉은 최근 거래일 행이 비어 올 때가 있어, 최근 체결가로 마지막 점을 채움
    if not intraday:
        meta = tk.history_metadata or {}
        live, live_time = _f(meta.get("regularMarketPrice")), meta.get("regularMarketTime")
        if live is not None and live_time is not None:
            live_day = pd.Timestamp(live_time).strftime("%Y-%m-%d")
            if live_day > series[-1]["time"]:
                series.append({"time": live_day, "price": live})
    return series

def _pykrx_daily(code: str, days: int = None, start: dt.date = None):
    today = dt.datetime.now(KST).date()
    start = start or (today - dt.timedelta(days=days))
    df = _pykrx().get_market_ohlcv(start.strftime("%Y%m%d"), today.strftime("%Y%m%d"), code)
    if df is None or df.empty:
        return None
    df = df.rename(columns={"시가": "Open", "고가": "High", "저가": "Low", "종가": "Close"})
    return df[df["Close"] > 0]

def get_price_series(target: dict, period: str) -> dict:
    """기간별 가격 시계열. 분봉(1d·5d)은 yfinance, 국내 일봉은 pykrx 우선."""
    series = []
    intraday = period in ("1d", "5d")
    try:
        if target["market"] == "KR" and not intraday:
            today = dt.datetime.now(KST).date()
            start = {"1m": today - dt.timedelta(days=31), "6m": today - dt.timedelta(days=183),
                     "ytd": dt.date(today.year, 1, 1), "1y": today - dt.timedelta(days=365)}[period]
            try:
                df = _pykrx_daily(target["code"], start=start)
                if df is not None:
                    series = [{"time": idx.strftime("%Y-%m-%d"), "price": _f(r["Close"])} for idx, r in df.iterrows()]
            except Exception as e:
                print(f"⚠️ pykrx 시세 실패({target['code']}): {e}")
        if not series and target["yf_symbol"]:
            series = _yf_series(target["yf_symbol"], period)
    except Exception as e:
        print(f"⚠️ 차트 데이터 조회 실패({target['code']}, {period}): {e}")
    series = [p for p in series if p["price"] is not None]
    return {"series": series, "intraday": intraday}

def _format_market_cap(cap, market):
    if cap is None:
        return None
    if market == "US":
        for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6)):
            if cap >= div:
                return f"${cap/div:,.2f}{unit}"
        return f"${cap:,.0f}"
    jo, eok = int(cap // 1e12), int((cap % 1e12) // 1e8)
    if jo:
        return f"{jo:,}조 {eok:,}억원" if eok else f"{jo:,}조원"
    return f"{eok:,}억원"

def get_quote_and_stats(target: dict) -> dict:
    """현재가/등락률 + 시가·고가·저가·전일종가·52주 최고/최저·시가총액"""
    q = fetch_price(target["code"], target["market"])
    price, rate = _f(q.get("current_price")), _f(q.get("change_rate"))
    if price is None:
        rate = None

    stats = {k: None for k in ("open", "high", "low", "prev_close", "week52_high", "week52_low", "market_cap")}
    stats["market_cap_text"] = None

    # 1년 일봉에서 당일 OHLC와 52주 범위 계산
    df = None
    try:
        if target["market"] == "KR":
            try:
                df = _pykrx_daily(target["code"], days=365)
            except Exception as e:
                print(f"⚠️ pykrx 지표 실패({target['code']}): {e}")
        if (df is None or df.empty) and target["yf_symbol"]:
            df = yf.Ticker(target["yf_symbol"]).history(period="1y")
            df = df[df["Close"].notna()]
    except Exception as e:
        print(f"⚠️ 지표 조회 실패({target['code']}): {e}")

    if df is not None and not df.empty:
        last = df.iloc[-1]
        stats.update(open=_f(last["Open"]), high=_f(last["High"]), low=_f(last["Low"]),
                     week52_high=_f(df["High"].max()), week52_low=_f(df["Low"].min()))
        if len(df) >= 2:
            stats["prev_close"] = _f(df["Close"].iloc[-2])

    # 당일 시가·고가·저가·전일종가는 실시간 소스로 덮어씀 (일봉은 최근 행이 늦게 반영될 때가 있음)
    if target["market"] == "KR":
        nq = naver_quote(target["code"])
        if nq:
            for k in ("open", "high", "low", "prev_close"):
                if nq.get(k):
                    stats[k] = nq[k]
    elif target["yf_symbol"]:
        try:
            intra = yf.Ticker(target["yf_symbol"]).history(period="5d", interval="5m")
            intra = intra[intra["Close"].notna()]
            if not intra.empty:
                day = intra.index[-1].date()
                intra = intra[[d.date() == day for d in intra.index]]
                stats.update(open=_f(intra["Open"].iloc[0]), high=_f(intra["High"].max()), low=_f(intra["Low"].min()))
        except Exception:
            pass
        if price is not None and rate is not None:
            # fetch_price가 계산한 등락률과 같은 기준의 전일 종가
            stats["prev_close"] = round(price / (1 + rate / 100), 2)

    # 52주 범위가 오늘 가격을 포함하도록 보정
    for p in (price, stats["high"], stats["low"]):
        if p is not None:
            if stats["week52_high"] is None or p > stats["week52_high"]:
                stats["week52_high"] = p
            if stats["week52_low"] is None or p < stats["week52_low"]:
                stats["week52_low"] = p
    if price is None and df is not None and not df.empty:
        price = _f(df["Close"].iloc[-1])
        if stats["prev_close"]:
            rate = round((price - stats["prev_close"]) / stats["prev_close"] * 100, 2)

    if target["yf_symbol"]:
        try:
            stats["market_cap"] = _f(yf.Ticker(target["yf_symbol"]).fast_info.market_cap)
        except Exception:
            pass
    stats["market_cap_text"] = _format_market_cap(stats["market_cap"], target["market"])

    return {
        "quote": {
            "current_price": price, "change_rate": rate,
            "price_text": format_price(price, target["market"]),
            "change_text": format_change(rate),
            "currency": "USD" if target["market"] == "US" else "KRW",
        },
        "stats": stats,
    }

# ──────────────────────────────────────────────────────────────
# 메인 대시보드: 실시간 환율 + 증시 섹터 히트맵
# ──────────────────────────────────────────────────────────────
from concurrent.futures import ThreadPoolExecutor

def yf_price_prev(symbol: str):
    """yfinance 심볼의 (현재가, 전일 종가). 일봉 최근 행이 비어 오는 경우가 있어
    현재가는 메타데이터의 최근 체결가를, 전일 종가는 그 체결일 이전의 마지막 종가를 씁니다."""
    tk = yf.Ticker(symbol)
    closes = tk.history(period="1mo")["Close"].dropna()
    meta = tk.history_metadata or {}
    live, live_time = _f(meta.get("regularMarketPrice")), meta.get("regularMarketTime")
    if live is not None and live_time is not None and len(closes):
        live_day = pd.Timestamp(live_time).date()
        before = closes[[d.date() < live_day for d in closes.index]]
        if len(before):
            return live, _f(before.iloc[-1])
    if len(closes) >= 2:
        return _f(closes.iloc[-1]), _f(closes.iloc[-2])
    return (live, None)

# (키, 표시 이름, yfinance 심볼, 배수) — 엔화는 100엔 기준으로 표시
FX_ITEMS = [
    ("USD", "미국 USD", "KRW=X", 1),
    ("JPY", "일본 JPY", "JPYKRW=X", 100),
    ("EUR", "유럽 EUR", "EURKRW=X", 1),
    ("DXY", "달러인덱스", "DX-Y.NYB", 1),
    ("CNY", "중국 CNY", "CNYKRW=X", 1),
    ("GBP", "영국 GBP", "GBPKRW=X", 1),
]

# 직접 심볼의 과거 데이터가 부족할 때 쓰는 교차 환율: 원/위안 = (원/달러) ÷ (위안/달러)
FX_CROSS = {"CNY": ("KRW=X", "CNY=X")}

def _fx_item(item):
    key, name, symbol, mult = item
    try:
        price, prev = yf_price_prev(symbol)
        if prev is None and key in FX_CROSS:
            (a_now, a_prev), (b_now, b_prev) = (yf_price_prev(s) for s in FX_CROSS[key])
            if a_now and b_now and a_prev and b_prev:
                price, prev = a_now / b_now, a_prev / b_prev
    except Exception as e:
        print(f"⚠️ 환율 조회 실패({symbol}): {e}")
        price, prev = None, None
    price = price * mult if price is not None else None
    prev = prev * mult if prev is not None else None
    change = round(price - prev, 2) + 0.0 if price is not None and prev else None   # + 0.0: -0.0 → 0.0
    rate = round((price - prev) / prev * 100, 2) + 0.0 if change is not None else None
    return {
        "key": key, "name": name, "symbol": symbol,
        "unit": "100엔" if key == "JPY" else ("지수" if key == "DXY" else "원"),
        "price": round(price, 2) if price is not None else None,
        "change": change, "change_rate": rate,
    }

def get_exchange_rates() -> list:
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(_fx_item, FX_ITEMS))


# ── 국내: 네이버 업종 시세 (등락률·종목 수는 네이버 업종 집계, 비중은 업종 내 시가총액 합) ──
NAVER_M = "https://m.stock.naver.com/api/stocks/industry"
DOMESTIC_SECTORS = [
    "반도체와반도체장비", "전기제품", "자동차", "제약", "생물공학",
    "조선", "은행", "화학", "복합기업", "양방향미디어와서비스",
]

def _naver_json(url: str):
    return requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8).json()

NAVER_PAGE_SIZE = 100   # 네이버 API의 페이지 크기 상한 (초과하면 400 오류)

def _industry_market_cap(no: int) -> float | None:
    """업종에 속한 모든 종목의 시가총액 합 (억원). 100개씩 페이지를 넘기며 합산"""
    try:
        total, page = 0.0, 1
        while True:
            data = _naver_json(f"{NAVER_M}/{no}?page={page}&pageSize={NAVER_PAGE_SIZE}")
            stocks = data.get("stocks", [])
            total += sum(_num(s.get("marketValue")) or 0 for s in stocks)
            if len(stocks) < NAVER_PAGE_SIZE or page * NAVER_PAGE_SIZE >= int(data.get("totalCount") or 0):
                break
            page += 1
        return total or None
    except Exception as e:
        print(f"⚠️ 업종 시가총액 조회 실패({no}): {e}")
        return None

def _domestic_updown() -> tuple:
    """코스피+코스닥 전체의 (상승, 보합, 하락) 종목 수. 상한가는 상승, 하한가는 하락에 포함.
    (업종별 집계를 더하면 여러 업종에 걸친 종목이 중복돼 실제보다 커짐)"""
    adv = unch = dec = 0
    for index in ("KOSPI", "KOSDAQ"):
        info = _naver_json(f"https://m.stock.naver.com/api/index/{index}/integration").get("upDownStockInfo") or {}
        n = lambda k: int(_num(info.get(k)) or 0)
        adv += n("riseCount") + n("upperCount")
        unch += n("steadyCount")
        dec += n("fallCount") + n("lowerCount")
    return adv, unch, dec

def get_domestic_heatmap() -> dict:
    groups = _naver_json(f"{NAVER_M}?page=1&pageSize={NAVER_PAGE_SIZE}").get("groups", [])
    advancing, unchanged, declining = _domestic_updown()

    by_name = {g["name"]: g for g in groups}
    picked = [by_name[n] for n in DOMESTIC_SECTORS if n in by_name]
    with ThreadPoolExecutor(max_workers=8) as pool:
        caps = list(pool.map(lambda g: _industry_market_cap(g["no"]), picked))

    total_cap = sum(c for c in caps if c) or None
    sectors = []
    for g, cap in zip(picked, caps):
        sectors.append({
            "name": g["name"],
            "change_rate": _f(_num(g.get("changeRate"))),
            "market_cap": cap,
            "market_cap_text": _format_market_cap(cap * 1e8, "KR") if cap else None,
            "weight": round(cap / total_cap * 100, 2) if cap and total_cap else None,
            "advancing": int(g.get("riseCount") or 0),
            "unchanged": int(g.get("steadyCount") or 0),
            "declining": int(g.get("fallCount") or 0),
            "stock_count": int(g.get("totalCount") or 0),
        })
    sectors.sort(key=lambda s: s["weight"] or 0, reverse=True)
    return {"sectors": sectors, "advancing": advancing, "unchanged": unchanged, "declining": declining,
            "count_scope": "코스피·코스닥 전체"}


# ── 미국: 섹터별 대표 종목의 시가총액 가중 등락률 ──
US_SECTORS = {
    "기술": ["AAPL", "MSFT", "ORCL", "CRM", "ADBE"],
    "반도체": ["NVDA", "AVGO", "AMD", "QCOM", "MU", "INTC"],
    "커뮤니케이션": ["GOOGL", "META", "NFLX", "DIS", "T"],
    "임의소비재": ["AMZN", "TSLA", "HD", "MCD", "NKE"],
    "헬스케어": ["LLY", "UNH", "JNJ", "ABBV", "MRK"],
    "금융": ["BRK-B", "JPM", "V", "MA", "BAC"],
    "산업재": ["GE", "CAT", "RTX", "HON", "UNP"],
    "에너지": ["XOM", "CVX", "COP", "SLB"],
    "필수소비재": ["WMT", "PG", "KO", "PEP", "COST"],
    "유틸리티": ["NEE", "SO", "DUK"],
}
_us_cap_cache = {"at": 0.0, "caps": {}}   # 시가총액은 하루에 한 번만 갱신
FLAT_BAND = 0.1   # |등락률| < 0.1% 는 보합으로 집계

def _us_caps(tickers: list) -> dict:
    if time.time() - _us_cap_cache["at"] < 86400 and all(t in _us_cap_cache["caps"] for t in tickers):
        return _us_cap_cache["caps"]
    def cap(t):
        try:
            return t, _f(yf.Ticker(t).fast_info.market_cap)
        except Exception:
            return t, None
    with ThreadPoolExecutor(max_workers=10) as pool:
        caps = dict(pool.map(cap, tickers))
    _us_cap_cache.update(at=time.time(), caps=caps)
    return caps

def get_us_heatmap() -> dict:
    tickers = [t for ts in US_SECTORS.values() for t in ts]
    caps = _us_caps(tickers)
    with ThreadPoolExecutor(max_workers=10) as pool:
        quotes = dict(zip(tickers, pool.map(lambda t: fetch_price(t, "US"), tickers)))

    advancing = unchanged = declining = 0
    sectors = []
    for name, ts in US_SECTORS.items():
        num = den = 0.0
        adv = unch = dec = 0
        for t in ts:
            rate = _f(quotes[t].get("change_rate"))
            if rate is None:
                continue
            if rate >= FLAT_BAND:
                adv += 1
            elif rate <= -FLAT_BAND:
                dec += 1
            else:
                unch += 1
            w = caps.get(t) or 0
            num += rate * w
            den += w
        advancing, unchanged, declining = advancing + adv, unchanged + unch, declining + dec
        sector_cap = sum(caps.get(t) or 0 for t in ts) or None
        sectors.append({
            "name": name,
            "change_rate": round(num / den, 2) if den else None,
            "market_cap": sector_cap,
            "market_cap_text": _format_market_cap(sector_cap, "US") if sector_cap else None,
            "advancing": adv, "unchanged": unch, "declining": dec,
            "stock_count": len(ts), "tickers": ts,
        })
    total_cap = sum(s["market_cap"] or 0 for s in sectors) or None
    for s in sectors:
        s["weight"] = round(s["market_cap"] / total_cap * 100, 2) if s["market_cap"] and total_cap else None
    sectors.sort(key=lambda s: s["weight"] or 0, reverse=True)
    return {"sectors": sectors, "advancing": advancing, "unchanged": unchanged, "declining": declining,
            "count_scope": f"대표 종목 {len(tickers)}개"}


# ──────────────────────────────────────────────────────────────
# 차트 신호 (trader-scanner 규칙, chart_signals.py)
# ──────────────────────────────────────────────────────────────
from zoneinfo import ZoneInfo
from chart_signals import find_signals

# 장 마감 시각: 이 시각 전에는 오늘 일봉이 아직 완성되지 않았으므로 판정에서 뺌
_SESSION_CLOSE = {"KR": (ZoneInfo("Asia/Seoul"), dt.time(15, 30)),
                  "US": (ZoneInfo("America/New_York"), dt.time(16, 0))}

def _complete_daily_closes(code: str, market: str):
    """완성된 일봉 종가 [(date, close)] 오래된 순"""
    tz, close_at = _SESSION_CLOSE[market]
    now = dt.datetime.now(tz)
    rows = []
    if market == "KR":
        try:
            df = _pykrx_daily(code, days=120)
            if df is not None:
                rows = [(idx.date(), _f(c)) for idx, c in df["Close"].items()]
        except Exception as e:
            print(f"⚠️ pykrx 일봉 실패({code}): {e}")
        if not rows:
            sym = kr_yf_symbol(code)
            if sym:
                hist = yf.Ticker(sym).history(period="6mo")["Close"].dropna()
                rows = [(idx.date(), _f(c)) for idx, c in hist.items()]
    else:
        hist = yf.Ticker(code).history(period="6mo")["Close"].dropna()
        rows = [(idx.tz_convert(tz).date() if idx.tzinfo else idx.date(), _f(c)) for idx, c in hist.items()]
    rows = [(d, c) for d, c in rows if c is not None and d <= now.date()]
    if rows and rows[-1][0] == now.date() and now.time() < close_at:
        rows = rows[:-1]   # 장중인 오늘 봉 제외
    return rows

def get_chart_signals(code: str, market: str) -> dict:
    if not code or market not in _SESSION_CLOSE:
        return {"available": False, "reason": "종목 정보를 확인할 수 없어요.", "signals": []}
    try:
        rows = _complete_daily_closes(code, market)
    except Exception as e:
        print(f"⚠️ 차트 신호 계산 실패({code}): {e}")
        return {"available": False, "reason": "일봉 데이터를 불러오지 못했어요.", "signals": []}
    return find_signals([c for _, c in rows], rows[-1][0].isoformat() if rows else None)


# ──────────────────────────────────────────────────────────────
# AI 추천용 '실제 종목 후보' (가짜 종목을 지어내지 않도록 AI에게 고를 목록을 줌)
# ──────────────────────────────────────────────────────────────
NAVER_THEME = "https://m.stock.naver.com/api/stocks/theme"
NAVER_NAME_TO_CODE = {}            # 네이버 종목명(공백 제거) → 종목코드 (resolve_stock에서 KRX 이름이 안 맞을 때 사용)
NAVER_NAME_TO_PRICE = {}           # 네이버 종목명 → 현재가(원). 가격대에 맞는 후보만 AI에게 주기 위함
_theme_list_cache = {"at": 0.0, "groups": []}
_theme_stock_cache = {}            # no → (at, stocks)
THEME_LIST_TTL = 24 * 3600
THEME_STOCK_TTL = 3600


def get_naver_themes() -> list:
    """네이버 증권 테마 전체 목록 [{no, name, count}] (하루 캐시)"""
    if time.time() - _theme_list_cache["at"] < THEME_LIST_TTL and _theme_list_cache["groups"]:
        return _theme_list_cache["groups"]
    groups, page = [], 1
    while page <= 5:
        data = _naver_json(f"{NAVER_THEME}?page={page}&pageSize={NAVER_PAGE_SIZE}")
        batch = data.get("groups", [])
        groups += [{"no": g["no"], "name": g["name"], "count": g.get("totalCount")} for g in batch]
        if len(batch) < NAVER_PAGE_SIZE:
            break
        page += 1
    _theme_list_cache.update(at=time.time(), groups=groups)
    return groups


def theme_stocks(no: int, limit: int = 15) -> list:
    """테마에 속한 실제 상장 종목 중 시가총액 상위 `limit`개의 종목명 (1시간 캐시)"""
    hit = _theme_stock_cache.get(no)
    if hit and time.time() - hit[0] < THEME_STOCK_TTL:
        return hit[1][:limit]
    data = _naver_json(f"{NAVER_THEME}/{no}?page=1&pageSize={NAVER_PAGE_SIZE}")
    stocks = sorted(data.get("stocks", []), key=lambda s: _num(s.get("marketValue")) or 0, reverse=True)
    names = [s["stockName"] for s in stocks if s.get("stockName")]
    # 네이버 표기와 KRX 정식 명칭이 다른 종목이 있어서(예: 'LS ELECTRIC' ↔ '엘에스일렉트릭') 코드를 기억해 둠
    for s in stocks:
        if s.get("stockName") and s.get("itemCode"):
            NAVER_NAME_TO_CODE[s["stockName"].replace(" ", "")] = s["itemCode"]
        if s.get("stockName") and _num(s.get("closePrice")):
            NAVER_NAME_TO_PRICE[s["stockName"]] = _num(s.get("closePrice"))   # 가격대 필터용 현재가
    _theme_stock_cache[no] = (time.time(), names)
    return names[:limit]


def krx_names_in_text(texts: list, listing: list = None, min_len: int = 3) -> list:
    """뉴스 제목들에 그대로 등장하는 KRX 상장 종목명 (등장 순서대로, 중복 제거).
    2글자 이름(예: '대상')은 일반 단어와 헷갈려서 제외"""
    listing = listing if listing is not None else get_krx_listing()
    joined = "\n".join(texts)
    found = []
    for item in listing:
        name = item["Name"]
        if len(name) >= min_len and name in joined:
            found.append((joined.index(name), name))
    seen, out = set(), []
    for _, name in sorted(found):
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out


if __name__ == "__main__":
    for t in ["005930", "054000", "NVIDIA", "Apple", "Microsoft"]:
        print(f"TEST {t}: {get_stock_price(t)}")