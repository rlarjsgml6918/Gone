"""투자 스타일 헬퍼: 유명 투자자들의 공개된 투자 원칙을 '숫자로 확인할 수 있는 기준'으로 단순화해 종목을 점검한다.

중요: 실제 인물의 말이나 판단이 아니라, 널리 알려진 원칙(예: 버핏의 주주서한, 그레이엄의 《현명한 투자자》,
린치의 《월가의 영웅》, 오닐의 CAN SLIM, 그린블랫의 《주식시장을 이기는 마법의 공식》)의 핵심 아이디어를
우리가 구할 수 있는 지표로 옮긴 연습용 규칙이다. 책의 내용을 그대로 옮기지 않았고, 정성적 기준(사업 이해도, 경영진 등)은 빠져 있다.
기준마다 통과/미달/데이터 없음을 그대로 보여 주고, 판정과 안내 문구는 전부 코드가 정한다 (AI 호출 없음).
"""
import math
import re

from market_rank import NAVER_M, _get, num
from screener import _finance, derive, parse_finance  # noqa: F401  (parse_finance는 테스트에서도 씀)

CAP_MIN_KRW = 1e11          # 시가총액 1,000억 원


# ───────────────────────────── 지표 모으기 ─────────────────────────────

def clean_number(v):
    """numpy 숫자·NaN·무한대를 JSON으로 보낼 수 있는 값으로: 숫자는 float, 못 쓰는 값은 None"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def parse_hangul_money(text) -> float | None:
    """'1,139조 4,397억원' → 원 단위 숫자. 읽지 못하면 None"""
    if not isinstance(text, str):
        return None
    total, found = 0.0, False
    for amount, unit in re.findall(r"([\d,]+(?:\.\d+)?)\s*(조|억|만)", text):
        total += float(amount.replace(",", "")) * {"조": 1e12, "억": 1e8, "만": 1e4}[unit]
        found = True
    return total if found else None


def kr_metrics(code: str) -> dict:
    """국내 종목 지표: 연간 재무(최근 3년)와 현재가·52주 고가·20일선"""
    info = {t["code"]: t["value"] for t in _get(f"{NAVER_M}/stock/{code}/integration").get("totalInfos", [])}
    basic = _get(f"{NAVER_M}/stock/{code}/basic")
    price = num(basic.get("closePrice"))
    if not price:
        raise RuntimeError("현재가를 확인하지 못했어요.")
    try:
        prices = _get(f"{NAVER_M}/stock/{code}/price?pageSize=25&page=1")
        closes = [num(p.get("closePrice")) for p in prices if num(p.get("closePrice"))]
    except Exception:
        closes = []
    base = {"ticker": code, "name": basic.get("stockName") or code, "exchange": basic.get("stockExchangeType", {}).get("name") if isinstance(basic.get("stockExchangeType"), dict) else None,
            "price": price, "change_rate": num(basic.get("fluctuationsRatio")),
            "cap": parse_hangul_money(info.get("marketValue")) or 0.0}
    m = derive(base, _finance(code), closes, [])
    high52 = num(info.get("highPriceOf52Weeks"))
    m.update(market="KR", cap_krw=base["cap"], high52=high52,
             price_vs_high=round((price / high52 - 1) * 100, 1) if high52 else None,
             above_ma20=(closes[0] >= sum(closes[:20]) / 20) if len(closes) >= 20 else None)
    return finish(m)


def _cagr_of(values) -> float | None:
    vals = [clean_number(v) for v in values]
    vals = [v for v in vals if v is not None]
    if len(vals) < 2 or vals[0] <= 0 or vals[-1] <= 0:
        return None
    return round(((vals[-1] / vals[0]) ** (1 / (len(vals) - 1)) - 1) * 100, 1)


def us_metrics(symbol: str, fx: float) -> dict:
    """미국 종목 지표 (yfinance). 연간 손익계산서가 있으면 3~4년 성장률·흑자 햇수도 계산"""
    import yfinance as yf
    t = yf.Ticker(symbol)
    info = t.info or {}
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    if not price:
        raise RuntimeError("현재가를 확인하지 못했어요.")
    pct = lambda v: None if v is None else round(v * 100, 1)
    m = {"ticker": symbol, "name": info.get("shortName") or symbol, "market": "US", "price": float(price),
         "change_rate": info.get("regularMarketChangePercent"),
         "cap_krw": (info.get("marketCap") or 0) * fx,
         "per": info.get("trailingPE") if (info.get("trailingPE") or 0) > 0 else None,
         "pbr": info.get("priceToBook"), "roe": pct(info.get("returnOnEquity")),
         "debt_ratio": round(info["debtToEquity"], 1) if info.get("debtToEquity") is not None else None,
         "op_margin": pct(info.get("operatingMargins")),
         "div_yield": pct(info.get("trailingAnnualDividendYield")) or 0.0,
         "high52": info.get("fiftyTwoWeekHigh"), "fcf": info.get("freeCashflow"), "current_ratio": info.get("currentRatio")}
    eps, feps = info.get("trailingEps"), info.get("forwardEps")
    m["eps_growth"] = round((feps / eps - 1) * 100, 1) if eps and eps > 0 and feps else None
    m["price_vs_high"] = round((price / m["high52"] - 1) * 100, 1) if m["high52"] else None
    try:
        fin = t.income_stmt
        years = sorted(fin.columns)                                     # 오래된 해부터
        rev = [fin.loc["Total Revenue", c] if "Total Revenue" in fin.index else None for c in years]
        ni = [fin.loc["Net Income", c] if "Net Income" in fin.index else None for c in years]
        m["rev_growth"], m["ni_growth"] = _cagr_of(rev), _cagr_of(ni)
        known = [clean_number(v) for v in ni if clean_number(v) is not None]
        m["years"] = len(known)                                          # 순이익 값이 있는 해만
        m["profit_years"] = sum(1 for v in known if v > 0)
    except Exception:
        pass
    try:
        closes = list(t.history(period="2mo")["Close"].dropna())
        m["above_ma20"] = (closes[-1] >= sum(closes[-20:]) / 20) if len(closes) >= 20 else None
    except Exception:
        m["above_ma20"] = None
    for k in ("per", "pbr", "roe", "debt_ratio", "op_margin", "div_yield", "high52", "fcf", "current_ratio", "change_rate",
              "eps_growth", "price_vs_high", "rev_growth", "ni_growth", "cap_krw"):
        if k in m:
            m[k] = clean_number(m[k])
    return finish(m)


def finish(m: dict) -> dict:
    """파생 지표: 이익수익률(1/PER), PEG(PER÷이익 성장률). 값이 없으면 None으로 둠"""
    per, g = m.get("per"), m.get("ni_growth")
    m["earnings_yield"] = round(100 / per, 1) if per else None
    m["peg"] = round(per / g, 2) if per and g and g > 0 else None
    return m


# ───────────────────────────── 기준과 스타일 ─────────────────────────────
# 기준 한 개: (id, 질문 문구, 함수(m) → (통과 여부 True/False/None, 지금 값 글자), 꼭 통과해야 하는지)

def _fmt(v, suffix="", nd=1):
    return "—" if v is None else f"{v:.{nd}f}{suffix}"


def c_profit(m):
    y, p = m.get("years"), m.get("profit_years")
    if not y or p is None:
        return None, "—"
    return (p == y and y >= 3), f"{y}년 중 {p}년 흑자"


def c_le(key, limit, suffix="", nd=1, positive=False):
    def f(m):
        v = m.get(key)
        if v is None:
            return None, "—"
        return (v <= limit and (v > 0 or not positive)), _fmt(v, suffix, nd)
    return f


def c_ge(key, limit, suffix="", nd=1):
    def f(m):
        v = m.get(key)
        if v is None:
            return None, "—"
        return v >= limit, _fmt(v, suffix, nd)
    return f


def c_between(key, lo, hi, suffix="", nd=1):
    def f(m):
        v = m.get(key)
        if v is None:
            return None, "—"
        return lo <= v <= hi, _fmt(v, suffix, nd)
    return f


def c_per_pbr(m):
    per, pbr = m.get("per"), m.get("pbr")
    if per is None or pbr is None:
        return None, "—"
    return per * pbr <= 22.5, f"{per * pbr:.1f}"


def c_cap_min(m):
    c = m.get("cap_krw")
    if not c:
        return None, "—"
    return c >= CAP_MIN_KRW, _fmt(c / 1e8, "억원", 0)


def c_cap_max(limit):
    def f(m):
        c = m.get("cap_krw")
        if not c:
            return None, "—"
        return c <= limit, _fmt(c / 1e12, "조원")
    return f


def c_above_ma20(m):
    v = m.get("above_ma20")
    return (None, "—") if v is None else (v, "20일선 위" if v else "20일선 아래")


def c_dividend(m):
    v = m.get("div_yield")
    return (None, "—") if v is None else (v > 0, _fmt(v, "%", 2))


def c_growth_not_negative(m):
    g = m.get("ni_growth")
    if g is None:
        g = m.get("rev_growth")
    return (None, "—") if g is None else (g >= 0, _fmt(g, "%"))


STYLES = [
    {"id": "buffett", "name": "워런 버핏 스타일", "tagline": "좋은 회사를 적당한 가격에 사서 오래",
     "philosophy": "꾸준히 돈을 잘 벌고 빚이 적은 회사를, 너무 비싸지 않은 가격에 사서 오래 들고 간다는 아이디어를 숫자로 옮겼어요. 사업을 이해하는지, 경영진이 믿을 만한지 같은 정성적 판단은 직접 하셔야 해요.",
     "reference": "버핏의 주주서한 등 공개된 투자 원칙",
     "must": ["profit"],
     "checks": [("profit", "3년 내내 흑자예요", c_profit), ("roe", "ROE 15% 이상 (자기 돈으로 잘 벌어요)", c_ge("roe", 15, "%")),
                ("opm", "영업이익률 15% 이상 (남는 게 많아요)", c_ge("op_margin", 15, "%")),
                ("debt", "부채비율 100% 이하 (빚이 적어요)", c_le("debt_ratio", 100, "%", 0)),
                ("per", "PER 25배 이하 (너무 비싸지 않아요)", c_le("per", 25, "배", 1, positive=True)),
                ("growth", "이익(또는 매출)이 줄고 있지 않아요", c_growth_not_negative)],
     "howto": {"fit": "이 스타일이 보는 기준을 대부분 채웠어요. 단기 등락에 흔들리지 않고 오래 들고 갈 수 있는 회사인지, 사업은 이해되는지 직접 확인해 보세요.",
               "partial": "일부 기준이 아쉬워요. 미달 항목이 좋아지는지 지켜보고, 가격이 부담스러우면 내려올 때를 기다리는 쪽이에요.",
               "no": "이 스타일에서는 건너뛰는 쪽이에요. 꾸준한 수익성이나 재무 건전성 기준에서 멀어요."}},
    {"id": "graham", "name": "벤저민 그레이엄 스타일", "tagline": "싸고 안전한 방어적 투자",
     "philosophy": "회사 가치에 비해 싼 값에, 재무가 튼튼한 회사를 사서 손실 위험을 줄이는 아이디어예요. PER과 PBR이 모두 낮은지, 흑자와 배당이 이어졌는지를 봐요.",
     "reference": "《현명한 투자자》의 방어적 투자자 기준을 단순화",
     "must": ["profit"],
     "checks": [("profit", "3년 내내 흑자예요", c_profit), ("per", "PER 15배 이하", c_le("per", 15, "배", 1, positive=True)),
                ("pbr", "PBR 1.5배 이하", c_le("pbr", 1.5, "배", 2, positive=True)), ("perpbr", "PER × PBR 22.5 이하", c_per_pbr),
                ("div", "배당을 주고 있어요", c_dividend), ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)),
                ("grow", "이익(또는 매출)이 줄고 있지 않아요", c_growth_not_negative), ("cap", "시가총액 1,000억 이상 (너무 작지 않아요)", c_cap_min)],
     "howto": {"fit": "싸고 튼튼하다는 기준을 대부분 채웠어요. 싸 보이는 데는 이유가 있을 수 있으니 왜 싼지 확인하고, 한 종목에 몰리지 않게 나눠서 보는 쪽이에요.",
               "partial": "일부 기준이 아쉬워요. 가격이 더 내려오거나 재무가 좋아질 때까지 지켜보는 쪽이에요.",
               "no": "이 스타일에서는 건너뛰는 쪽이에요. 가격이 비싸거나 재무·이익 기준에서 멀어요."}},
    {"id": "lynch", "name": "피터 린치 스타일", "tagline": "이해할 수 있는 성장주를 합리적인 가격에",
     "philosophy": "이익이 빠르게 늘어나는데 성장 속도에 비해 주가가 비싸지 않은 회사를 찾는 아이디어예요. PEG(PER을 이익 성장률로 나눈 값)가 1 이하인 회사를 좋게 봐요.",
     "reference": "《월가의 영웅》의 성장주 접근을 단순화",
     "must": [],
     "checks": [("peg", "PEG 1 이하 (성장에 비해 싸요)", c_le("peg", 1, "", 2, positive=True)), ("ni", "이익이 연 15~40% 성장", c_between("ni_growth", 15, 40, "%")),
                ("rev", "매출이 연 10% 이상 성장", c_ge("rev_growth", 10, "%")), ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)),
                ("profit", "3년 내내 흑자예요", c_profit), ("cap", "시가총액 10조 이하 (더 클 여지가 있어요)", c_cap_max(1e13))],
     "howto": {"fit": "성장하면서 아직 비싸지 않다는 기준을 대부분 채웠어요. 이 성장이 왜 계속될 수 있는지(사업 이야기)를 직접 확인해 보세요.",
               "partial": "일부 기준이 아쉬워요. 성장이 이어지는지, 주가가 성장에 비해 부담스럽지 않은지 지켜보는 쪽이에요.",
               "no": "이 스타일에서는 건너뛰는 쪽이에요. 성장 속도나 가격이 기준과 맞지 않아요."}},
    {"id": "oneil", "name": "윌리엄 오닐 스타일 (CAN SLIM)", "tagline": "실적과 추세가 모두 좋은 주도주",
     "philosophy": "이익이 크게 늘고 있고, 주가도 이미 강한 흐름(신고가 근처)에 있는 종목을 고르는 아이디어예요. '싼 주식'이 아니라 '강한 주식'을 봐요. 거래량, 시장 방향, 기관 매수 같은 항목은 빠져 있어요.",
     "reference": "《최고의 주식 최고의 타이밍》의 CAN SLIM 기준을 단순화",
     "must": [],
     "checks": [("eps", "내년 예상 EPS 25% 이상 증가", c_ge("eps_growth", 25, "%")), ("ni", "이익이 연 25% 이상 성장", c_ge("ni_growth", 25, "%")),
                ("high", "52주 최고가의 15% 이내 (강한 흐름)", c_ge("price_vs_high", -15, "%")), ("ma", "주가가 20일선 위에 있어요", c_above_ma20),
                ("roe", "ROE 17% 이상", c_ge("roe", 17, "%"))],
     "howto": {"fit": "실적과 주가 흐름이 모두 강해요. 이 스타일은 흐름이 꺾이면(손절 기준) 빨리 정리하는 쪽이라, 어디까지 버틸지 미리 정해 두세요.",
               "partial": "일부 기준이 아쉬워요. 실적이나 주가 흐름이 더 확실해질 때까지 지켜보는 쪽이에요.",
               "no": "이 스타일에서는 건너뛰는 쪽이에요. 실적이나 주가 흐름이 강하지 않아요."}},
    {"id": "greenblatt", "name": "조엘 그린블랫 스타일 (마법공식)", "tagline": "잘 벌면서 싼 회사",
     "philosophy": "많이 남기는 회사(자본 대비 수익이 높음)를 이익에 비해 싼 가격에 사는 아이디어예요. 원래는 전체 종목 순위로 고르는데, 여기서는 ROE와 이익수익률(PER의 역수)이 기준 이상인지로 단순화했어요.",
     "reference": "《주식시장을 이기는 마법의 공식》을 단순화",
     "must": [],
     "checks": [("ey", "이익수익률 10% 이상 (PER 10배 이하)", c_ge("earnings_yield", 10, "%")), ("roe", "ROE 20% 이상", c_ge("roe", 20, "%")),
                ("profit", "3년 내내 흑자예요", c_profit), ("cap", "시가총액 1,000억 이상", c_cap_min)],
     "howto": {"fit": "잘 벌면서 싸다는 기준을 채웠어요. 일회성 이익으로 일시적으로 좋아 보이는 건 아닌지 확인해 보세요.",
               "partial": "일부 기준이 아쉬워요. 수익성이나 가격 중 하나가 부족해서 지켜보는 쪽이에요.",
               "no": "이 스타일에서는 건너뛰는 쪽이에요. 수익성이나 가격 기준에서 멀어요."}},
]
def c_fcf_positive(m):
    v = m.get("fcf")
    return (None, "—") if v is None else (v > 0, "잉여현금흐름 플러스" if v > 0 else "잉여현금흐름 마이너스")


def _style(id, name, tagline, philosophy, reference, checks, must=(), fit=""):
    """같은 모양의 규칙을 짧게 만들기 위한 도우미. 안내 문구는 공통 틀에 이 스타일만의 한 줄(fit)을 붙임"""
    return {"id": id, "name": name, "tagline": tagline, "philosophy": philosophy, "reference": reference,
            "must": list(must), "checks": checks,
            "howto": {"fit": f"이 스타일이 보는 기준을 대부분 채웠어요. {fit}".strip(),
                      "partial": "일부 기준이 아쉬워요. 미달 항목이 좋아지는지 지켜보는 쪽이에요.",
                      "no": "이 스타일에서는 건너뛰는 쪽이에요. 핵심 기준에서 멀어요."}}


# 아래는 널리 알려진 원칙의 핵심 아이디어를 구할 수 있는 숫자로만 옮긴 연습용 단순화예요. 정성적 판단(사업, 경영진 등)은 빠져 있어요.
STYLES += [
    _style("munger", "찰리 멍거 스타일", "훌륭한 회사를 공정한 가격에",
           "많이 남기고 빚이 거의 없는 훌륭한 회사를, 지나치게 비싸지 않은 가격에 사서 오래 가는 아이디어예요. 버핏 스타일보다 빚에 더 엄격해요.",
           "멍거의 공개된 강연과 발언에서 알려진 원칙",
           [("profit", "3년 내내 흑자예요", c_profit), ("roe", "ROE 15% 이상", c_ge("roe", 15, "%")),
            ("opm", "영업이익률 15% 이상", c_ge("op_margin", 15, "%")), ("debt", "부채비율 50% 이하 (빚이 거의 없어요)", c_le("debt_ratio", 50, "%", 0)),
            ("per", "PER 30배 이하", c_le("per", 30, "배", 1, positive=True))], must=["profit"],
           fit="사업이 앞으로도 오래 갈 수 있는지는 직접 확인해 보세요."),
    _style("klarman", "세스 클라먼 스타일", "잃지 않는 것을 먼저, 안전마진",
           "자산가치보다 싼 값에, 빚이 적고 현금을 버는 회사를 골라 손실 위험을 먼저 줄이는 아이디어예요.",
           "클라먼의 《안전마진》에서 알려진 원칙",
           [("profit", "3년 내내 흑자예요", c_profit), ("pbr", "PBR 1배 이하 (자산가치보다 싸요)", c_le("pbr", 1, "배", 2, positive=True)),
            ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)), ("fcf", "잉여현금흐름이 플러스예요", c_fcf_positive)], must=["profit"],
           fit="왜 이렇게 싼지(일시적인 문제인지)를 직접 확인해 보세요."),
    _style("templeton", "존 템플턴 스타일", "가장 비관적일 때의 싼 주식",
           "이익에 비해 주가가 아주 낮은 종목을 찾는 아이디어예요. 사람들이 외면할 때 싸게 나오는 경우가 많다고 봐요.",
           "템플턴의 공개된 투자 원칙(최대 비관 시점 매수)",
           [("per", "PER 10배 이하", c_le("per", 10, "배", 1, positive=True)), ("pbr", "PBR 1.2배 이하", c_le("pbr", 1.2, "배", 2, positive=True)),
            ("profit", "3년 내내 흑자예요", c_profit), ("cap", "시가총액 1,000억 이상", c_cap_min)],
           fit="싼 이유가 구조적인 문제인지 확인해 보세요."),
    _style("schloss", "월터 슐로스 스타일", "자산가치보다 싼 주식을 넓게",
           "자산에 비해 싸고 빚이 적으며 배당까지 주는 종목을 넓게 나눠 담는 단순한 아이디어예요.",
           "슐로스의 공개된 투자 원칙(자산가치 대비 저평가)",
           [("profit", "3년 내내 흑자예요", c_profit), ("pbr", "PBR 1배 이하", c_le("pbr", 1, "배", 2, positive=True)),
            ("debt", "부채비율 50% 이하", c_le("debt_ratio", 50, "%", 0)), ("div", "배당을 주고 있어요", c_dividend)], must=["profit"],
           fit="한 종목에 몰리지 않게 나눠서 보는 쪽이에요."),
    _style("fisher", "필립 피셔 스타일", "위대한 성장 기업을 오래",
           "매출과 이익이 꾸준히 늘고 이익률이 높은 성장 기업을 찾는 아이디어예요. 가격보다 기업의 질을 더 봐요.",
           "피셔의 《위대한 기업에 투자하라》 원칙을 단순화",
           [("rev", "매출이 연 10% 이상 성장", c_ge("rev_growth", 10, "%")), ("ni", "이익이 연 10% 이상 성장", c_ge("ni_growth", 10, "%")),
            ("opm", "영업이익률 15% 이상", c_ge("op_margin", 15, "%")), ("roe", "ROE 15% 이상", c_ge("roe", 15, "%")),
            ("profit", "3년 내내 흑자예요", c_profit)],
           fit="연구개발과 경영진의 질 같은 정성적인 부분은 직접 확인해 보세요."),
    _style("price", "토머스 로 프라이스 스타일", "오래 성장하는 기업을 장기 보유",
           "이익이 꾸준히 늘고 수익성이 좋은 기업을 오래 들고 가는 성장주 아이디어예요.",
           "프라이스의 공개된 성장주 투자 원칙",
           [("ni", "이익이 연 10% 이상 성장", c_ge("ni_growth", 10, "%")), ("roe", "ROE 15% 이상", c_ge("roe", 15, "%")),
            ("opm", "영업이익률 10% 이상", c_ge("op_margin", 10, "%")), ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)),
            ("profit", "3년 내내 흑자예요", c_profit)],
           fit="그 산업이 앞으로도 성장할지 직접 확인해 보세요."),
    _style("darvas", "니콜라스 다바스 스타일", "박스권을 뚫고 오르는 주식",
           "52주 신고가 근처에서 힘 있게 오르는 종목을 따라가는 추세 아이디어예요. 실적이 받쳐 주는지도 함께 봐요.",
           "다바스의 《나는 주식으로 250만 달러를 벌었다》의 박스 이론을 단순화",
           [("high", "52주 최고가의 5% 이내", c_ge("price_vs_high", -5, "%")), ("ma", "주가가 20일선 위에 있어요", c_above_ma20),
            ("rev", "매출이 늘고 있어요", c_ge("rev_growth", 0, "%")), ("profit", "3년 내내 흑자예요", c_profit)],
           fit="이 스타일은 흐름이 꺾이면 빨리 정리하는 쪽이라, 어디까지 버틸지 미리 정해 두세요."),
    _style("oshaughnessy", "제임스 오쇼너시 스타일", "싸면서 오르는 종목",
           "이익에 비해 싸면서 주가 흐름도 강한 종목을 고르는 가치와 모멘텀 결합 아이디어예요.",
           "오쇼너시의 《월가의 퀀트 투자 바이블》 접근을 단순화",
           [("per", "PER 20배 이하", c_le("per", 20, "배", 1, positive=True)), ("pbr", "PBR 3배 이하", c_le("pbr", 3, "배", 2, positive=True)),
            ("high", "52주 최고가의 20% 이내", c_ge("price_vs_high", -20, "%")), ("ma", "주가가 20일선 위에 있어요", c_above_ma20),
            ("profit", "3년 내내 흑자예요", c_profit)],
           fit="싸 보이는 이유가 일시적인 이익 때문은 아닌지 확인해 보세요."),
    _style("piotroski", "조지프 피오트로스키 스타일", "재무가 튼튼해지는 회사",
           "흑자이고, 이익이 늘고, 빚과 현금 사정이 안정적인 회사를 고르는 재무 건전성 아이디어예요. 원래는 9개 항목 점수인데 구할 수 있는 지표로 단순화했어요.",
           "피오트로스키의 F-Score 연구를 단순화",
           [("profit", "3년 내내 흑자예요", c_profit), ("ni", "이익이 줄고 있지 않아요", c_growth_not_negative),
            ("opm", "영업이익률이 플러스예요", c_ge("op_margin", 0.1, "%")), ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)),
            ("cr", "유동비율 1배 이상 (단기 빚을 갚을 수 있어요)", c_ge("current_ratio", 1, "배", 2)), ("fcf", "잉여현금흐름이 플러스예요", c_fcf_positive)],
           must=["profit"], fit="재무제표의 일회성 항목이 섞여 있지 않은지 확인해 보세요."),
    _style("siegel", "제러미 시겔 스타일", "배당을 주는 꾸준한 회사",
           "배당을 꾸준히 주고, 이익이 줄지 않으며, 너무 비싸지 않은 회사를 오래 보유하는 아이디어예요.",
           "시겔의 《주식에 장기투자하라》의 배당 성장주 접근을 단순화",
           [("div", "배당수익률 2% 이상", c_ge("div_yield", 2, "%", 2)), ("per", "PER 20배 이하", c_le("per", 20, "배", 1, positive=True)),
            ("ni", "이익이 줄고 있지 않아요", c_growth_not_negative), ("debt", "부채비율 100% 이하", c_le("debt_ratio", 100, "%", 0)),
            ("profit", "3년 내내 흑자예요", c_profit)],
           fit="배당이 이익에서 나오는 건지(지속 가능한지) 확인해 보세요."),
]
STYLE_BY_ID = {s["id"]: s for s in STYLES}
VERDICT_LABEL = {"fit": "후보로 살펴볼 만해요", "partial": "지켜보기", "no": "건너뛰기", "lack": "판단 어려움"}


def styles_catalog() -> list:
    """화면에 보여 줄 스타일 소개 (판정 함수는 빼고)"""
    return [{"id": s["id"], "name": s["name"], "tagline": s["tagline"], "philosophy": s["philosophy"],
             "reference": s["reference"], "criteria": [c[1] for c in s["checks"]]} for s in STYLES]


def evaluate(style_id: str, m: dict) -> dict:
    """한 종목을 한 스타일 기준으로 점검. 통과 비율로 판정하고, 꼭 통과해야 하는 기준이 미달이면 '지켜보기'까지만"""
    s = STYLE_BY_ID[style_id]
    checks, passed, counted = [], 0, 0
    failed_must = False
    for cid, label, fn, *_ in s["checks"]:
        ok, shown = fn(m)
        checks.append({"id": cid, "label": label, "ok": ok, "value": shown})
        if ok is not None:
            counted += 1
            passed += 1 if ok else 0
            if ok is False and cid in s["must"]:
                failed_must = True
    total = len(s["checks"])
    if counted < math.ceil(total / 2):
        verdict = "lack"
    else:
        rate = passed / counted
        verdict = "fit" if rate >= 0.8 else "partial" if rate >= 0.5 else "no"
        if failed_must and verdict == "fit":
            verdict = "partial"
    howto = (s["howto"].get(verdict) if verdict != "lack"
             else "필요한 재무 정보가 부족해서 이 스타일로는 판단하지 않았어요.")
    return {"id": s["id"], "name": s["name"], "verdict": verdict, "label": VERDICT_LABEL[verdict],
            "action": howto, "passed": passed, "counted": counted, "total": total, "checks": checks,
            "failed": [c["label"] for c in checks if c["ok"] is False]}


def evaluate_many(style_ids: list, m: dict) -> list:
    return [evaluate(sid, m) for sid in style_ids if sid in STYLE_BY_ID]


METRIC_KEYS = ("price", "change_rate", "cap_krw", "per", "pbr", "roe", "debt_ratio", "op_margin", "rev_growth", "ni_growth",
               "eps_growth", "div_yield", "price_vs_high", "peg", "earnings_yield", "profit_years", "years")


def public_metrics(m: dict) -> dict:
    return {k: clean_number(m.get(k)) for k in METRIC_KEYS}


# ───────────────────────────── 추천 거르기: 켜 둔 스타일을 '전부' 합격한 종목만 ─────────────────────────────

def all_fit(results: list) -> bool:
    """추천 거르기용 '전부 합격': 켜 둔 스타일이 하나 이상이고, 모든 스타일이 '후보로 살펴볼 만해요(fit)'이면서
    **미달한 기준이 하나도 없을 때만** True. (스타일 판정 자체는 기준의 80%만 통과해도 fit이지만, 여기서는 그보다 엄격함)
    판단 어려움·지켜보기·건너뛰기가 하나라도 있으면 False. 값이 없어 확인 못 한 기준은 미달로 치지 않고 화면에 '정보 없음'으로 보임"""
    return bool(results) and all(r["verdict"] == "fit" and not r["failed"] for r in results)


def metrics_from_item(it: dict) -> dict:
    """주식 카테고리 결과 항목(screener.apply_screen의 items) → 스타일 판정용 지표.
    52주 고가·20일선 같은 값은 없으니 그 기준은 '정보 없음'으로 처리됨"""
    m = dict(it)
    m["cap_krw"] = it.get("cap")
    return finish(m)


def gate_summary(results: list) -> list:
    """화면에 보여 줄 스타일별 결과 요약 (기준 목록은 빼고)"""
    return [{"id": r["id"], "name": r["name"], "verdict": r["verdict"], "label": r["label"], "passed": r["passed"],
             "counted": r["counted"], "total": r["total"]} for r in results]


def split_style_gate(items: list, style_ids: list, get_metrics) -> tuple:
    """items를 (전부 합격한 것, 탈락한 것)으로 나눔. 둘 다 style_results를 붙이고, 탈락한 것에는 미달 기준(missing)도 붙임.
    get_metrics(item) → 지표 dict, 못 구하면 None(그 종목은 확인할 수 없으니 둘 다에서 제외)"""
    kept, rejected = [], []
    for it in items:
        m = get_metrics(it)
        if m is None:
            continue
        results = evaluate_many(style_ids, m)
        summary = gate_summary(results)
        if all_fit(results):
            kept.append({**it, "style_results": summary})
        else:
            # 미달한 기준을 스타일별로 모음 (미달 기준은 없는데 판정이 fit이 아닌 경우(정보 부족 등)는 판정 이름을 대신 적음)
            missing = [f"{r['name']}: {label}" for r in results
                       for label in (r["failed"][:2] or ([] if r["verdict"] == "fit" else [r["label"]]))]
            ratio = sum(r["passed"] for r in results) / max(1, sum(r["counted"] for r in results))
            rejected.append({**it, "style_results": summary, "missing": missing[:4], "pass_ratio": round(ratio, 2)})
    return kept, rejected


def apply_style_gate(items: list, style_ids: list, get_metrics) -> list:
    """items 중 켜 둔 스타일을 전부 통과한 것만 돌려줌 (split_style_gate의 합격 쪽)"""
    return split_style_gate(items, style_ids, get_metrics)[0]


def near_misses(rejected: list, name_key: str = "name", n: int = 3) -> list:
    """탈락한 종목 중 기준을 가장 많이 채운 n개와, 무엇이 모자란지 (빈 결과일 때 이유를 알려 주는 용도)"""
    top = sorted(rejected, key=lambda r: -r.get("pass_ratio", 0))[:n]
    return [{"ticker": r.get("ticker"), "name": r.get(name_key) or r.get("name") or r.get("display_name"),
             "pass_ratio": r.get("pass_ratio"), "missing": r.get("missing", [])} for r in top]


def rule_reason(it: dict) -> str:
    """AI를 쓰지 않을 때(스타일 필터로 후보가 적을 때) 보여 줄 한 줄 이유: 실제 숫자만"""
    parts = []
    if it.get("per") is not None:
        parts.append(f"PER {it['per']:.1f}배")
    if it.get("roe") is not None:
        parts.append(f"ROE {it['roe']:.1f}%")
    if it.get("rev_growth") is not None:
        parts.append(f"매출 성장 {it['rev_growth']:+.1f}%")
    if it.get("debt_ratio") is not None:
        parts.append(f"부채비율 {it['debt_ratio']:.0f}%")
    return (" · ".join(parts) + " — " if parts else "") + "켜 둔 투자 스타일 기준을 모두 통과했어요"
