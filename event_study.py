"""뉴스 유형별 과거 주가 반응 (이벤트 스터디). 예측이 아니라 '과거에 이런 뉴스 뒤 보통 어땠나'를 숫자로 보여줌.

- 기사 제목을 계약·자사주/임원 매수·임원 매도·실적·목표가·증자·인수합병·소송 유형으로 나눔 (규칙, AI 아님)
- 뉴스가 나온 날 전날 종가를 0으로 두고 0~20거래일 동안의 평균 흐름을 계산
- 이 종목만의 기록 + 지금까지 분석한 모든 종목을 합친 기록(data/event_log.json)을 같이 보여줌
- '언제 들어가는 게 과거에 나았나'는 코드가 평균 흐름에서 판정 (AI가 좋게 포장하지 못하게)
"""
import asyncio
import datetime as dt
import json
import os
import re
import threading

from news_ai_vibe import _fetch_google_news
from simulator import save_account
from stock_analysis import MIN_SAMPLES, forward_return

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "event_log.json")
HORIZON = 20
CLUSTER_DAYS = 5          # 같은 유형 뉴스가 5일 안에 또 나오면 같은 사건으로 봄
Z = 2.5                   # 판정 4가지를 한꺼번에 보므로 우연히 걸리지 않게 표준오차의 2.5배를 넘어야 패턴으로 봄

# 앞에 있는 유형이 먼저 잡힘 (예: '목표가 하향'은 실적 부진보다 목표가 유형으로)
EVENT_TYPES = [
    ("dilution", "유상증자·전환사채", ["유상증자", "전환사채", "CB 발행", "신주인수권", "BW 발행"]),
    ("insider_sell", "임원·대주주 매도", ["임원 매도", "지분 매각", "블록딜", "대주주 매도", "오버행", "보호예수 해제"]),
    ("insider_buy", "자사주·임원 매수", ["자사주 매입", "자사주 취득", "자사주 소각", "임원 매수", "장내 매수", "지분 확대"]),
    ("target_down", "목표가 하향", ["목표가 하향", "목표주가 하향", "투자의견 하향"]),
    ("target_up", "목표가 상향", ["목표가 상향", "목표주가 상향", "투자의견 상향"]),
    ("earnings_bad", "실적 부진", ["어닝 쇼크", "어닝쇼크", "적자 전환", "적자전환", "실적 부진", "영업손실", "감익", "실적 쇼크"]),
    ("earnings_good", "실적 호조", ["어닝 서프라이즈", "어닝서프라이즈", "흑자 전환", "흑자전환", "최대 실적", "사상 최대", "호실적", "실적 개선"]),
    ("contract", "계약·수주·협력", ["공급 계약", "공급계약", "수주", "계약 체결", "단일판매", "MOU", "업무협약", "파트너십", "협력 계약", "독점 계약"]),
    ("mna", "인수·합병", ["인수", "합병", "M&A"]),
    ("legal", "소송·제재·리콜", ["소송", "압수수색", "제재", "리콜", "과징금", "기소"]),
]
LABEL = {k: label for k, label, _ in EVENT_TYPES}

