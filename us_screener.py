"""주식 카테고리 · 미국 주식: 야후 파이낸스 조건 검색(카테고리마다 한 번)으로 나스닥·뉴욕 상장 종목을 고름.

국내 카테고리(screener.py)는 네이버의 3년 결산 실적을 종목마다 모으지만, 미국은 그런 자료를 한꺼번에 받을 수 없어서
ROE·이익률·부채·1년 성장률 같은 조건은 야후 쪽에서 걸러 받고, 받은 값(PER·PBR·배당 등)으로 한 번 더 확인함.
그래서 국내와 쓸 수 있는 카테고리·기준이 조금 다름 (기준 숫자도 미국 시장에 맞춤).
"""
from market_rank import fmt_krw
from us_names_ko import korean_name

US_FETCH = 250                       # 카테고리마다 받는 최대 종목 수 (야후 한 번 요청의 최대)
US_TTL = 3600


def _ok(v, lo=None, hi=None):
    return v is not None and (lo is None or v >= lo) and (hi is None or v <= hi)


def us_item(q: dict, fx: float) -> dict | None:
    """야후 조건 검색 결과 한 줄 → 화면용 항목 (가격은 달러, 시총은 원으로 환산). 일반 주식이 아니거나 가격이 없으면 None"""
    sym, price = q.get("symbol"), q.get("regularMarketPrice")
    if not sym or not price or q.get("quoteType") not in (None, "EQUITY"):
        return None
    cap_usd = q.get("marketCap") or 0
    pe, pb, dy = q.get("trailingPE"), q.get("priceToBook"), q.get("dividendYield")
    eps, feps = q.get("epsTrailingTwelveMonths"), q.get("epsForward")
    high = q.get("fiftyTwoWeekHigh")
    return {
        "ticker": sym, "name": korean_name(sym, q.get("shortName") or q.get("longName") or sym),
        "exchange": "NASDAQ" if q.get("exchange") == "NMS" else "NYSE", "market": "US",
        "price": float(price), "price_krw": price * fx, "price_text": f"${price:,.2f}",
        "change_rate": q.get("regularMarketChangePercent"),
        "cap": cap_usd * fx, "cap_text": fmt_krw(cap_usd * fx),
        "size": "large" if cap_usd >= 1e11 else "mid" if cap_usd >= 1e10 else "small",
        "per": round(pe, 1) if pe and pe > 0 else None,
        "pbr": round(pb, 2) if pb and pb > 0 else None,
        "div_yield": round(dy, 2) if dy else 0.0,                        # 야후 dividendYield는 이미 %
        "eps_growth": round((feps / eps - 1) * 100, 1) if eps and eps > 0 and feps else None,
        "from_high": round((price / high - 1) * 100, 1) if high else None,
    }


# 열 정의 (국내와 같은 키는 같은 뜻). usd = 달러 가격
US_COLUMNS = {
    "price": ("현재가", "usd"), "change_rate": ("등락률", "rate"), "cap": ("시가총액", "krw"),
    "per": ("PER", "x"), "pbr": ("PBR", "x"), "div_yield": ("배당수익률", "pct"),
    "eps_growth": ("내년 예상 EPS", "rate"), "from_high": ("52주 고점 대비", "rate"),
}

