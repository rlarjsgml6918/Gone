"""주식 카테고리: 조건으로 국내 종목을 걸러 보여주는 스크리너.

대상: 코스피·코스닥 전체 일반 주식 (ETF·ETN·스팩·우선주 제외, 약 2,600종목).
- 실적: 네이버 증권 연간 재무 (최근 3개 결산연도 실적 + 증권사 예상치)
  매출액·영업이익·당기순이익·영업이익률·ROE·부채비율·EPS·BPS·주당배당금
- 가격 지표: 현재가 ÷ 최근 결산 EPS/BPS로 PER·PBR, 주당배당금 ÷ 현재가로 배당수익률
- 시세 흐름: 최근 25거래일 종가 (연속 상승일, 20일 수익률)
- 수급: 시가총액 상위 600종목만 외국인·기관 순매수 (작은 종목은 기관 거래가 거의 없어 제외)

최근 3개 결산연도만 있으므로 '연속 증가'는 최대 2년(3개년 동안 두 번)까지 셀 수 있다.
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor

from market_rank import NAVER_M, PAGE_MAX, _get, flow_days, fmt_krw, num

FLOW_TOP = 600                      # 수급은 시가총액 상위 이만큼만
FINANCE_TTL = 24 * 3600             # 연간 실적은 분기마다 바뀌므로 하루 캐시
_finance_cache = {}                 # code → (at, parsed)

# 우선주(삼성전자우, 현대차2우B …)·스팩은 실적이 본주와 같거나 의미가 없어 제외
EXCLUDE_NAME = re.compile(r"(스팩|\d?우[A-C]?$|우\(전환\)$)")

# ───────────────────────────── 실적 읽기 ─────────────────────────────

ROW_KEYS = {"매출액": "rev", "영업이익": "op", "당기순이익": "ni", "영업이익률": "opm", "ROE": "roe",
            "부채비율": "debt", "EPS": "eps", "BPS": "bps", "주당배당금": "dps"}


def parse_finance(data: dict) -> dict:
    """연간 재무 응답 → {years: [...], rev: [연도순 값], ..., eps_cns: 예상치}"""
    fi = (data or {}).get("financeInfo") or {}
    titles = fi.get("trTitleList") or []
    years = sorted(t["key"] for t in titles if t.get("isConsensus") == "N")
    cons = [t["key"] for t in titles if t.get("isConsensus") == "Y"]
    out = {"years": years}
    for row in fi.get("rowList") or []:
        k = ROW_KEYS.get(row.get("title"))
        if not k or k in out:
            continue
        cols = row.get("columns") or {}
        out[k] = [num((cols.get(y) or {}).get("value")) for y in years]
        out[f"{k}_cns"] = num((cols.get(cons[0]) or {}).get("value")) if cons else None
    return out


def last(series):
    return series[-1] if series else None


def cagr(series) -> float | None:
    """연평균 증가율(%). 처음과 마지막 값이 모두 양수일 때만 (적자→흑자는 계산하지 않음)"""
    vals = [v for v in (series or []) if v is not None]
    if len(vals) < 2 or vals[0] <= 0 or vals[-1] <= 0:
        return None
    return round(((vals[-1] / vals[0]) ** (1 / (len(vals) - 1)) - 1) * 100, 1)


def up_years(series) -> int:
    """가장 최근 해부터 거꾸로, 전년보다 늘어난 해가 연속 몇 번인지"""
    s = series or []
    n = 0
    for i in range(len(s) - 1, 0, -1):
        if s[i] is not None and s[i - 1] is not None and s[i] > s[i - 1]:
            n += 1
        else:
            break
    return n


def up_streak(closes: list) -> int:
    """최신순 종가 목록에서, 전날보다 올라 마감한 날이 연속 몇 일인지"""
    n = 0
    for i in range(len(closes) - 1):
        if closes[i] > closes[i + 1]:
            n += 1
        else:
            break
    return n


def size_of(cap: float) -> str:
    """시가총액 규모: 대형(1조 이상) · 중형(1,000억~1조) · 소형(1,000억 미만)"""
    return "large" if cap >= 1e12 else "mid" if cap >= 1e11 else "small"


def derive(base: dict, fin: dict, closes: list, flows: list) -> dict:
    """한 종목의 원자료 → 화면·조건에 쓰는 지표들 (값을 구할 수 없으면 None)"""
    price = base["price"]
    eps, bps, dps = last(fin.get("eps")), last(fin.get("bps")), last(fin.get("dps"))
    eps_cns = fin.get("eps_cns")
    ni = fin.get("ni") or []
    dps_series = [d or 0 for d in (fin.get("dps") or [])]
    out = {
        **base,
        "size": size_of(base["cap"]),
        "per": round(price / eps, 1) if eps and eps > 0 else None,
        "pbr": round(price / bps, 2) if bps and bps > 0 else None,
        "div_yield": round(dps / price * 100, 2) if dps and dps > 0 else 0.0,
        "payout": round(dps / eps * 100, 1) if dps and eps and eps > 0 else None,
        "roe": last(fin.get("roe")), "debt_ratio": last(fin.get("debt")), "op_margin": last(fin.get("opm")),
        "rev_growth": cagr(fin.get("rev")), "ni_growth": cagr(ni),
        "ni_up_years": up_years(ni), "dps_up_years": up_years(dps_series) if any(dps_series) else 0,
        "profit_years": sum(1 for v in ni if v is not None and v > 0), "years": len(fin.get("years") or []),
        "div_years": sum(1 for d in dps_series if d > 0),
        "eps_growth": round((eps_cns / eps - 1) * 100, 1) if eps and eps > 0 and eps_cns else None,
        "streak": up_streak(closes) if len(closes) >= 2 else None,
        "ret20": round((closes[0] / closes[min(20, len(closes) - 1)] - 1) * 100, 1) if len(closes) >= 6 else None,
    }
    last3 = (flows or [])[:3]
    out["both3"] = len(last3) == 3 and all(x["foreign"] > 0 and x["organ"] > 0 for x in last3)
    return out


# ───────────────────────────── 데이터 모으기 ─────────────────────────────

def list_all_stocks() -> list:
    """코스피·코스닥 전체 일반 주식 (시가총액 순 목록을 끝까지 넘겨 받음)"""
    rows = []
    for ex in ("KOSPI", "KOSDAQ"):
        page = 1
        while page <= 40:
            data = _get(f"{NAVER_M}/stocks/marketValue/{ex}?page={page}&pageSize={PAGE_MAX}")
            batch = data.get("stocks", [])
            for s in batch:
                name = s.get("stockName") or ""
                if s.get("stockEndType") != "stock" or not num(s.get("closePrice")) or EXCLUDE_NAME.search(name):
                    continue
                rows.append({"ticker": s["itemCode"], "name": name, "exchange": ex,
                             "price": num(s["closePrice"]), "change_rate": num(s.get("fluctuationsRatio")),
                             "cap": (num(s.get("marketValue")) or 0) * 1e8})
            if len(batch) < PAGE_MAX:
                break
            page += 1
    return rows


def _finance(code: str) -> dict:
    hit = _finance_cache.get(code)
    if hit and time.time() - hit[0] < FINANCE_TTL:
        return hit[1]
    parsed = parse_finance(_get(f"{NAVER_M}/stock/{code}/finance/annual"))
    _finance_cache[code] = (time.time(), parsed)
    return parsed


def load_universe() -> list:
    base = list_all_stocks()
    flow_set = {b["ticker"] for b in sorted(base, key=lambda b: b["cap"], reverse=True)[:FLOW_TOP]}

    def one(b):
        try:
            fin = _finance(b["ticker"])
        except Exception:
            fin = {}
        try:
            prices = _get(f"{NAVER_M}/stock/{b['ticker']}/price?pageSize=25&page=1")
            closes = [num(p.get("closePrice")) for p in prices if num(p.get("closePrice"))]
        except Exception:
            closes = []
        flows = []
        if b["ticker"] in flow_set:
            try:
                flows = flow_days(b["ticker"], 5)
            except Exception:
                pass
        return derive(b, fin, closes, flows)

    with ThreadPoolExecutor(12) as ex:
        return list(ex.map(one, base))


# ───────────────────────────── 카테고리 ─────────────────────────────

def _ok(v, lo=None, hi=None):
    """값이 있고 [lo, hi] 안에 있는지 (None이면 조건 불충족)"""
    return v is not None and (lo is None or v >= lo) and (hi is None or v <= hi)


# 열 정의: key → (제목, 표시 형식)  형식: price 원 · rate 등락률 · krw 금액 · pct 퍼센트 · x 배 · days 일 · years 년
COLUMNS = {
    "price": ("현재가", "price"), "change_rate": ("등락률", "rate"), "cap": ("시가총액", "krw"),
    "per": ("PER", "x"), "pbr": ("PBR", "x"), "roe": ("ROE", "pct"), "div_yield": ("배당수익률", "pct"),
    "payout": ("배당성향", "pct"), "eps_growth": ("내년 예상 EPS", "rate"), "streak": ("연속 상승", "days"),
    "ret20": ("20일 수익률", "rate"), "rev_growth": ("매출 성장(연)", "rate"), "ni_growth": ("순이익 성장(연)", "rate"),
    "op_margin": ("영업이익률", "pct"), "debt_ratio": ("부채비율", "pct"), "dps_up_years": ("배당 증가", "years"),
}

# 기본 정렬: 각 카테고리의 핵심 지표 순 (시가총액 순으로 하면 늘 대형주만 위에 와서)
SCREENS = [
    {"id": "small-growth", "title": "작지만 빠르게 크는 회사", "popular": True,
     "desc": "시가총액은 작지만 매출과 이익이 해마다 빠르게 늘고 있는 회사",
     "filters": ["시가총액 3,000억 이하", "매출 연평균 20% 이상 성장", "순이익 연평균 20% 이상 성장", "최근 결산 흑자"],
     "cols": ["price", "change_rate", "rev_growth", "ni_growth", "per", "cap"], "sort": ("rev_growth", "desc"),
     "pred": lambda s: s["cap"] <= 3e11 and _ok(s["rev_growth"], 20) and _ok(s["ni_growth"], 20) and _ok(s["per"], 0.1)},
    {"id": "growth-bargain", "title": "성장하는데 아직 싼 회사", "popular": True,
     "desc": "이익이 꾸준히 늘고 있는데 주가는 아직 이익에 비해 낮은 회사",
     "filters": ["매출 연평균 10% 이상 성장", "순이익 연평균 15% 이상 성장", "PER 15배 이하"],
     "cols": ["price", "change_rate", "per", "rev_growth", "ni_growth", "cap"], "sort": ("per", "asc"),
     "pred": lambda s: _ok(s["rev_growth"], 10) and _ok(s["ni_growth"], 15) and _ok(s["per"], 0.1, 15)},
    {"id": "under-10k", "title": "1만원 미만 알짜주", "popular": True,
     "desc": "한 주에 1만원이 안 되지만 3년 내내 흑자를 내고 빚도 적은 회사",
     "filters": ["주가 1만원 미만", "3년 연속 흑자", "PER 10배 이하", "부채비율 150% 이하"],
     "cols": ["price", "change_rate", "per", "pbr", "debt_ratio", "cap"], "sort": ("per", "asc"),
     "pred": lambda s: s["price"] < 10000 and s["years"] >= 3 and s["profit_years"] == s["years"]
                       and _ok(s["per"], 0.1, 10) and _ok(s["debt_ratio"], None, 150)},
    {"id": "below-book", "title": "자산보다 싸게 거래되는 회사", "desc": "회사가 가진 순자산보다 주가 총액이 낮고, 돈도 벌고 있는 회사",
     "filters": ["PBR 0.7배 이하", "3년 연속 흑자", "PER 10배 이하"],
     "cols": ["price", "change_rate", "pbr", "per", "roe", "cap"], "sort": ("pbr", "asc"),
     "pred": lambda s: _ok(s["pbr"], 0.01, 0.7) and s["years"] >= 3 and s["profit_years"] == s["years"] and _ok(s["per"], 0.1, 10)},
    {"id": "cash-cow", "title": "남는 장사 잘하는 회사", "desc": "많이 팔아서 많이 남기고, 빚은 적은 회사",
     "filters": ["ROE 15% 이상", "영업이익률 15% 이상", "부채비율 100% 이하"],
     "cols": ["price", "change_rate", "roe", "op_margin", "debt_ratio", "per"], "sort": ("roe", "desc"),
     "pred": lambda s: _ok(s["roe"], 15) and _ok(s["op_margin"], 15) and _ok(s["debt_ratio"], None, 100) and _ok(s["per"], 0.1)},
    {"id": "dividend", "title": "배당 꼬박꼬박", "popular": True, "desc": "3년 내내 배당을 줬고, 지금 사도 배당이 쏠쏠한 회사",
     "filters": ["배당수익률 4% 이상", "3년 연속 배당", "배당성향 80% 이하"],
     "cols": ["price", "change_rate", "div_yield", "payout", "dps_up_years", "cap"], "sort": ("div_yield", "desc"),
     "pred": lambda s: _ok(s["div_yield"], 4) and s["years"] >= 3 and s["div_years"] == s["years"] and _ok(s["payout"], 1, 80)},
    {"id": "dividend-growth", "title": "배당이 자라는 회사", "desc": "이익이 늘면서 배당금도 해마다 올리고 있는 회사",
     "filters": ["주당배당금 2년 연속 증가", "순이익 2년 연속 증가", "배당성향 50% 이하"],
     "cols": ["price", "change_rate", "div_yield", "dps_up_years", "ni_growth", "payout"], "sort": ("ni_growth", "desc"),
     "pred": lambda s: s["dps_up_years"] >= 2 and s["ni_up_years"] >= 2 and _ok(s["payout"], 1, 50)},
    {"id": "turnaround", "title": "실적 점프 예고", "desc": "증권사들이 내년 이익이 크게 늘 거라고 보는 회사",
     "filters": ["내년 예상 EPS 50% 이상 증가", "최근 결산 흑자"],
     "cols": ["price", "change_rate", "eps_growth", "per", "rev_growth", "cap"], "sort": ("eps_growth", "desc"),
     "pred": lambda s: _ok(s["eps_growth"], 50) and _ok(s["per"], 0.1)},
    {"id": "rebound", "title": "바닥 찍고 반등 중", "desc": "자산 대비 싸던 주가가 최근 한 달 사이 오르기 시작한 회사",
     "filters": ["PBR 1배 이하", "최근 20일 수익률 10% 이상"],
     "cols": ["price", "change_rate", "ret20", "pbr", "per", "cap"], "sort": ("ret20", "desc"),
     "pred": lambda s: _ok(s["pbr"], 0.01, 1) and _ok(s["ret20"], 10)},
    {"id": "momentum", "title": "상승 흐름 탄 종목", "desc": "며칠째 쉬지 않고 오르고 있는 종목",
     "filters": ["5거래일 이상 연속 상승"],
     "cols": ["price", "change_rate", "streak", "ret20", "per", "cap"], "sort": ("streak", "desc"),
     "pred": lambda s: _ok(s["streak"], 5)},
    {"id": "big-hands", "title": "큰손 동반 매수", "desc": "외국인과 기관이 사흘 내내 함께 사들인 종목",
     "filters": ["외국인·기관 3거래일 연속 동시 순매수", "시가총액 상위 600종목 중"],
     "cols": ["price", "change_rate", "ret20", "per", "roe", "cap"], "sort": ("cap", "desc"),
     "pred": lambda s: s["both3"]},
    {"id": "steady", "title": "흔들림 적은 우량주", "desc": "덩치가 크고, 꾸준히 벌고, 빚이 적고, 배당도 주는 회사",
     "filters": ["시가총액 5,000억 이상", "3년 연속 흑자", "ROE 8% 이상", "부채비율 100% 이하", "배당수익률 1% 이상"],
     "cols": ["price", "change_rate", "roe", "debt_ratio", "div_yield", "cap"], "sort": ("roe", "desc"),
     "pred": lambda s: s["cap"] >= 5e11 and s["years"] >= 3 and s["profit_years"] == s["years"]
                       and _ok(s["roe"], 8) and _ok(s["debt_ratio"], None, 100) and _ok(s["div_yield"], 1)},
]
SCREEN_BY_ID = {s["id"]: s for s in SCREENS}
ITEM_KEYS = ("price", "change_rate", "cap", "size", "per", "pbr", "roe", "div_yield", "payout", "eps_growth", "streak",
             "ret20", "rev_growth", "ni_growth", "op_margin", "debt_ratio", "dps_up_years",
             "years", "profit_years", "div_years")


def screen_list() -> list:
    return [{"id": s["id"], "title": s["title"], "desc": s["desc"], "popular": bool(s.get("popular")), "filters": s["filters"]}
            for s in SCREENS]


def apply_screen(universe: list, screen_id: str) -> dict:
    """조건에 맞는 종목 전부 (화면에서 규모·가격대로 나누고 열을 눌러 정렬할 수 있게 숫자 그대로 보냄)"""
    s = SCREEN_BY_ID[screen_id]
    key, direction = s["sort"]
    hits = [u for u in universe if s["pred"](u)]
    # 정렬 기준 값이 없는 종목은 맨 뒤
    hits.sort(key=lambda u: (u.get(key) is None, -(u.get(key) or 0) if direction == "desc" else (u.get(key) or 0)))
    cols = [{"key": k, "label": COLUMNS[k][0], "fmt": COLUMNS[k][1]} for k in s["cols"]]
    items = [{"ticker": u["ticker"], "name": u["name"], "exchange": u["exchange"], "cap_text": fmt_krw(u["cap"]),
              **{k: u.get(k) for k in ITEM_KEYS}} for u in hits]
    return {"id": s["id"], "title": s["title"], "desc": s["desc"], "filters": s["filters"], "columns": cols,
            "sort": {"key": key, "dir": direction}, "total": len(hits), "universe": len(universe), "items": items}


# ───────────────────────────── AI 선정 5종목 ─────────────────────────────

PICK_CANDIDATES = 30     # AI에게 보여 줄 후보 수 (화면 정렬 기준 위쪽부터)
PICK_COUNT = 5
PICK_MIN_CANDIDATES = 8  # 후보가 이보다 적으면 고르는 의미가 없어 AI를 부르지 않음


def filter_items(items: list, size: str = "all", exchange: str = "all", min_price=None, max_price=None) -> list:
    """화면의 규모·시장·한 주 가격 필터와 같은 기준으로 거름 (가격은 원)"""
    out = []
    for it in items:
        if size != "all" and it.get("size") != size:
            continue
        if exchange != "all" and it.get("exchange") != exchange:
            continue
        p = it.get("price")
        if min_price is not None and (p is None or p < min_price):
            continue
        if max_price is not None and (p is None or p > max_price):
            continue
        out.append(it)
    return out


def caution_flags(it: dict) -> list:
    """AI가 아니라 코드가 숫자로 붙이는 주의 표시. 조건에 맞아도 조심해서 볼 점"""
    flags = []
    if it.get("cap") is not None and it["cap"] < 1e11:
        flags.append("시가총액 1,000억 미만이라 거래가 적을 수 있어요")
    if it.get("ni_growth") is not None and it["ni_growth"] >= 100:
        flags.append("순이익 증가가 매우 커요. 적자 탈출 같은 기저효과일 수 있어요")
    if it.get("per") is not None and it["per"] < 2:
        flags.append("PER이 아주 낮아요. 일회성 이익일 수 있어요")
    if it.get("debt_ratio") is not None and it["debt_ratio"] > 150:
        flags.append("부채비율이 150%를 넘어요")
    if it.get("div_yield") is not None and it["div_yield"] > 10:
        flags.append("배당수익률이 매우 높아요. 계속 줄 수 있는지 확인이 필요해요")
    price_krw = it.get("price_krw", it.get("price"))           # 미국 종목은 달러 가격이라 원으로 바꾼 값으로 비교
    if price_krw is not None and price_krw < 1000:
        flags.append("주가가 1,000원 미만이라 등락이 클 수 있어요")
    return flags


def _f(v, suffix="", nd=1):
    return "-" if v is None else f"{v:.{nd}f}{suffix}"


def build_pick_prompt(title: str, desc: str, filters: list, candidates: list, basis: str | None = None) -> str:
    lines = []
    for i, c in enumerate(candidates, 1):
        price = c.get("price_text") or f"{c['price']:,.0f}원"
        lines.append(f"[{i}] {c['name']} | {price} | 시총 {c['cap_text']} | PER {_f(c.get('per'))} | PBR {_f(c.get('pbr'), nd=2)} | "
                     f"ROE {_f(c.get('roe'), '%')} | 매출성장(연) {_f(c.get('rev_growth'), '%')} | 순이익성장(연) {_f(c.get('ni_growth'), '%')} | "
                     f"영업이익률 {_f(c.get('op_margin'), '%')} | 부채비율 {_f(c.get('debt_ratio'), '%', 0)} | 배당수익률 {_f(c.get('div_yield'), '%')} | "
                     f"20일 {_f(c.get('ret20'), '%')}")
    return f"""카테고리: {title} — {desc}
