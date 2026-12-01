"""포털 화면용 보조 기능: AI 주식 교육 주제·강의, 증시 휴장 캘린더, 티커로 시장 판별.

네트워크가 필요한 부분(AI 호출)은 lesson_prompt로 프롬프트만 만들고, 호출은 main.py가 한다.
"""
import calendar
import datetime as dt
import re

from market_clock import (KR_FIRST_DAY_OPEN, MARKETS, US_EARLY_CLOSE, US_EARLY_CLOSE_TIME,
                          _first_trading_day_of_year, _holidays)

# 교육 주제: (분류, id, 제목, 한 줄 소개). 목록에 없는 주제는 AI에 보내지 않음 (프롬프트 주입 방지)
EDU_TOPICS = [
    ("basic", "stock", "주식이란 무엇인가요?", "주식을 산다는 것, 주가가 움직이는 이유"),
    ("basic", "order", "호가와 주문 방식", "시장가·지정가 주문, 호가창 읽는 법"),
    ("basic", "market-hours", "장 시간과 시간외 거래", "정규장·프리마켓·애프터마켓, 휴장일"),
    ("basic", "index-etf", "지수와 ETF", "코스피·S&P500, ETF로 분산 투자하기"),
    ("analysis", "per-pbr", "PER·PBR·ROE 읽는 법", "싸다·비싸다를 숫자로 가늠하는 법"),
    ("analysis", "chart", "차트와 이동평균선", "캔들, 거래량, 20일선이 말해 주는 것"),
    ("analysis", "rsi", "RSI와 과매수·과매도", "신호가 뜬 뒤 실제로 어땠는지 보는 법"),
    ("analysis", "earnings", "실적 발표 읽는 법", "매출·영업이익, 시장 기대치와 비교하기"),
    ("analysis", "news", "뉴스는 주가에 이미 반영됐을까?", "호재 뉴스를 대하는 올바른 태도"),
    ("risk", "diversify", "분산 투자와 비중 조절", "한 종목에 몰빵하지 않는 이유"),
    ("risk", "stoploss", "손절과 목표 수익률", "미리 정해 두는 매도 기준"),
    ("risk", "fx", "환율과 해외 주식", "원·달러 환율이 내 수익에 미치는 영향"),
    ("risk", "tax-fee", "세금과 수수료", "양도세·배당세·거래 수수료 기본"),
    ("app", "app-signals", "이 앱의 차트 신호 읽는 법", "신호가 떴을 때 과거 성적을 함께 보는 이유"),
    ("app", "app-analysis", "AI 종합 분석 활용법", "호재 뉴스 성적표와 예상 가격 범위 이해하기"),
    ("app", "app-13f", "13F·의원 거래 공시 읽는 법", "공시가 늦게 나오는 이유와 한계"),
]
EDU_GROUPS = [("basic", "기초"), ("analysis", "분석"), ("risk", "위험 관리"), ("app", "이 앱 사용법")]
EDU_BY_ID = {t[1]: t for t in EDU_TOPICS}


def edu_topics() -> dict:
    return {"groups": [{"id": g, "title": gt,
                        "topics": [{"id": t[1], "title": t[2], "summary": t[3]} for t in EDU_TOPICS if t[0] == g]}
                       for g, gt in EDU_GROUPS]}


LESSON_SYSTEM = ("당신은 주식을 처음 접하는 한국인에게 알려 주는 친절한 교육자입니다. 쉬운 한국어로, 전문 용어는 처음 나올 때 풀어 쓰세요. "
                 "특정 종목의 매수·매도를 권하거나 수익을 약속하지 마세요. 확실하지 않은 숫자(세율 등)는 단정하지 말고 "
                 "'제도는 바뀔 수 있으니 확인하세요'라고 덧붙이세요. 유효한 JSON만 출력하세요.")


