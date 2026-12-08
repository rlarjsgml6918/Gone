"""내가 직접 입력한 보유 종목 (예: 토스증권에서 산 주식). 자동 연동이 안 되는 증권사용.

저장은 이 PC의 data/manual_holdings.json 하나뿐이고, 증권사 계정 정보는 받지 않는다.
계산은 전부 순수 함수라 테스트할 수 있다. 시세 조회와 파일 저장 호출만 main.py가 한다.
입력한 숫자 그대로라서 실제 증권사 잔고와 다를 수 있다 (화면에 항상 '직접 입력' 표시).
"""
import json
import os
import tempfile
import time

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "manual_holdings.json")
MAX_HOLDINGS = 50
MAX_QTY = 10_000_000
MAX_PRICE = 1_000_000_000


class ManualError(ValueError):
    """사용자에게 그대로 보여 줄 한국어 메시지"""


def load(path: str = PATH) -> list:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        rows = data.get("holdings") if isinstance(data, dict) else None
        return [r for r in rows if isinstance(r, dict) and r.get("ticker")] if isinstance(rows, list) else []
    except (OSError, ValueError):
        return []


def save(holdings: list, path: str = PATH) -> None:
    """임시 파일에 쓴 뒤 바꿔치기해서, 쓰다가 꺼져도 파일이 깨지지 않게 함"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"holdings": holdings}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def make_entry(ticker: str, name, market: str, qty, avg_price, now: str | None = None) -> dict:
    """입력값 검사. 수량은 1 이상의 정수, 평균 매입가는 0보다 큰 숫자 (국내는 원, 미국은 달러)"""
    ticker = (ticker or "").strip().upper()
    if not ticker or market not in ("KR", "US"):
        raise ManualError("종목을 확인해 주세요.")
    try:
        q = float(qty)
        p = float(avg_price)
    except (TypeError, ValueError):
        raise ManualError("수량과 평균 매입가는 숫자로 입력해 주세요.")
    if q != int(q) or not 1 <= q <= MAX_QTY:
        raise ManualError(f"수량은 1~{MAX_QTY:,} 사이의 정수로 입력해 주세요.")
    if not 0 < p <= MAX_PRICE or p != p:
        raise ManualError("평균 매입가는 0보다 큰 숫자로 입력해 주세요.")
    return {"ticker": ticker, "name": (name or ticker).strip()[:40] or ticker, "market": market, "qty": int(q),
            "avg_price": round(p, 4), "added": now or time.strftime("%Y-%m-%d %H:%M")}


def upsert(holdings: list, entry: dict) -> list:
    """같은 종목을 다시 입력하면 덮어씀 (수량·평균가를 고치는 방법). 새 종목이 너무 많으면 거절"""
    rest = [h for h in holdings if h["ticker"] != entry["ticker"]]
    if len(rest) >= MAX_HOLDINGS:
        raise ManualError(f"직접 입력은 {MAX_HOLDINGS}종목까지 넣을 수 있어요.")
    return rest + [entry]


def remove(holdings: list, ticker: str) -> list:
    return [h for h in holdings if h["ticker"] != (ticker or "").strip().upper()]


def _krw(price, market, fx):
    return price * fx if market == "US" else price


def valuation(holdings: list, quotes: dict, fx: float) -> dict:
    """현재 시세로 평가손익 계산. quotes: {티커: {"price": 현재가(현지통화) 또는 None, "change_rate": %}}.
    미국 종목의 원화 원가는 지금 환율로 환산한 근사값이다 (실제 매수 때 환율은 모름)."""
    rows, value_sum, cost_sum, day_sum = [], 0.0, 0.0, 0.0
    for h in holdings:
        q = quotes.get(h["ticker"]) or {}
        price, rate = q.get("price"), q.get("change_rate")
        cost = _krw(h["avg_price"], h["market"], fx) * h["qty"]
        value = _krw(price, h["market"], fx) * h["qty"] if price else None
        pnl = value - cost if value is not None else None
        day = None
        if value is not None and rate is not None and rate > -100:
            day = value - value / (1 + rate / 100)
            day_sum += day
        if value is not None:
            value_sum += value
            cost_sum += cost
        rows.append({**h, "price": price, "change_rate": rate, "cost_krw": cost, "value_krw": value, "pnl_krw": pnl,
                     "pnl_rate": pnl / cost * 100 if pnl is not None and cost else None, "day_change_krw": day})
    rows.sort(key=lambda r: -(r["value_krw"] or 0))
    pnl_sum = value_sum - cost_sum
    return {"positions": rows,
            "summary": {"value": value_sum, "cost": cost_sum, "pnl": pnl_sum,
                        "pnl_rate": pnl_sum / cost_sum * 100 if cost_sum else None, "day_change": day_sum,
                        "priced_all": all(r["value_krw"] is not None for r in rows), "fx": fx}}
