# stock_analysis.py
"""종목 'AI 종합 분석' — 과거 성적표를 보여주는 기능 (예측 아님).

① 최근 1년 급등·급락일 + 그날 앞뒤 뉴스 → AI가 이유를 한 줄로 (근거 기사 번호 검증)
② 호재 뉴스 성적표: 지난 1년 '목표가 상향·수혜·수주…' 기사가 나온 뒤 20거래일 동안 실제로 올랐는지
③ 지금 뉴스: 최근 호재·악재 기사와 ②의 과거 성적 비교
④ 예상 가격 범위(최근 60일 움직임을 1,000번 재조합) + 차트 신호의 이 종목 과거 성적

※ 주가 데이터는 두 출처(pykrx·yfinance)를 대조해, 한쪽에만 있는 급변동(분할·데이터 오류)은 제외합니다.
"""
import asyncio
import datetime as dt
import math
import random
import re

import yfinance as yf

from chart_signals import SIGNAL_INFO, find_setups
from news_ai_vibe import KST, _fetch_google_news, call_groq, get_stock_news, parse_json_text
from stock_price import _pykrx_daily

HORIZON = 20                 # 성적을 볼 기간 (거래일)
EVENT_COUNT = 6
EVENT_MIN_MOVE = 0.04        # 하루 ±4% 이상만 '급변동' 후보
SOURCE_TOLERANCE = 0.03      # 두 출처의 하루 변동률 차이가 3%p 넘으면 데이터 오류로 보고 제외
KR_LIMIT = 0.30              # 한국 증시 하루 가격제한폭

# 앞으로 오를 거라는 기대를 담은 표현(호재) / 부정적인 표현(악재 — 악재가 섞이면 호재로 세지 않음)
POSITIVE_WORDS = ["목표가 상향", "목표주가 상향", "상향", "수혜", "수주", "기대", "호실적", "실적 개선", "흑자",
                  "매수 의견", "신고가", "최대 실적", "공급 계약", "계약 체결", "상승 여력", "저평가"]
NEGATIVE_WORDS = ["하향", "급락", "하락", "우려", "적자", "손실", "부진", "매도", "리스크", "소송", "악재", "폭락", "쇼크",
                  "약세", "하락세", "매도세", "주춤", "흔들"]
MIN_SAMPLES = 5              # 이보다 적으면 성적을 판단하지 않음


# ──────────────────────────────── 순수 계산 (테스트 대상) ────────────────────────────────

def classify_headline(title: str) -> str:
    if any(w in title for w in NEGATIVE_WORDS):
        return "negative"
    if any(w in title for w in POSITIVE_WORDS):
        return "positive"
    return "neutral"


def daily_returns(series: list) -> list:
    """[(date, close)] → [(date, 전일 대비 수익률)]"""
    return [(series[i][0], series[i][1] / series[i - 1][1] - 1) for i in range(1, len(series)) if series[i - 1][1]]


def detect_events(series: list, other: dict = None, market: str = "KR", n: int = EVENT_COUNT,
                  min_move: float = EVENT_MIN_MOVE, min_gap_days: int = 5) -> list:
    """하루 변동이 컸던 날 상위 n개 (서로 min_gap_days 이상 떨어진 날만).
    other: 다른 출처의 {date: close}. 같은 날 변동률이 크게 다르면 데이터 오류로 보고 제외"""
    rets = daily_returns(series)
    cands = sorted((r for r in rets if abs(r[1]) >= min_move), key=lambda r: -abs(r[1]))
    prev_close = {series[i][0]: series[i - 1][1] for i in range(1, len(series))}
    picked = []
    for d, r in cands:
        if market == "KR" and abs(r) > KR_LIMIT + 0.005:
            continue
        if other:
            prev_d = max((x for x in other if x < d), default=None)
            if d in other and prev_d is not None and other[prev_d]:
                r2 = other[d] / other[prev_d] - 1
                if abs(r - r2) > SOURCE_TOLERANCE:
                    continue
        if all(abs((d - p["date"]).days) >= min_gap_days for p in picked):
            picked.append({"date": d, "change_pct": round(r * 100, 2), "close": round(series_close(series, d), 4),
                           "prev_close": prev_close.get(d)})
        if len(picked) == n:
            break
    return sorted(picked, key=lambda e: e["date"], reverse=True)


