"""종목 한눈에 보기: 이미 모으는 재무 지표(style_helpers의 public_metrics)를 5개 축 1~5점으로 묶는다.

축: 성장 · 수익성 · 재무 안전 · 가격 부담(낮을수록 높은 점수) · 배당.
구간은 '넓게 통하는 어림 기준'이고 업종마다 맞지 않을 수 있다 (예: 은행은 부채비율이 원래 높음).
"""


def _band(v, cuts):
    """cuts = 5점·4점·3점·2점 경계 (큰 값이 좋은 지표). 그 아래는 1점. 값이 없으면 None"""
    if v is None:
        return None
    for score, cut in zip((5, 4, 3, 2), cuts):
        if v >= cut:
            return score
    return 1


def _band_low(v, cuts):
    """작은 값이 좋은 지표 (부채비율·PER·PBR). 0 이하(적자 PER 등)는 1점"""
    if v is None:
        return None
    if v <= 0:
        return 1
    for score, cut in zip((5, 4, 3, 2), cuts):
        if v <= cut:
            return score
    return 1


def _avg(*xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _fmt(v, unit="%"):
    return "-" if v is None else f"{v:,.1f}{unit}"


def scorecard(m: dict) -> list:
    g = m.get
    return [
        {"id": "growth", "label": "성장", "score": _avg(_band(g("rev_growth"), (20, 10, 5, 0)), _band(g("ni_growth"), (20, 10, 5, 0))),
         "detail": f"매출 성장 {_fmt(g('rev_growth'))} · 순이익 성장 {_fmt(g('ni_growth'))} (연평균)"},
        {"id": "profit", "label": "수익성", "score": _avg(_band(g("roe"), (20, 15, 10, 5)), _band(g("op_margin"), (20, 10, 5, 0))),
         "detail": f"ROE {_fmt(g('roe'))} · 영업이익률 {_fmt(g('op_margin'))}"},
        {"id": "safety", "label": "재무 안전", "score": _band_low(g("debt_ratio"), (50, 100, 150, 200)),
         "detail": f"부채비율 {_fmt(g('debt_ratio'))}"},
        {"id": "value", "label": "가격 부담", "score": _avg(_band_low(g("per"), (10, 15, 25, 40)), _band_low(g("pbr"), (1, 1.5, 3, 5))),
         "detail": f"PER {_fmt(g('per'), '배')} · PBR {_fmt(g('pbr'), '배')} (점수가 높을수록 싸요)"},
        {"id": "dividend", "label": "배당", "score": _band(g("div_yield"), (5, 3, 2, 0.01)),
         "detail": f"배당수익률 {_fmt(g('div_yield'))}"},
    ]
