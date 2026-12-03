"""종목 검색(자동완성): 글자를 치면 국내·미국 종목 후보를 돌려줌.

1순위: 네이버 증권 자동완성 (한글 이름·영문 이름·티커·종목 코드 모두 검색됨, 0.05~0.1초)
2순위: 네이버가 막히거나 바뀌었을 때 우리가 가진 국내 상장 목록과 미국 대표 종목 목록에서 직접 찾음
한국(KOR)·미국(USA) 종목만 돌려준다 (앱이 그 두 시장만 지원). 일본·홍콩 종목은 걸러냄.
"""
import re

import requests

AC_URL = "https://ac.stock.naver.com/ac"
HEADERS = {"User-Agent": "Mozilla/5.0"}
NATION_TO_MARKET = {"KOR": "KR", "USA": "US"}
EXCHANGE_KO = {"KOSPI": "코스피", "KOSDAQ": "코스닥", "NASDAQ": "나스닥", "NYSE": "뉴욕", "AMEX": "아멕스"}
QUERY_MAX = 30


def clean_query(q) -> str:
    """검색어 정리: 앞뒤 공백 제거, 연속 공백 하나로, 최대 길이 제한"""
    return re.sub(r"\s+", " ", q or "").strip()[:QUERY_MAX]


def norm_ticker(code: str, market: str) -> str:
    """네이버 표기를 우리 앱 표기로: 미국 'BRK B' → 'BRK.B' (국내 코드는 그대로)"""
    code = (code or "").strip().upper()
    return code.replace(" ", ".") if market == "US" else code


def parse_ac(data, limit: int = 8) -> list:
    """네이버 자동완성 응답 → [{ticker, name, market, exchange, kind}] (한국·미국만, 중복 제거)"""
    items = (data or {}).get("items") if isinstance(data, dict) else None
    out, seen = [], set()
    for it in items or []:
        if not isinstance(it, dict):
            continue
        market = NATION_TO_MARKET.get(it.get("nationCode"))
        code, name = it.get("code"), it.get("name")
        if not market or not code or not name:
            continue
        ticker = norm_ticker(code, market)
        if ticker in seen:
            continue
        seen.add(ticker)
        out.append({"ticker": ticker, "name": name.strip(), "market": market,
                    "exchange": EXCHANGE_KO.get(it.get("typeCode"), it.get("typeName") or it.get("typeCode") or ""),
                    "kind": it.get("category") or "stock"})
        if len(out) == limit:
            break
    return out


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


def rank_local(q: str, rows: list, limit: int = 8) -> list:
    """우리 목록에서 찾기: 이름·코드가 정확히 같으면 1순위, 앞부분이 같으면 2순위, 포함하면 3순위"""
    nq = _squash(q)
    if not nq:
        return []
    scored = []
    for r in rows:
        name, code = _squash(r["name"]), r["ticker"].lower()
        if nq in (name, code):
            score = 0
        elif name.startswith(nq) or code.startswith(nq):
            score = 1
        elif nq in name:
            score = 2
        else:
            continue
        scored.append((score, len(name), r))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [r for _, _, r in scored[:limit]]


def local_search(q: str, limit: int = 8) -> list:
    """네이버를 못 쓸 때의 대체 검색 (국내 상장 전체 + 앱에 등록된 미국 대표 종목)"""
    from stock_price import TICKER_MAP, get_krx_listing
    rows = [{"ticker": i["Code"], "name": i["Name"], "market": "KR", "exchange": "", "kind": "stock"} for i in get_krx_listing()]
    rows += [{"ticker": v["ticker"], "name": v["name"], "market": "US", "exchange": "", "kind": "stock"} for v in TICKER_MAP.values()]
    return rank_local(q, rows, limit)


def search_stocks(q: str, limit: int = 8) -> list:
    q = clean_query(q)
    if not q:
        return []
    try:
        r = requests.get(AC_URL, params={"q": q, "target": "stock"}, headers=HEADERS, timeout=5)
        r.raise_for_status()
        found = parse_ac(r.json(), limit)
        if found:
            return found
    except Exception as e:
        print(f"⚠️ 네이버 자동완성 실패, 내 목록으로 대체: {e}")
    return local_search(q, limit)
