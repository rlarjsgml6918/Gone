"""AI 추천 성적표: 오늘의 AI 추천을 날짜별로 저장하고, N거래일 뒤 수익률을 같은 기간 시장 지수와 비교한다.

저장·계산은 이 파일의 함수로 하고(테스트 가능), 시세 조회는 main.py가 한다.
추천 시점 가격은 '그날 종가(또는 다음 첫 거래일 종가)'로 맞춰 계산한다 → 장중 추천가와 조금 다를 수 있다.
"""
import datetime as dt
import json
import os

from simulator import save_account as _atomic_save
from stock_analysis import forward_return

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "pick_log.json")
HORIZONS = (5, 20)
MAX_KEPT = 2000          # 너무 오래된 기록은 버림 (하루 최대 6개 × 약 1년)
BENCH = {"KR": ("^KS11", "코스피"), "US": ("^GSPC", "S&P 500")}


def load_log(path: str = LOG_PATH) -> list:
    try:
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
        return rows if isinstance(rows, list) else []
    except (OSError, ValueError):
        return []


def add_picks(rows: list, day: str, picks: list) -> list:
    """같은 날 같은 종목은 한 번만 (1시간마다 다시 만들어져도 처음 추천만 기록)"""
    seen = {(r["date"], r["ticker"]) for r in rows}
    new = [{"date": day, "ticker": p["ticker"], "market": p["market"], "name": p.get("display_name") or p["ticker"],
            "price": p.get("current_price")}
           for p in picks if p.get("ticker") and p.get("market") in BENCH and (day, p["ticker"]) not in seen]
    return (rows + new)[-MAX_KEPT:]


def log_picks(day: str, picks: list, path: str = LOG_PATH) -> int:
    rows = load_log(path)
    updated = add_picks(rows, day, picks)
    if updated != rows:
        _atomic_save(updated, path)
    return len(updated) - len(rows)


def score_row(row: dict, series: list, bench: list) -> dict:
    """한 추천의 N거래일 뒤 수익률과 시장 대비 초과 수익(%p). 아직 N거래일이 안 지났으면 None"""
    start = dt.date.fromisoformat(row["date"])
    out = {}
    for h in HORIZONS:
        r, b = forward_return(series, start, h), forward_return(bench, start, h)
        out[h] = None if r is None or b is None else {"ret": round(r * 100, 2), "excess": round((r - b) * 100, 2)}
    return out


def summarize(scored: list) -> dict:
    """기간별: 채점된 추천 수, 평균 수익률, 평균 초과 수익, 시장보다 나았던 비율"""
    res = {}
    for h in HORIZONS:
        xs = [s[h] for s in scored if s.get(h)]
        if not xs:
            res[h] = {"count": 0}
            continue
        res[h] = {"count": len(xs),
                  "avg_ret": round(sum(x["ret"] for x in xs) / len(xs), 2),
                  "avg_excess": round(sum(x["excess"] for x in xs) / len(xs), 2),
                  "beat_ratio": round(sum(1 for x in xs if x["excess"] > 0) / len(xs) * 100, 1)}
    return res