# '전체 종목' 통계를 채우려고 서버가 켜지면 하나씩 천천히 분석하는 대표 종목
SEED_TICKERS = ["005930", "000660", "373220", "207940", "005380", "000270", "068270", "035420", "035720", "105560",
                "055550", "012330", "051910", "006400", "028260", "066570", "003550", "096770", "017670", "034020",
                "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "NFLX", "AVGO"]

_lock = threading.Lock()


# ──────────────────────────────── 순수 계산 (테스트 대상) ────────────────────────────────

def classify_event(title: str):
    for k, _, words in EVENT_TYPES:
        if any(w in title for w in words):
            return k
    return None


def reaction_path(series: list, d, horizon: int = HORIZON):
    """뉴스 날(또는 그 다음 첫 거래일) 전날 종가 대비 0~horizon거래일 누적 수익률(%). 데이터가 모자라면 None"""
    idx = next((i for i, (x, _) in enumerate(series) if x >= d), None)
    if idx is None or idx < 1 or idx + horizon >= len(series):
        return None
    base = series[idx - 1][1]
    return [round((series[idx + k][1] / base - 1) * 100, 2) for k in range(horizon + 1)]


def dedupe_events(items: list) -> list:
    """[{type, date}] → 유형마다 CLUSTER_DAYS 안에 겹친 뉴스는 첫 날 하나만"""
    out, last = [], {}
    for it in sorted(items, key=lambda x: x["date"]):
        prev = last.get(it["type"])
        if prev and (it["date"] - prev).days < CLUSTER_DAYS:
            continue
        last[it["type"]] = it["date"]
        out.append(it)
    return out


def baseline_stats(series: list, event_dates=(), horizon: int = HORIZON) -> dict:
    """뉴스가 없던 구간에 아무 날이나 샀을 때 horizon거래일 뒤 평균 수익률(%)과 그 표준오차.
    뉴스 앞뒤 구간을 빼야 '뉴스 효과'가 기준에 섞이지 않음. 20일 수익률은 서로 겹치므로 실제 표본 수는 날 수/20로 셈"""
    closes = [c for _, c in series]
    ev_idx = [next((i for i, (x, _) in enumerate(series) if x >= d), None) for d in event_dates]
    skip = {i for e in ev_idx if e is not None for i in range(e - horizon, e + horizon + 1)}
    # 뉴스 흐름(reaction_path)과 똑같이 '그날 전날 종가 → 20거래일 뒤 종가'로 잼
    span = lambda i: (closes[i + horizon] / closes[i - 1] - 1) * 100
    rets = [span(i) for i in range(1, len(closes) - horizon) if closes[i - 1] and i not in skip]
    if len(rets) < 3 * horizon:   # 뉴스가 촘촘해 남는 날이 적으면 전체로
        rets = [span(i) for i in range(1, len(closes) - horizon) if closes[i - 1]]
    if len(rets) < 2:
        return {"avg": 0.0, "se": 0.0}
    avg = sum(rets) / len(rets)
    sd = (sum((r - avg) ** 2 for r in rets) / (len(rets) - 1)) ** 0.5
    return {"avg": round(avg, 2), "se": round(sd / max(1.0, len(rets) / horizon) ** 0.5, 2)}


def timing_verdict(path: list, count: int, base20: float, se: list = None, base_se: float = 0.0) -> dict:
    """평균 흐름으로 '언제 들어가는 게 과거에 나았나'를 판정. 코드가 정함.
    se: 날짜별 표준오차(%p). 차이가 우연한 흔들림(표준오차의 Z배)보다 작으면 패턴으로 치지 않음"""
    if count < MIN_SAMPLES:
        return {"id": "few", "text": f"이런 뉴스가 {count}번뿐이라 패턴을 말하기 어려워요."}
    se = se or [0.0] * len(path)
    noise = lambda k, floor: max(floor, Z * se[k])
    low_day = min(range(len(path)), key=lambda k: path[k])
    d0, end = path[0], path[-1]
    dip = d0 - path[low_day]
    if low_day >= 2 and dip >= noise(low_day, 1.5) and end - path[low_day] >= noise(-1, 1.5):
        return {"id": "wait", "low_day": low_day,
                "text": f"뉴스 당일보다 평균 {low_day}거래일째가 {dip:.1f}%p 더 쌌어요. 과거엔 바로 따라 사기보다 며칠 지켜본 쪽이 나았어요."}
    if d0 >= noise(0, 1.5) and d0 - end >= noise(-1, 1.5):
        return {"id": "fade", "text": f"당일 평균 {d0:+.1f}% 올랐다가 20거래일 뒤엔 {end:+.1f}%였어요. 뉴스 당일 추격 매수는 불리했어요."}
    gap_noise = max(2, Z * (se[-1] ** 2 + base_se ** 2) ** 0.5)   # 기준값도 흔들리므로 둘을 합침
    if end - base20 >= gap_noise:
        return {"id": "drift", "text": f"뉴스 뒤 20거래일 동안 평소보다 {end - base20:.1f}%p 더 올랐어요. 과거엔 일찍 들어간 쪽이 나았어요."}
    if base20 - end >= gap_noise:
        return {"id": "weak", "text": f"뉴스 뒤 20거래일 성적이 평소보다 {base20 - end:.1f}%p 나빴어요. 과거엔 서두를 이유가 없었어요."}
    return {"id": "none", "text": "뉴스 뒤 흐름이 평소와 뚜렷하게 다르지 않았어요 (차이가 우연한 흔들림 안쪽이에요)."}


def summarize(paths: list, base20: float, base_se: float = 0.0) -> dict:
    """같은 유형 뉴스들의 평균 흐름, 날짜별 표준오차, 판정"""
    n = len(paths)
    if not n:
        return {"count": 0}
    days = range(len(paths[0]))
    avg = [sum(p[k] for p in paths) / n for k in days]
    se = [(sum((p[k] - avg[k]) ** 2 for p in paths) / (n - 1) / n) ** 0.5 if n > 1 else 0.0 for k in days]
    up = sum(1 for p in paths if p[-1] > 0)
    r = [round(x, 2) for x in avg]
    return {"count": n, "d0": r[0], "d5": r[min(5, len(r) - 1)], "d20": r[-1], "up_ratio": round(up / n * 100),
            "path": r, "baseline20": base20, "timing": timing_verdict(avg, n, base20, se, base_se)}


def type_baselines(series: list, events: list, since) -> dict:
    """유형마다 '같은 기간(since 이후)에 그 유형 뉴스가 없던 날 샀을 때'의 20거래일 성적.
    기간을 맞추지 않으면 많이 오른 종목에서 뉴스가 몰린 최근이 옛날과 비교돼 뉴스 효과가 부풀려짐"""
    recent = [p for p in series if p[0] >= since]
    out = {}
    for typ in {e["type"] for e in events}:
        dates = [e["date"] if isinstance(e["date"], dt.date) else dt.date.fromisoformat(e["date"]) for e in events if e["type"] == typ]
        out[typ] = baseline_stats(recent, dates)
    return out


def summarize_by_type(events: list, bases: dict) -> dict:
    by = {}
    for e in events:
        by.setdefault(e["type"], []).append(e["path"])
    return {k: {"label": LABEL[k], **summarize(v, (bases.get(k) or {}).get("avg", 0.0), (bases.get(k) or {}).get("se", 0.0))}
            for k, v in by.items()}


def pooled_summary(log: dict) -> dict:
    """저장된 모든 종목의 기록을 합친 유형별 통계. 기준은 종목별 기준을 뉴스 개수로 가중 평균"""
    events, wsum = [], {}
    for rec in log.values():
        if "bases" not in rec:   # 예전 형식 기록은 건너뜀 (다음 갱신 때 새로 저장됨)
            continue
        for e in rec["events"]:
            events.append(e)
        counts = {}
        for e in rec["events"]:
            counts[e["type"]] = counts.get(e["type"], 0) + 1
        for typ, n in counts.items():
            b = rec["bases"].get(typ) or {"avg": 0.0, "se": 0.0}
            w = wsum.setdefault(typ, [0, 0.0, 0.0])
            w[0] += n; w[1] += n * b["avg"]; w[2] += (n * b["se"]) ** 2
    bases = {t: {"avg": round(w[1] / w[0], 2), "se": round(w[2] ** 0.5 / w[0], 2)} for t, w in wsum.items()}
    return {"stocks": sum(1 for r in log.values() if "bases" in r), "types": summarize_by_type(events, bases)}


# ──────────────────────────────── 저장 ────────────────────────────────

def load_log(path: str = LOG_PATH) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_stock(ticker: str, events: list, bases: dict, path: str = LOG_PATH) -> None:
    with _lock:
        log = load_log(path)
        log[ticker] = {"updated": dt.date.today().isoformat(), "bases": bases,
                       "events": [{"type": e["type"], "date": e["date"], "path": e["path"]} for e in events]}
        save_account(log, path)


# ──────────────────────────────── 데이터 모으기 ────────────────────────────────

async def _month_news(name: str, s: dt.date, e: dt.date) -> list:
    try:
        arts = await _fetch_google_news(f"{name} after:{s.isoformat()} before:{e.isoformat()}")
    except Exception:
        return []
    key = name.replace(" ", "")
    return [a for a in arts if key in a["title"].replace(" ", "") and a.get("published_at")]


MONTHS = 18


def window_start(months: int = MONTHS) -> dt.date:
    """뉴스를 모으는 기간의 첫날 (기준 성적도 이 날부터)"""
    return (dt.date.today().replace(day=1) - dt.timedelta(days=30 * months)).replace(day=1)


async def collect_events(name: str, series: list, months: int = MONTHS) -> list:
    """지난 months개월 기사 중 유형이 잡히는 것 → [{type, label, date, title, url, path}]"""
    today = dt.date.today()
    ranges = []
    for k in range(months, 0, -1):
        s = (today.replace(day=1) - dt.timedelta(days=30 * k)).replace(day=1)
        ranges.append((s, (s + dt.timedelta(days=32)).replace(day=1)))
    results = await asyncio.gather(*(_month_news(name, s, e) for s, e in ranges))
    raw, seen = [], set()
    for arts in results:
        for a in arts:
            k = re.sub(r"\s+", "", a["title"])[:40]
            typ = classify_event(a["title"])
            if k in seen or not typ:
                continue
            seen.add(k)
            raw.append({"type": typ, "date": dt.date.fromisoformat(a["published_at"][:10]), "title": a["title"], "url": a.get("url")})
    out = []
    for e in dedupe_events(raw):
        p = reaction_path(series, e["date"])
        if p is not None:
            out.append({**e, "label": LABEL[e["type"]], "date": e["date"].isoformat(), "path": p})
    return out