def series_close(series: list, d) -> float:
    return next(c for x, c in series if x == d)


def forward_return(series: list, start, horizon: int = HORIZON):
    """start 날짜(또는 그 다음 첫 거래일) 종가 → horizon 거래일 뒤 종가 수익률. 데이터가 모자라면 None"""
    idx = next((i for i, (d, _) in enumerate(series) if d >= start), None)
    if idx is None or idx + horizon >= len(series):
        return None
    return series[idx + horizon][1] / series[idx][1] - 1


def summarize_returns(rets: list) -> dict:
    rets = [r for r in rets if r is not None]
    if not rets:
        return {"count": 0, "up_count": 0, "up_ratio": None, "avg_pct": None}
    up = sum(1 for r in rets if r > 0)
    return {"count": len(rets), "up_count": up, "up_ratio": round(up / len(rets) * 100, 1),
            "avg_pct": round(sum(rets) / len(rets) * 100, 2)}


def compare_to_baseline(stats: dict, baseline: dict, subject: str = "호재 기사") -> dict:
    """성적을 '아무 날이나 샀을 때'와 비교한 판정. AI가 아니라 코드가 정함 (AI가 좋게 포장하지 못하게)"""
    if not stats.get("count") or stats["count"] < MIN_SAMPLES or baseline.get("up_ratio") is None:
        return {"verdict": "few", "text": f"{subject} 표본이 {stats.get('count', 0)}번뿐이라 판단하기 어려워요"}
    d_up = stats["up_ratio"] - baseline["up_ratio"]
    d_avg = stats["avg_pct"] - baseline["avg_pct"]
    if d_up >= 5 and d_avg > 0:
        return {"verdict": "better", "text": f"{subject} 뒤에는 평소보다 잘 올랐어요 (상승 비율 {d_up:+.1f}%p)"}
    if d_up <= -5 or d_avg <= -1:
        return {"verdict": "worse", "text": f"{subject}가 나와도 평소보다 덜 올랐어요 (상승 비율 {d_up:+.1f}%p, 평균 {d_avg:+.1f}%p)"}
    return {"verdict": "same", "text": f"{subject} 뒤 성적이 평소와 비슷했어요 — 특별한 차이를 만들지 못했어요"}


def baseline_returns(series: list, since, horizon: int = HORIZON) -> dict:
    """비교 기준: 같은 기간 아무 날에나 샀을 때의 20거래일 뒤 성적"""
    return summarize_returns([forward_return(series, d, horizon) for d, _ in series if d >= since])


def price_range(series: list, horizon: int = HORIZON, lookback: int = 60, sims: int = 1000, seed: int = 7) -> dict:
    """최근 lookback일의 하루 수익률을 무작위로 다시 이어 붙여 horizon일 뒤 가격 분포를 만듦 (예측 아님, 변동 폭 참고)"""
    closes = [c for _, c in series[-(lookback + 1):]]
    logs = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    if len(logs) < 20:
        return None
    rng = random.Random(seed)
    last = closes[-1]
    finals = sorted(last * math.exp(sum(rng.choice(logs) for _ in range(horizon))) for _ in range(sims))
    pick = lambda q: finals[min(len(finals) - 1, int(q * len(finals)))]
    mean = sum(logs) / len(logs)
    vol = math.sqrt(sum((x - mean) ** 2 for x in logs) / (len(logs) - 1)) * math.sqrt(252) * 100
    grade = "낮음" if vol < 25 else "보통" if vol < 45 else "높음"
    return {"last": last, "low": pick(0.10), "mid": pick(0.50), "high": pick(0.90),
            "annual_vol_pct": round(vol, 1), "grade": grade, "horizon": horizon, "lookback": lookback}


