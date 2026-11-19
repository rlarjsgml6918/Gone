# stock_price.py
import json
import os
import re
import warnings
from functools import lru_cache
from typing import Optional, Dict, Any, List

import yfinance as yf
import pandas as pd
import requests
from bs4 import BeautifulSoup

# 경고 숨김
warnings.filterwarnings("ignore", category=UserWarning, module="bs4")

# 캐시/매핑 데이터
CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
KRX_LISTING_CACHE_FILE = os.path.join(CACHE_DIR, "krx_listing_v6.json")
KRX_LISTING_CACHE_TTL = 86400

os.makedirs(CACHE_DIR, exist_ok=True)

# 영문 티커 매핑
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
}

def get_krx_listing() -> list:
    if os.path.exists(KRX_LISTING_CACHE_FILE):
        try:
            with open(KRX_LISTING_CACHE_FILE, "r", encoding="utf-8") as f:
                cache_data = json.load(f)
            if time.time() - cache_data.get("timestamp", 0) < KRX_LISTING_CACHE_TTL:
                return cache_data.get("data", [])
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

def resolve_stock(name_or_ticker: str) -> Dict[str, Any]:
    """종목명/코드를 입력받아 정규화된 정보(code, market, display_name) 반환"""
    clean = re.sub(r'\([^)]*\)|\[[^\]]*\]', '', name_or_ticker).strip()

    # 1. 미국 티커 직접 매칭
    upper = clean.upper()
    if upper in TICKER_MAP:
        return {"code": TICKER_MAP[upper]["ticker"], "market": "US", "display_name": f"{TICKER_MAP[upper]['name']}({TICKER_MAP[upper]['ticker']})"}
    if re.match(r'^[A-Z]{1,5}$', upper):
        return {"code": upper, "market": "US", "display_name": f"{upper}({upper})"}

    # 2. 국내 종목 매칭
    listing = get_krx_listing()
    # 코드 매칭
    if re.match(r'^\d{6}$', clean):
        for item in listing:
            if item["Code"] == clean:
                return {"code": clean, "market": "KR", "display_name": item["Name"]}
    # 이름 매칭
    for item in listing:
        if item["Name"] == clean or item["Name"].replace(" ", "") == clean.replace(" ", ""):
            return {"code": item["Code"], "market": "KR", "display_name": item["Name"]}

    return {"code": None, "market": None, "display_name": name_or_ticker}

def fetch_price_by_ticker(code: str, market: str) -> Dict[str, Any]:
    """코드를 기반으로 시세 조회"""
    res = {"current_price": None, "change_rate": None}
    if not code: return res

    if market == "US":
        try:
            s = yf.Ticker(code)
            hist = s.history(period="2d")
            if len(hist) >= 2:
                res["current_price"] = float(hist['Close'].iloc[-1])
                prev = float(hist['Close'].iloc[-2])
                res["change_rate"] = round(((res["current_price"] - prev) / prev) * 100, 2)
        except Exception as e: print(f"DEBUG: US 조회실패 {code}: {e}")
    else: # KR
        # 네이버 시세 API
        try:
            url = f"https://polling.finance.naver.com/api/realtime/domestic/stock/{code}"
            r = requests.get(url, timeout=5).json()
            if "data" in r and r["data"].get("stockList"):
                s = r["data"]["stockList"][0]
                res["current_price"] = float(s["curPrice"])
                res["change_rate"] = float(s["fluctuationRate"])
                return res
        except: pass
        # yfinance fallback
        try:
            for s in [".KS", ".KQ"]:
                hist = yf.Ticker(code + s).history(period="2d")
                if len(hist) >= 2:
                    res["current_price"] = float(hist['Close'].iloc[-1])
                    prev = float(hist['Close'].iloc[-2])
                    res["change_rate"] = round(((res["current_price"] - prev) / prev) * 100, 2)
                    return res
        except: pass
    return res

def get_stock_price(name: str) -> Dict[str, Any]:
    resolved = resolve_stock(name)
    if not resolved["code"]:
        return {"company_name": name, "price_text": "조회 불가", "change_text": "조회 불가", "current_price": None, "change_rate": None}

    data = fetch_price_by_ticker(resolved["code"], resolved["market"])

    # 포맷팅
    price = data.get("current_price")
    rate = data.get("change_rate")

    return {
        "company_name": resolved["display_name"],
        "ticker": resolved["code"],
        "price_text": f"${price:,.2f}" if resolved["market"]=="US" else (f"{int(price):,}원" if price else "조회 불가"),
        "change_text": f"{'+' if rate>0 else ''}{rate:.2f}%" if rate is not None else "조회 불가",
        "current_price": price,
        "change_rate": rate
    }

def enrich_categories_with_price(categories: list) -> list:
    for cat in categories:
        for stock in cat.get("stocks", []):
            name = stock.get("company_name") or stock.get("name")
            stock.update(get_stock_price(name))
    return categories

if __name__ == "__main__":
    for t in ["005930", "삼성전자", "054000", "NVIDIA", "AAPL", "Apple"]:
        print(f"TEST {t}: {get_stock_price(t)}")