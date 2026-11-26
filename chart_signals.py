# chart_signals.py
"""일봉 종가로 차트 신호(셋업)를 판정합니다. 네트워크 없이 숫자만 다루는 순수 함수 모음.

판정 규칙은 day-trader-skill의 trader-scanner(find_setups, rsi)를 그대로 옮겼습니다.
  Copyright (c) Jake Schincariol — MIT License
  https://github.com/Jakeschincariol/day-trader-skill

※ 신호는 "조건에 맞는 차트"라는 뜻일 뿐, 매수 추천이 아닙니다.
"""

MIN_BARS = 30  # 20일선·RSI(14)·깃발형(16일 전 종가)을 계산하려면 최소 30거래일 필요

# 화면에 보여줄 이름과 설명 (tone: bullish = 상승 쪽 신호, watch = 반등 여부를 지켜볼 신호)
SIGNAL_INFO = {
    "breakout_20d": {
        "label": "20일 신고가 돌파",
        "desc": "마지막 종가가 직전 20거래일의 모든 종가보다 높아요.",
        "tone": "bullish",
    },
    "bull_flag": {
        "label": "상승 깃발형",
        "desc": "직전 10거래일 동안 10% 넘게 오른 뒤, 최근 5거래일은 5% 범위 안에서 쉬어 가고 있어요.",
        "tone": "bullish",
    },
    "reclaim_ma20": {
        "label": "20일선 회복",
        "desc": "전날 종가는 20일 이동평균 아래였는데, 마지막 종가가 다시 위로 올라섰어요.",
        "tone": "bullish",
    },
    "oversold": {
        "label": "과매도",
        "desc": "RSI(14)가 30 미만이에요. 최근 하락이 과했다는 뜻이지만, 더 내려갈 수도 있어요.",
        "tone": "watch",
    },
    "oversold_bounce": {
        "label": "과매도 반등",
        "desc": "전날 RSI(14)가 30 미만이었고, 마지막 거래일에 종가가 올랐어요.",
        "tone": "watch",
    },
}
SIGNAL_ORDER = list(SIGNAL_INFO)


def rsi(closes, n=14):
    """Wilder 방식 RSI. 데이터가 부족하면 None."""
    if len(closes) < n + 1:
        return None
    gains = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    losses = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    avg_gain, avg_loss = sum(gains[:n]) / n, sum(losses[:n]) / n
    for i in range(n, len(gains)):
        avg_gain = (avg_gain * (n - 1) + gains[i]) / n
        avg_loss = (avg_loss * (n - 1) + losses[i]) / n
    return 100 - 100 / (1 + avg_gain / avg_loss) if avg_loss else 100.0


def find_setups(closes):
    """closes(오래된 순, 30개 이상) → (신호 키 목록, 계산에 쓴 숫자들)"""
    c = closes
    last = c[-1]
    high20 = max(c[-21:-1])
    ma20 = sum(c[-20:]) / 20.0
    ma20_prev = sum(c[-21:-1]) / 20.0
    run = c[-6] / c[-16] - 1
    range5 = (max(c[-5:]) - min(c[-5:])) / last
    r = rsi(c)
    r_prev = rsi(c[:-1])
    tags = []
    if last > high20:
        tags.append("breakout_20d")
    if run > 0.10 and range5 < 0.05:
        tags.append("bull_flag")
    if c[-2] < ma20_prev and last > ma20:
        tags.append("reclaim_ma20")
    if r is not None and r < 30:
        tags.append("oversold")
    if r_prev is not None and r_prev < 30 and last > c[-2]:
        tags.append("oversold_bounce")
    return tags, {"rsi": r, "rsi_prev": r_prev, "high20": high20, "ma20": ma20,
                  "run_pct": run * 100, "range5_pct": range5 * 100}


def find_signals(closes, close_date=None):
    """화면용 결과. 데이터가 부족하면 available=False."""
    closes = [float(x) for x in closes if x is not None]
    if len(closes) < MIN_BARS:
        return {"available": False, "reason": f"완성된 일봉이 {MIN_BARS}개 이상 필요해요 (현재 {len(closes)}개).",
                "signals": [], "close_date": close_date}
    tags, nums = find_setups(closes)
    signals = [{"key": k, **SIGNAL_INFO[k]} for k in SIGNAL_ORDER if k in tags]
    return {
        "available": True,
        "signals": signals,
        "close_date": close_date,
        "last_close": round(closes[-1], 4),
        "rsi": round(nums["rsi"], 1) if nums["rsi"] is not None else None,
        "ma20": round(nums["ma20"], 4),
        "high20": round(nums["high20"], 4),
        "run_pct": round(nums["run_pct"], 2),
        "range5_pct": round(nums["range5_pct"], 2),
        "above_ma20": closes[-1] > nums["ma20"],
    }