def signal_track_record(series: list, horizon: int = HORIZON) -> dict:
    """이 종목에서 차트 신호가 떴던 날들의 20거래일 뒤 성적 (신호별)"""
    closes = [c for _, c in series]
    out = {}
    for i in range(30, len(closes) - horizon):
        tags, _ = find_setups(closes[: i + 1])
        fwd = closes[i + horizon] / closes[i] - 1
        for t in tags:
            out.setdefault(t, []).append(fwd)
    base = summarize_returns([closes[i + horizon] / closes[i] - 1 for i in range(30, len(closes) - horizon)])
    result = {}
    for k, v in out.items():
        stats = summarize_returns(v)
        result[k] = {"label": SIGNAL_INFO[k]["label"], **stats,
                     "verdict": compare_to_baseline(stats, base, subject="이 신호")}
    return result


# ──────────────────────────────── 데이터 모으기 ────────────────────────────────

def _yf_series(symbol: str) -> list:
    hist = yf.Ticker(symbol).history(period="2y", auto_adjust=True)["Close"].dropna()
    return [(idx.date(), float(c)) for idx, c in hist.items()]


def load_history(target: dict):
    """(주 데이터 [(date, close)], 대조용 {date: close}). yfinance(분할 보정)를 우선, 한국은 pykrx로 대조"""
    primary = _yf_series(target["yf_symbol"]) if target.get("yf_symbol") else []
    other = {}
    if target["market"] == "KR":
        try:
            df = _pykrx_daily(target["code"], days=760)
            krx = [(idx.date(), float(c)) for idx, c in df["Close"].items()] if df is not None else []
        except Exception:
            krx = []
        if primary:
            other = dict(krx)
        else:
            primary = krx
    return primary, other


async def _news_between(name: str, start: dt.date, end: dt.date) -> list:
    q = f"{name} 주가 after:{start.isoformat()} before:{end.isoformat()}"
    try:
        arts = await _fetch_google_news(q)
    except Exception:
        return []
    return [a for a in arts if name.replace(" ", "") in a["title"].replace(" ", "")]


async def news_track_record(name: str, series: list, months: int = 12) -> dict:
    """지난 months개월 동안 나온 호재 기사 뒤 20거래일 성적 + 안 맞은 대표 사례"""
    today = dt.date.today()
    ranges = []
    for k in range(months, 0, -1):
        s = (today.replace(day=1) - dt.timedelta(days=30 * k)).replace(day=1)
        e = (s + dt.timedelta(days=32)).replace(day=1)
        ranges.append((s, e))
    results = await asyncio.gather(*(_news_between(name, s, e) for s, e in ranges))
    seen, positives = set(), []
    for arts in results:
        for a in arts:
            key = re.sub(r"\s+", "", a["title"])[:40]
            if key in seen or not a.get("published_at") or classify_headline(a["title"]) != "positive":
                continue
            seen.add(key)
            positives.append({**{k: a.get(k) for k in ("title", "source", "url", "published_at")},
                              "date": dt.date.fromisoformat(a["published_at"][:10])})
    # 같은 날 여러 기사는 하루로 묶음 (중복 집계 방지)
    by_day = {}
    for p in sorted(positives, key=lambda p: p["date"]):
        by_day.setdefault(p["date"], p)
    cases = []
    for d, p in by_day.items():
        r = forward_return(series, d)
        if r is not None:
            cases.append({**p, "date": d.isoformat(), "return_pct": round(r * 100, 2)})
    stats = summarize_returns([c["return_pct"] / 100 for c in cases])
    misses = sorted((c for c in cases if c["return_pct"] < 0), key=lambda c: c["return_pct"])[:3]
    hits = sorted((c for c in cases if c["return_pct"] > 0), key=lambda c: -c["return_pct"])[:2]
    since = dt.date.fromisoformat(cases[0]["date"]) if cases else today - dt.timedelta(days=365)
    baseline = baseline_returns(series, since)
    return {"stats": stats, "baseline": baseline, "verdict": compare_to_baseline(stats, baseline),
            "misses": misses, "hits": hits, "headline_count": len(positives)}


