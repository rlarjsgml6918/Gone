"""모의투자 시뮬레이터: 가상 계좌(200만원)로 주식을 사고팔고, 보유 종목의 손익과 점검 의견을 계산한다.

돈·거래 계산은 전부 이 파일의 순수 함수로 하고(테스트 가능), 시세·뉴스 조회와 파일 저장만 main.py가 한다.
계좌는 원화 기준이다. 미국 주식은 체결 순간의 환율로 원화 매입 원가를 기록하고, 평가는 현재 환율로 한다.

수수료·세금은 실제와 다를 수 있는 대략적인 값이다 (연습용).
"""
import json
import os
import tempfile
import time

INITIAL_CASH = 2_000_000
KR_FEE = 0.00015          # 국내 매수·매도 수수료 0.015%
KR_SELL_TAX = 0.002       # 국내 매도 시 거래세 0.2%
US_FEE = 0.001            # 해외 매수·매도 수수료 0.1%
MAX_TRADES_KEPT = 300     # 거래 내역은 최근 300건만 보관

ACCOUNT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "sim_account.json")


DUPLICATE_WINDOW_SEC = 4.0     # 같은 종목·같은 방향·같은 수량의 주문이 이 시간 안에 또 들어오면 실수로 보고 막음


class OrderError(ValueError):
    """주문을 받을 수 없을 때 (사용자에게 그대로 보여 줄 한국어 메시지)"""


def new_account() -> dict:
    return {"initial": INITIAL_CASH, "cash": float(INITIAL_CASH), "positions": {}, "trades": [], "realized": 0.0,
            "created_at": time.strftime("%Y-%m-%d %H:%M"), "snapshot": None}


# ───────────────────────────── 저장 ─────────────────────────────

def load_account(path: str = ACCOUNT_PATH) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            acct = json.load(f)
        if isinstance(acct, dict) and "cash" in acct and "positions" in acct:
            return acct
    except (OSError, ValueError):
        pass
    return new_account()


