"""증권사 컨센서스(목표주가·투자의견)와 다가오는 일정(실적 발표·배당락).

국내: 네이버 증권 통합 API (목표주가 평균, 투자의견 평균, 최근 리포트). 실적 발표일은 제공되지 않음.
미국: yfinance (목표주가 평균, 투자의견, 애널리스트 수, 다음 실적 발표일, 배당락일).
조회는 fetch_*, 해석은 parse_* (테스트 가능)로 나눈다.
"""
import datetime as dt

import yfinance as yf

from market_rank import NAVER_M, _get

US_OPINION = {"strong_buy": "강력 매수", "buy": "매수", "hold": "중립", "underperform": "비중 축소", "sell": "매도"}


def _num(s):
    try:
        return float(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _upside(target, price):
    return round((target / price - 1) * 100, 1) if target and price else None


def kr_opinion(mean):
    """네이버 투자의견 평균: 5 강력매수 · 4 매수 · 3 중립 · 2 매도 · 1 강력매도"""
    if mean is None:
        return None
    return "강력 매수" if mean >= 4.5 else "매수" if mean >= 3.5 else "중립" if mean >= 2.5 else "매도"


def parse_kr(d: dict, price) -> dict:
    c = d.get("consensusInfo") or {}
    target, mean = _num(c.get("priceTargetMean")), _num(c.get("recommMean"))
    reports = [{"broker": r.get("bnm"), "title": r.get("tit"),
                "date": f"{r['wdt'][:4]}-{r['wdt'][4:6]}-{r['wdt'][6:8]}" if len(str(r.get("wdt") or "")) == 8 else None}
               for r in (d.get("researches") or [])[:5]]
    return {"consensus": {"target": target, "upside_pct": _upside(target, price), "opinion": kr_opinion(mean),
                          "as_of": c.get("createDate"), "currency": "KRW"} if target else None,
            "reports": reports, "events": []}


def parse_us(info: dict, cal: dict, price, today: dt.date) -> dict:
    target = info.get("targetMeanPrice")
    cons = {"target": round(target, 2), "upside_pct": _upside(target, price),
            "opinion": US_OPINION.get(info.get("recommendationKey")), "count": info.get("numberOfAnalystOpinions"),
            "currency": "USD"} if target else None
    events = []
    earn = (cal or {}).get("Earnings Date") or []
    earn = earn[0] if isinstance(earn, list) and earn else (earn if isinstance(earn, dt.date) else None)
    if earn and earn >= today:
        events.append({"label": "실적 발표 예정", "date": earn.isoformat()})
    exd = (cal or {}).get("Ex-Dividend Date")
    if isinstance(exd, dt.date):
        events.append({"label": "배당락일" + (" (지남)" if exd < today else ""), "date": exd.isoformat()})
    return {"consensus": cons, "reports": [], "events": events}


def fetch_street(ticker: str, market: str, price) -> dict:
    if market == "KR":
        return parse_kr(_get(f"{NAVER_M}/stock/{ticker}/integration"), price)
    t = yf.Ticker(ticker)
    try:
        cal = t.calendar or {}
    except Exception:
        cal = {}
    return parse_us(t.info or {}, cal if isinstance(cal, dict) else {}, price, dt.date.today())