async def _ai_explain(name: str, events: list, track: dict, current: list) -> dict:
    """급변동 이유 + 한 줄 정리 + 지금 뉴스 해석을 한 번의 AI 호출로 (무료 등급 분당 토큰 절약)"""
    lines, aid = [], 1
    for ev in events:
        ev["_ids"] = []
        lines.append(f"\n[{ev['date']}] 하루 {ev['change_pct']:+.1f}%")
        for a in ev["articles"]:
            a["id"] = aid
            ev["_ids"].append(aid)
            lines.append(f"  ({aid}) {a['title']}")
            aid += 1
    s, b = track["stats"], track["baseline"]
    stat_line = (f"지난 1년 호재 기사 뒤 20거래일: {s['count']}번 중 {s['up_count']}번 상승({s['up_ratio']}%), 평균 {s['avg_pct']}% "
                 f"(아무 날이나 샀을 때: 상승 {b['up_ratio']}%, 평균 {b['avg_pct']}%)\n"
                 f"   판정(코드가 계산, 반드시 이 판정과 같은 방향으로 쓸 것): {track['verdict']['text']}") if s["count"] else "호재 기사 표본 없음"
    cur_lines = "\n".join(f"- [{c['tone']}] {c['title']}" for c in current[:8]) or "- (최근 기사 없음)"
    system = ("당신은 개인 투자자에게 주가 움직임을 설명하는 한국어 애널리스트입니다. 주어진 기사 제목과 숫자에 근거한 내용만 쓰고, "
              "없는 사실·숫자를 지어내지 마세요. 오른다·내린다를 예측하거나 매수·매도를 권하지 마세요. 유효한 JSON만 출력하세요.")
    user = f"""종목: {name}

① 최근 1년 급등·급락일과 그 앞뒤 기사:{''.join(chr(10) + l for l in lines) if lines else ' (없음)'}

② {stat_line}

③ 최근 기사 (positive=호재 표현, negative=악재 표현):
{cur_lines}

요청:
- events: 각 날짜마다 그날 왜 올랐는지/떨어졌는지 60자 이내. 근거 기사 번호를 article_ids에. 기사로 설명이 안 되면 reason을 "뚜렷한 뉴스 근거를 찾지 못했어요"로, article_ids는 [].
- summary: ②의 판정과 ①을 종합해 이 종목의 특징을 한 문장(80자 이내)으로. ②의 판정과 반대되는 말(예: 판정이 '덜 올랐다'인데 '잘 올랐다')은 절대 쓰지 말 것. 평균 수익률 숫자만 보고 좋게 말하지 말고 반드시 '아무 날이나 샀을 때'와 비교할 것.
- current_view: ③의 지금 뉴스를 ②의 과거 성적에 비춰 두 문장으로. 예측·권유 금지.

반환 형식:
{{"events": [{{"date": "YYYY-MM-DD", "reason": "...", "article_ids": [1]}}], "summary": "...", "current_view": "..."}}"""
    data = parse_json_text(await call_groq(system, user, max_tokens=2000, temperature=0.2, json_mode=True))
    return data if isinstance(data, dict) else {}


def compute_outlook(news_verdict: str, cur_pos: int, cur_neg: int, active_signals: list, signal_track: dict) -> dict:
    """종합 분석의 '긍정/중립/부정' 점수. 전부 코드로 계산 (AI 판단 없음).
    +2/-2 호재 기사 뒤 성적 (평소보다 잘/덜 올랐나), +1/-1 지금 뉴스 호재·악재 우세,
    +1/-1 지금 떠 있는 차트 신호의 이 종목 과거 성적. 하나라도 '나쁨'이 있으면 긍정이 될 수 없음"""
    score, reasons, bad = 0, [], False
    if news_verdict == "better":
        score += 2; reasons.append("호재 기사 뒤 평소보다 잘 올랐어요")
    elif news_verdict == "worse":
        score -= 2; bad = True; reasons.append("호재 기사가 나와도 평소보다 덜 올랐어요")
    if cur_pos > cur_neg:
        score += 1; reasons.append(f"지금 뉴스는 호재 표현이 더 많아요 ({cur_pos}:{cur_neg})")
    elif cur_neg > cur_pos:
        score -= 1; bad = True; reasons.append(f"지금 뉴스는 악재 표현이 더 많아요 ({cur_neg}:{cur_pos})")
    for k in active_signals:
        v = (signal_track.get(k) or {}).get("verdict", {}).get("verdict")
        label = (signal_track.get(k) or {}).get("label", k)
        if v == "better":
            score += 1; reasons.append(f"지금 뜬 '{label}' 신호가 이 종목에서 잘 맞았어요")
        elif v == "worse":
            score -= 1; bad = True; reasons.append(f"지금 뜬 '{label}' 신호가 이 종목에서는 잘 안 맞았어요")
    positive = score >= 1 and not bad
    label = "긍정" if positive else ("부정" if score < 0 or bad else "중립")
    return {"score": score, "label": label, "positive": positive, "reasons": reasons}