def lesson_prompt(topic_id: str) -> str:
    _, _, title, summary = EDU_BY_ID[topic_id]
    return f"""주제: {title} ({summary})

초보자용 짧은 강의를 만들어 주세요.
- intro: 이 주제가 왜 중요한지 2문장
- sections: 3~4개. 각 {{"title": "...", "body": "2~4문장", "example": "구체적인 예시 1문장(가상의 숫자 사용 가능, 실제 종목 추천 금지)"}}
- mistakes: 초보가 흔히 하는 실수 2~3개 (각 한 문장)
- quiz: 2문제. 각 {{"q": "...", "choices": ["...", "...", "..."], "answer": 정답 인덱스(0부터), "why": "한 문장 해설"}}
- caution: 한 문장 주의사항

반환 형식:
{{"intro": "...", "sections": [...], "mistakes": ["..."], "quiz": [...], "caution": "..."}}"""


def clean_lesson(data) -> dict | None:
    """AI 응답을 화면에 안전한 모양으로 정리. 형식이 크게 어긋나면 None"""
    if not isinstance(data, dict):
        return None
    s = lambda v, n=600: v.strip()[:n] if isinstance(v, str) else ""
    sections = [{"title": s(x.get("title"), 80), "body": s(x.get("body")), "example": s(x.get("example"), 300)}
                for x in (data.get("sections") or []) if isinstance(x, dict) and s(x.get("body"))][:5]
    if not sections:
        return None
    quiz = []
    for x in data.get("quiz") or []:
        if not isinstance(x, dict) or not isinstance(x.get("choices"), list):
            continue
        choices = [s(c, 120) for c in x["choices"] if s(c, 120)][:4]
        ans = x.get("answer")
        if len(choices) >= 2 and isinstance(ans, int) and 0 <= ans < len(choices) and s(x.get("q"), 200):
            quiz.append({"q": s(x.get("q"), 200), "choices": choices, "answer": ans, "why": s(x.get("why"), 300)})
    return {"intro": s(data.get("intro")), "sections": sections,
            "mistakes": [s(m, 200) for m in (data.get("mistakes") or []) if s(m, 200)][:4],
            "quiz": quiz[:3], "caution": s(data.get("caution"), 300)}


def calendar_month(year: int, month: int) -> dict:
    """그 달의 한국·미국 증시 휴장일·조기 폐장·늦은 개장 (휴일 라이브러리 + trader-scanner 조기 폐장일)"""
    last = calendar.monthrange(year, month)[1]
    events = []
    for market in ("KR", "US"):
        hol = _holidays(market, year)
        for day in range(1, last + 1):
            d = dt.date(year, month, day)
            if d.weekday() >= 5:
                continue   # 주말은 어차피 쉬는 날이라 표시하지 않음
            if d in hol:
                events.append({"date": d.isoformat(), "market": market, "kind": "holiday", "name": hol[d], "text": "휴장"})
            elif market == "US" and d.isoformat() in US_EARLY_CLOSE:
                events.append({"date": d.isoformat(), "market": market, "kind": "early",
                               "name": US_EARLY_CLOSE[d.isoformat()],
                               "text": f"{US_EARLY_CLOSE_TIME.strftime('%H:%M')} 조기 폐장"})
            elif market == "KR" and d == _first_trading_day_of_year("KR", year):
                events.append({"date": d.isoformat(), "market": market, "kind": "late",
                               "name": "새해 첫 거래일", "text": f"{KR_FIRST_DAY_OPEN.strftime('%H:%M')} 개장"})
    return {"year": year, "month": month, "events": sorted(events, key=lambda e: (e["date"], e["market"])),
            "sessions": {k: f"{v['open'].strftime('%H:%M')}–{v['close'].strftime('%H:%M')} ({v['tz_label']})"
                         for k, v in MARKETS.items()}}


def market_of(ticker: str) -> str | None:
    """티커 문자열로 시장 판별: 6자리 숫자 = 한국, 영문 = 미국, 그 외 None"""
    t = (ticker or "").strip().upper()
    if re.fullmatch(r"\d{6}", t):
        return "KR"
    if re.fullmatch(r"[A-Z][A-Z.\-]{0,6}", t):
        return "US"
    return None