이미 적용된 조건: {', '.join(filters)}

후보 {len(candidates)}개 (숫자는 {basis or '최근 3개 결산연도 실적과 현재 주가'}로 계산한 값, '-'는 값 없음):
{chr(10).join(lines)}

이 중 {PICK_COUNT}개를 골라 주세요.
- 숫자들이 서로 균형 잡힌 종목(예: 성장이 높으면서 부채가 낮고 PER이 과하지 않은 종목)을 우선하세요.
- 한 가지 숫자만 유난히 튀는 종목(기저효과로 보이는 성장률, 아주 작은 시가총액 등)은 피하세요.
- reason: 위 숫자만 근거로 한 줄(70자 이내). 숫자를 바꾸거나 없는 사실(업종, 뉴스, 전망)을 쓰지 마세요.
- risk: 이 종목에서 조심해서 볼 점 한 줄(50자 이내), 위 숫자에서 찾을 것.
- 오른다·내린다를 예측하거나 사라고 권하지 마세요.

반환 형식 (id는 후보 번호):
{{"picks": [{{"id": 1, "reason": "...", "risk": "..."}}]}}"""


def validate_picks(raw, candidates: list) -> list:
    """AI 응답을 후보 목록과 대조. 없는 번호·중복은 버리고 최대 5개, 주의 표시는 코드가 붙임"""
    out, seen = [], set()
    for p in (raw or {}).get("picks", []) if isinstance(raw, dict) else []:
        if not isinstance(p, dict):
            continue
        i = p.get("id")
        if not isinstance(i, int) or not (1 <= i <= len(candidates)) or i in seen:
            continue
        reason = p.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            continue
        seen.add(i)
        c = candidates[i - 1]
        risk = p.get("risk")
        out.append({"ticker": c["ticker"], "name": c["name"], "exchange": c["exchange"], "price": c["price"],
                    "price_text": c.get("price_text"), "market": c.get("market", "KR"),
                    "change_rate": c.get("change_rate"), "cap_text": c["cap_text"], "per": c.get("per"), "pbr": c.get("pbr"),
                    "roe": c.get("roe"), "rev_growth": c.get("rev_growth"), "ni_growth": c.get("ni_growth"),
                    "div_yield": c.get("div_yield"), "eps_growth": c.get("eps_growth"),
                    "reason": reason.strip()[:120], "risk": risk.strip()[:100] if isinstance(risk, str) else None,
                    "flags": caution_flags(c)})
        if len(out) == PICK_COUNT:
            break
    return out