def _active_signals(series: list) -> list:
    closes = [c for _, c in series]
    return find_setups(closes)[0] if len(closes) >= 30 else []


async def quick_outlook(target: dict) -> dict:
    """홈 추천 거르기용 가벼운 판정 (AI 호출 없음). 종합 분석 화면과 같은 compute_outlook을 씀"""
    series, _ = await asyncio.to_thread(load_history, target)
    if len(series) < 80:
        raise RuntimeError("주가 기록이 부족해요.")
    track, current, signals = await asyncio.gather(
        news_track_record(target["ko_name"], series),
        get_stock_news(target["ko_name"], target["code"], count=10),
        asyncio.to_thread(signal_track_record, series),
    )
    tones = [classify_headline(a["title"]) for a in current]
    return compute_outlook(track["verdict"]["verdict"], tones.count("positive"), tones.count("negative"),
                           _active_signals(series), signals)


async def build_stock_analysis(target: dict) -> dict:
    name = target["ko_name"]
    series, other = await asyncio.to_thread(load_history, target)
    if len(series) < 80:
        raise RuntimeError("분석할 주가 기록이 부족해요.")
    one_year = series[-1][0] - dt.timedelta(days=365)
    recent = [p for p in series if p[0] >= one_year]

    events = detect_events(recent, other, target["market"])
    ev_news, track, current = await asyncio.gather(
        asyncio.gather(*(_news_between(name, e["date"] - dt.timedelta(days=1), e["date"] + dt.timedelta(days=2))
                         for e in events)),
        news_track_record(name, series),
        get_stock_news(name, target["code"], count=10),
    )
    for e, arts in zip(events, ev_news):
        e["articles"] = [{k: a.get(k) for k in ("title", "source", "url", "published_at")} for a in arts[:4]]
    current = [{**{k: a.get(k) for k in ("title", "source", "url", "published_at")}, "tone": classify_headline(a["title"])}
               for a in current]

    ai = {}
    try:
        ai = await _ai_explain(target["display_name"], events, track, current)
    except Exception as e:
        print(f"⚠️ 종합 분석 AI 실패: {e}")
    by_date = {str(x.get("date")): x for x in (ai.get("events") or []) if isinstance(x, dict)}
    for e in events:
        x = by_date.get(e["date"].isoformat(), {})
        ids = [i for i in (x.get("article_ids") or []) if i in e.get("_ids", [])]   # 그날 기사 번호만 인정
        e["reason"] = x.get("reason") if (ids or "찾지 못" in str(x.get("reason", ""))) else None
        e["evidence_ids"] = ids
        e["date"] = e["date"].isoformat()
        e.pop("_ids", None)

    pr = await asyncio.to_thread(price_range, series)
    signals = await asyncio.to_thread(signal_track_record, series)
    cur_pos = sum(1 for c in current if c["tone"] == "positive")
    cur_neg = sum(1 for c in current if c["tone"] == "negative")
    outlook = compute_outlook(track["verdict"]["verdict"], cur_pos, cur_neg, _active_signals(series), signals)
    return {
        "outlook": outlook,
        "name": target["display_name"], "market": target["market"],
        "generated_at": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "data_from": series[0][0].isoformat(), "data_to": series[-1][0].isoformat(),
        "summary": ai.get("summary"), "current_view": ai.get("current_view"),
        "events": events,
        "news_track": track,
        "current_news": {"positive": sum(1 for c in current if c["tone"] == "positive"),
                         "negative": sum(1 for c in current if c["tone"] == "negative"),
                         "items": current[:6]},
        "price_range": pr,
        "signal_track": {"baseline": baseline_returns(series, series[0][0]), "signals": signals},
    }