def save_account(acct: dict, path: str = ACCOUNT_PATH) -> None:
    """임시 파일에 쓴 뒤 바꿔치기해서, 쓰다가 꺼져도 계좌 파일이 깨지지 않게 함"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(acct, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ───────────────────────────── 주문 ─────────────────────────────

def fee_rate(market: str) -> float:
    return KR_FEE if market == "KR" else US_FEE


def price_krw(price: float, market: str, fx: float) -> float:
    return price * fx if market == "US" else price


def check_duplicate(acct: dict, side: str, ticker: str, qty: int, now: float | None = None) -> None:
    """버튼을 두 번 누르거나 화면이 안 바뀌어 한 번 더 누른 실수를 막음: 방금(몇 초 안에) 똑같은 주문이 체결됐으면 거절"""
    now = time.time() if now is None else now
    for t in reversed(acct["trades"]):
        if now - t.get("ts", 0) > DUPLICATE_WINDOW_SEC:
            break
        if t["side"] == side and t["ticker"] == ticker and t["qty"] == qty:
            raise OrderError("방금 똑같은 주문이 체결됐어요. 같은 주문이 두 번 들어가는 걸 막았어요. 정말 한 번 더 하시려면 잠시 뒤에 눌러 주세요.")


def buy(acct: dict, *, ticker: str, name: str, market: str, qty: int, price: float, fx: float, now: float | None = None) -> dict:
    """시장가 매수. 계좌를 바로 고치고 체결 내역을 돌려줌"""
    check_duplicate(acct, "buy", ticker, qty, now)
    if not isinstance(qty, int) or qty < 1:
        raise OrderError("수량은 1주 이상의 정수로 입력해 주세요.")
    if not price or price <= 0:
        raise OrderError("현재가를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.")
    gross = price_krw(price, market, fx) * qty
    fee = gross * fee_rate(market)
    total = gross + fee
    if total > acct["cash"] + 1e-6:
        raise OrderError(f"현금이 부족해요. 필요 {total:,.0f}원 / 보유 현금 {acct['cash']:,.0f}원")
    acct["cash"] -= total
    pos = acct["positions"].setdefault(ticker, {"name": name, "market": market, "qty": 0, "cost_krw": 0.0})
    pos["qty"] += qty
    pos["cost_krw"] += total          # 매입 원가에는 수수료도 포함
    pos["name"] = name
    return _record(acct, "buy", ticker, name, market, qty, price, fx, gross, fee, 0.0, None, now)


def sell(acct: dict, *, ticker: str, qty: int, price: float, fx: float, now: float | None = None) -> dict:
    """시장가 매도. 평균 매입 원가 기준으로 실현손익을 계산"""
    check_duplicate(acct, "sell", ticker, qty, now)
    pos = acct["positions"].get(ticker)
    if not pos or pos["qty"] <= 0:
        raise OrderError("보유하지 않은 종목이에요.")
    if not isinstance(qty, int) or qty < 1:
        raise OrderError("수량은 1주 이상의 정수로 입력해 주세요.")
    if qty > pos["qty"]:
        raise OrderError(f"보유 수량({pos['qty']}주)보다 많이 팔 수 없어요.")
    if not price or price <= 0:
        raise OrderError("현재가를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.")
    market = pos["market"]
    gross = price_krw(price, market, fx) * qty
    fee = gross * fee_rate(market)
    tax = gross * KR_SELL_TAX if market == "KR" else 0.0
    proceeds = gross - fee - tax
    cost_part = pos["cost_krw"] * qty / pos["qty"]
    pnl = proceeds - cost_part
    acct["cash"] += proceeds
    acct["realized"] += pnl
    pos["qty"] -= qty
    pos["cost_krw"] -= cost_part
    name = pos["name"]
    if pos["qty"] == 0:
        del acct["positions"][ticker]
    return _record(acct, "sell", ticker, name, market, qty, price, fx, gross, fee, tax, pnl, now)


def _record(acct, side, ticker, name, market, qty, price, fx, gross, fee, tax, pnl, now=None) -> dict:
    t = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "ts": round(time.time() if now is None else now, 2), "side": side, "ticker": ticker, "name": name, "market": market,
         "qty": qty, "price": price, "fx": fx if market == "US" else None, "gross_krw": round(gross), "fee_krw": round(fee),
         "tax_krw": round(tax), "pnl_krw": None if pnl is None else round(pnl)}
    acct["trades"].append(t)
    del acct["trades"][:-MAX_TRADES_KEPT]
    return t


# ───────────────────────────── 평가 ─────────────────────────────

def valuation(acct: dict, quotes: dict, fx: float) -> dict:
    """현재 시세로 계좌 현황과 손익을 계산.
    quotes: {티커: {"price": 현재가(현지통화) 또는 None, "change_rate": 전일 대비 %}}"""
    positions, stock_value, day_change = [], 0.0, 0.0
    for ticker, p in acct["positions"].items():
        q = quotes.get(ticker) or {}
        price = q.get("price")
        value = price_krw(price, p["market"], fx) * p["qty"] if price else None
        pnl = value - p["cost_krw"] if value is not None else None
        rate = q.get("change_rate")
        day = None
        if value is not None and rate is not None and rate > -100:
            day = value - value / (1 + rate / 100)      # 오늘 하루 동안 늘고 준 금액
            day_change += day
        if value is not None:
            stock_value += value
        positions.append({
            "ticker": ticker, "name": p["name"], "market": p["market"], "qty": p["qty"],
            "avg_cost_krw": p["cost_krw"] / p["qty"], "cost_krw": p["cost_krw"],
            "price": price, "price_krw": price_krw(price, p["market"], fx) if price else None,
            "change_rate": rate, "day_change_krw": day,
            "value_krw": value, "pnl_krw": pnl,
            "pnl_rate": pnl / p["cost_krw"] * 100 if pnl is not None and p["cost_krw"] else None,
        })
    total = acct["cash"] + stock_value
    pnl_total = total - acct["initial"]
    positions.sort(key=lambda x: -(x["value_krw"] or 0))
    return {"initial": acct["initial"], "cash": acct["cash"], "stock_value": stock_value, "total": total,
            "pnl_krw": pnl_total, "pnl_rate": pnl_total / acct["initial"] * 100,
            "realized_krw": acct["realized"], "day_change_krw": day_change, "fx": fx,
            "positions": positions, "priced_all": all(p["value_krw"] is not None for p in positions)}


def visit_changes(acct: dict, quotes: dict) -> dict:
    """지난번 접속 때와 비교한 종목별 변화(%). 같은 종목의 현지통화 가격으로 비교 (환율 영향 제외)"""
    snap = acct.get("snapshot")
    if not snap:
        return {"since": None, "changes": {}}
    out = {}
    for ticker in acct["positions"]:
        before, now = (snap.get("prices") or {}).get(ticker), (quotes.get(ticker) or {}).get("price")
        if before and now:
            out[ticker] = round((now / before - 1) * 100, 2)
    return {"since": snap.get("at"), "total_before": snap.get("total"), "changes": out}


def make_snapshot(valuation_: dict) -> dict:
    return {"at": time.strftime("%Y-%m-%d %H:%M"), "total": valuation_["total"],
            "prices": {p["ticker"]: p["price"] for p in valuation_["positions"] if p["price"]}}


# ───────────────────────────── 보유 점검 (규칙 기반) ─────────────────────────────

STANCES = {  # 점수 → (이름, 색 구분)
    "hold": ("계속 보유", "good"), "watch": ("지켜보기", "neutral"),
    "caution": ("주의해서 지켜보기", "warn"), "reduce": ("비중 축소 검토", "bad"),
}


def judge(pos: dict, closes: list, tones: list, rsi_value: float | None) -> dict:
    """보유 종목 한 개의 점검 의견. AI가 아니라 아래 규칙으로 계산해서 근거를 그대로 보여 줌.

    +1/-1 가격이 20일 평균선 위/아래 · +1/-1 최근 기사에서 호재/악재 표현이 더 많음 ·
    -1 RSI 75 이상(단기 과열) · 손실 -10% 이하이고 점수가 낮으면 '손절 기준' 안내 · 수익 +20% 이상이면 '일부 이익 실현' 안내"""
    score, reasons, notes = 0, [], []
    if len(closes) >= 20:
        ma20 = sum(closes[-20:]) / 20
        if closes[-1] >= ma20:
            score += 1
            reasons.append(f"주가가 20일 평균선 위에 있어요 ({closes[-1] / ma20 * 100 - 100:+.1f}%)")
        else:
            score -= 1
            reasons.append(f"주가가 20일 평균선 아래에 있어요 ({closes[-1] / ma20 * 100 - 100:+.1f}%)")
    pos_n, neg_n = tones.count("positive"), tones.count("negative")
    if pos_n > neg_n:
        score += 1
        reasons.append(f"최근 뉴스에 호재 표현이 더 많아요 ({pos_n}:{neg_n})")
    elif neg_n > pos_n:
        score -= 1
        reasons.append(f"최근 뉴스에 악재 표현이 더 많아요 ({neg_n}:{pos_n})")
    else:
        reasons.append("최근 뉴스는 호재·악재가 비슷하거나 뚜렷하지 않아요")
    if rsi_value is not None and rsi_value >= 75:
        score -= 1
        reasons.append(f"단기 과열 구간이에요 (RSI {rsi_value:.0f})")
    elif rsi_value is not None and rsi_value <= 30:
        reasons.append(f"단기 과매도 구간이에요 (RSI {rsi_value:.0f})")

    rate = pos.get("pnl_rate")
    if rate is not None and rate >= 20:
        notes.append("수익이 20%를 넘었어요. 일부를 팔아 이익을 확정할지 생각해 볼 수 있어요")
    if rate is not None and rate <= -10 and score <= 0:
        notes.append("손실이 10%를 넘었고 추세·뉴스도 약해요. 어디까지 버틸지 손절 기준을 미리 정해 두세요")

    key = "hold" if score >= 2 else "watch" if score >= 0 else "caution" if score == -1 else "reduce"
    label, tone = STANCES[key]
    return {"stance": key, "label": label, "tone": tone, "score": score, "reasons": reasons, "notes": notes}