# conds: 야후 조건 (연산자, 필드, 값...). local: 받은 값으로 한 번 더 확인 (야후 조건만으로는 적자 회사·이상한 배당이 섞여 들어옴)
US_SCREENS = [
    {"id": "small-growth", "title": "작지만 빠르게 크는 회사", "popular": True,
     "desc": "덩치는 아직 작은 편인데 매출과 순이익이 1년 새 빠르게 늘어난 미국 회사",
     "filters": ["시가총액 10~100억 달러", "매출 1년 20% 이상 성장", "순이익 1년 20% 이상 성장", "흑자(PER 있음)"],
     "cols": ["price", "change_rate", "per", "eps_growth", "from_high", "cap"],
     "sort": "totalrevenues1yrgrowth.lasttwelvemonths",
     "conds": [("btwn", "intradaymarketcap", 1e9, 1e10), ("gte", "totalrevenues1yrgrowth.lasttwelvemonths", 20),
               ("gte", "netincome1yrgrowth.lasttwelvemonths", 20)],
     "local": lambda s: _ok(s["per"], 0.1)},
    {"id": "growth-bargain", "title": "성장하는데 아직 싼 회사", "popular": True,
     "desc": "매출과 이익이 늘고 있는데 주가는 이익에 비해 아직 낮은 미국 회사",
     "filters": ["매출 1년 10% 이상 성장", "순이익 1년 15% 이상 성장", "PER 20배 이하", "시가총액 20억 달러 이상"],
     "cols": ["price", "change_rate", "per", "eps_growth", "pbr", "cap"], "sort": "peratio.lasttwelvemonths", "asc": True,
     "conds": [("gte", "intradaymarketcap", 2e9), ("gte", "totalrevenues1yrgrowth.lasttwelvemonths", 10),
               ("gte", "netincome1yrgrowth.lasttwelvemonths", 15), ("btwn", "peratio.lasttwelvemonths", 0.1, 20)],
     "local": lambda s: _ok(s["per"], 0.1, 20)},
    {"id": "below-book", "title": "자산보다 싸게 거래되는 회사",
     "desc": "회사가 가진 순자산보다 주가 총액이 낮거나 비슷하고, 돈도 벌고 있는 미국 회사",
     "filters": ["PBR 1배 이하", "PER 12배 이하", "시가총액 10억 달러 이상"],
     "cols": ["price", "change_rate", "pbr", "per", "div_yield", "cap"], "sort": "pricebookratio.quarterly", "asc": True,
     "conds": [("gte", "intradaymarketcap", 1e9), ("btwn", "pricebookratio.quarterly", 0.01, 1),
               ("btwn", "peratio.lasttwelvemonths", 0.1, 12)],
     "local": lambda s: _ok(s["pbr"], 0.01, 1) and _ok(s["per"], 0.1, 12)},
    {"id": "cash-cow", "title": "남는 장사 잘하는 회사",
     "desc": "자기 돈으로 많이 벌고(ROE), 매출에서 많이 남기며, 빚은 적은 미국 회사",
     "filters": ["ROE 20% 이상", "순이익률 15% 이상", "부채비율(부채÷자본) 100% 이하", "시가총액 20억 달러 이상"],
     "cols": ["price", "change_rate", "per", "pbr", "div_yield", "cap"], "sort": "returnonequity.lasttwelvemonths",
     "conds": [("gte", "intradaymarketcap", 2e9), ("gte", "returnonequity.lasttwelvemonths", 20),
               ("gte", "netincomemargin.lasttwelvemonths", 15), ("lte", "totaldebtequity.lasttwelvemonths", 100)],
     "local": lambda s: _ok(s["per"], 0.1)},
    {"id": "dividend", "title": "배당 꼬박꼬박", "popular": True,
     "desc": "지금 사도 배당이 쏠쏠하고, 이익도 내고 있는 미국 회사",
     "filters": ["배당수익률 3.5~12%", "흑자(PER 25배 이하)", "시가총액 20억 달러 이상"],
     "cols": ["price", "change_rate", "div_yield", "per", "pbr", "cap"], "sort": "intradaymarketcap",
     "conds": [("gte", "intradaymarketcap", 2e9), ("gte", "dividendyield", 3.5)],
     "local": lambda s: _ok(s["div_yield"], 3.5, 12) and _ok(s["per"], 0.1, 25)},
    {"id": "dividend-growth", "title": "배당이 자라는 회사",
     "desc": "10년 넘게 해마다 배당금을 올려 온 미국 회사",
     "filters": ["배당 10년 이상 연속 증가", "순이익 1년 감소 안 함", "시가총액 20억 달러 이상"],
     "cols": ["price", "change_rate", "div_yield", "per", "eps_growth", "cap"],
     "sort": "consecutive_years_of_dividend_growth_count",
     "conds": [("gte", "intradaymarketcap", 2e9), ("gte", "consecutive_years_of_dividend_growth_count", 10),
               ("gte", "netincome1yrgrowth.lasttwelvemonths", 0)],
     "local": lambda s: _ok(s["div_yield"], 0.01)},
    {"id": "steady", "title": "흔들림 적은 우량주",
     "desc": "덩치가 크고, 잘 벌고, 빚이 적고, 배당도 주는 미국 회사",
     "filters": ["시가총액 500억 달러 이상", "ROE 15% 이상", "부채비율(부채÷자본) 100% 이하", "배당수익률 1% 이상"],
     "cols": ["price", "change_rate", "per", "div_yield", "pbr", "cap"], "sort": "intradaymarketcap",
     "conds": [("gte", "intradaymarketcap", 5e10), ("gte", "returnonequity.lasttwelvemonths", 15),
               ("lte", "totaldebtequity.lasttwelvemonths", 100), ("gte", "dividendyield", 1)],
     "local": lambda s: _ok(s["div_yield"], 1)},
]
US_SCREEN_BY_ID = {s["id"]: s for s in US_SCREENS}


def us_screen_list() -> list:
    return [{"id": s["id"], "title": s["title"], "desc": s["desc"], "popular": bool(s.get("popular")), "filters": s["filters"]}
            for s in US_SCREENS]


def build_query(conds: list):
    """조건 목록 → 야후 조건 검색 쿼리 (미국 · 나스닥/뉴욕 상장만)"""
    from yfinance import EquityQuery as Q
    parts = [Q("eq", ["region", "us"]), Q("is-in", ["exchange", "NMS", "NYQ"])]
    parts += [Q(op, [field, *vals]) for op, field, *vals in conds]
    return Q("and", parts)


def shape_result(s: dict, quotes: list, fx: float, matched: int) -> dict:
    """야후 결과 → 국내 카테고리와 같은 모양 (야후가 카테고리 핵심 기준 순으로 정렬해 줌 = rank)"""
    items = []
    for q in quotes:
        it = us_item(q, fx)
        if it and s["local"](it):
            items.append({**it, "rank": len(items) + 1})
    cols = [{"key": k, "label": US_COLUMNS[k][0], "fmt": US_COLUMNS[k][1]} for k in s["cols"]]
    return {"id": s["id"], "title": s["title"], "desc": s["desc"], "filters": s["filters"], "columns": cols, "market": "US",
            "sort": {"key": "rank", "dir": "asc"}, "total": len(items), "universe": matched, "items": items}


def run_us_screen(screen_id: str, fx: float) -> dict:
    import yfinance as yf
    s = US_SCREEN_BY_ID[screen_id]
    res = yf.screen(build_query(s["conds"]), sortField=s["sort"], sortAsc=bool(s.get("asc")), size=US_FETCH)
    return shape_result(s, res.get("quotes", []), fx, res.get("total") or 0)
