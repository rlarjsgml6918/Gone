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
            try:
                url = f"https://polling.finance.naver.com/api/realtime/domestic/stock/{code}"
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5).json()
                if "data" in r and r["data"].get("stockList"):
                    s = r["data"]["stockList"][0]
                    price = float(s["curPrice"])
                    rate = float(s["fluctuationRate"])
                    return {"current_price": price, "change_rate": rate}
            except: pass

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
        "price_text": f"${data['current_price']:,.2f}" if res["market"]=="US" and data['current_price'] else (f"{int(data['current_price']):,}원" if data['current_price'] else "조회 불가"),
        "change_text": f"{'+' if data['change_rate'] and data['change_rate']>0 else ''}{data['change_rate']:.2f}%" if data['change_rate'] is not None else "조회 불가",
        **data
    }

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

if __name__ == "__main__":
    for t in ["005930", "054000", "NVIDIA", "Apple", "Microsoft"]:
        print(f"TEST {t}: {get_stock_price(t)}")