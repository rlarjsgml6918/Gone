# main.py
import asyncio
import copy
import json
import time
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from news_ai_vibe import (get_news_titles, analyze_trends_with_ai, get_market_news, pick_today_stocks,
                          get_stock_news, summarize_stock_news, recommend_related_stocks)
from contextlib import asynccontextmanager
from chart_signals import SIGNAL_INFO
from congress_trades import get_congress_trades
from stock_price import (enrich_categories_with_price, get_stock_price, resolve_detail_target,
                         get_price_series, get_quote_and_stats, VALID_PERIODS,
                         get_exchange_rates, get_domestic_heatmap, get_us_heatmap, get_chart_signals)


@asynccontextmanager
async def lifespan(_app):
    # 서버가 뜨자마자 메인 대시보드 데이터를 미리 계산해 두어 첫 화면을 빠르게
    tasks = [asyncio.create_task(market_overview()), asyncio.create_task(congress_trades_api())]
    yield
    for task in tasks:
        task.cancel()

app = FastAPI(title="Geoni's Stock Vibe API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 💡 키워드별 AI 분석 결과(주가 제외)를 기억해 두는 메모리 캐시.
#    주가는 매 요청마다 새로 조회해서 실시간성을 유지합니다.
search_cache = {}

BUSY_MSG = "현재 AI 서버에 사용자가 많아 지연되고 있습니다. 잠시 후 다시 시도해주세요."


def clean_analysis(parsed) -> dict | None:
    """AI 응답을 검증하고, 종목이 없는 카테고리는 제외합니다.
    쓸 수 있는 카테고리가 하나도 없으면 None을 반환합니다."""
    if not isinstance(parsed, dict):
        return None

    valid_categories = []
    for cat in parsed.get("categories") or []:
        stocks = cat.get("stocks") if isinstance(cat, dict) else None
        if isinstance(stocks, list) and len(stocks) > 0:
            valid_categories.append(cat)
        else:
            name = cat.get("category_name", "Unknown") if isinstance(cat, dict) else "Unknown"
            print(f"⚠️ 종목이 없는 카테고리 제외: {name}")

    if not valid_categories:
        return None

    return {
        "trend_summary": parsed.get("trend_summary", []),
        "categories": valid_categories,
    }


def hide_unverified_stocks(categories: list) -> list:
    """주가를 못 찾은 종목(= AI가 지어냈거나 확인 불가한 종목)을 빼고,
    종목이 하나도 안 남은 카테고리도 뺍니다."""
    kept = []
    for cat in categories:
        verified = [s for s in cat["stocks"] if s.get("current_price") is not None]
        hidden = [s.get("company_name") for s in cat["stocks"] if s.get("current_price") is None]
        if hidden:
            print(f"🙈 확인 불가 종목 숨김 [{cat.get('category_name')}]: {', '.join(map(str, hidden))}")
        if verified:
            kept.append({**cat, "stocks": verified})
    return kept


@app.get("/api/analyze")
async def analyze_keyword(keyword: str = "AI 안경"):
    keyword = keyword.strip()
    if not keyword:
        return {"error": "검색할 키워드를 입력해주세요."}

    if keyword in search_cache:
        # ⚡ 캐시 적중: AI 호출 없이 저장된 분석 결과 사용
        print(f"⚡ [캐시 적중] '{keyword}'")
        analysis = search_cache[keyword]
    else:
        print(f"🌐 '{keyword}' 새로운 분석 요청")
        try:
            news_data = await get_news_titles(keyword, count=5)
            if not news_data:
                return {"error": "뉴스를 가져오지 못했습니다."}

            ai_result = await analyze_trends_with_ai(keyword, news_data)
        except ValueError:
            return {"error": "AI 응답 형식이 올바르지 않습니다. 다시 시도해주세요."}
        except asyncio.TimeoutError:
            return {"error": BUSY_MSG}
        except Exception as e:
            msg = str(e)
            if "429" in msg or "quota" in msg.lower() or "rate limit" in msg.lower():
                return {"error": "API 사용 한도가 초과되었습니다. 잠시 후 다시 시도해주세요."}
            if "503" in msg or "타임아웃" in msg or "High demand" in msg:
                return {"error": BUSY_MSG}
            return {"error": f"분석 중 에러가 발생했습니다: {msg}"}

        analysis = clean_analysis(ai_result)
        if analysis is None:
            return {"error": "AI가 분석한 수혜주 카테고리가 없습니다. 다른 키워드로 시도해주세요."}

        # 💡 검증을 통과한(필터링된) 결과만 캐시에 저장
        search_cache[keyword] = analysis

    # 캐시 원본이 주가 정보로 오염되지 않도록 복사본에 주가를 붙임
    result = copy.deepcopy(analysis)
    result["categories"] = await enrich_categories_with_price(result["categories"])

    # 💡 실존 여부를 확인할 수 없는 종목(주가 조회 실패)은 화면에서 숨김
    result["categories"] = hide_unverified_stocks(result["categories"])
    if not result["categories"]:
        return {"error": "AI가 추천한 종목을 실제 상장 종목에서 찾지 못했습니다. 다른 키워드로 시도해주세요."}

    # 📈 실존 확인된 종목마다 차트 신호(20일 신고가 돌파·20일선 회복·과매도 등) 첨부
    await attach_chart_signals(result["categories"])

    return {
        "keyword": keyword,
        "ai_analysis": json.dumps(result, ensure_ascii=False),
    }


# ──────────────────────────────────────────────────────────────
# 종목 상세 API
# ──────────────────────────────────────────────────────────────
class TTLCache:
    """아주 단순한 메모리 TTL 캐시 (서버 재시작 시 초기화)"""
    def __init__(self):
        self._data = {}

    def get(self, key):
        item = self._data.get(key)
        if item and item[0] > time.time():
            return item[1]
        self._data.pop(key, None)
        return None

    def set(self, key, value, ttl: int):
        self._data[key] = (time.time() + ttl, value)
        return value


detail_cache = TTLCache()
TTL_TARGET = 60 * 60       # 종목 이름 확인: 1시간
TTL_QUOTE = 60             # 현재가·지표: 1분
TTL_SERIES_INTRADAY = 120  # 1일·5일 차트: 2분
TTL_SERIES_DAILY = 600     # 1개월 이상 차트: 10분
TTL_INSIGHTS = 900         # 뉴스·AI 요약·관련주: 15분
TTL_SIGNALS = 600          # 차트 신호(완성된 일봉 기준): 10분


async def _cached(key, ttl, func, *args):
    """동기 함수를 스레드에서 실행하고 결과를 캐시"""
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    return detail_cache.set(key, await asyncio.to_thread(func, *args), ttl)


async def _market_section(target: dict, period: str) -> dict:
    code = target["code"]
    series_ttl = TTL_SERIES_INTRADAY if period in ("1d", "5d") else TTL_SERIES_DAILY
    qs, chart, signals = await asyncio.gather(
        _cached(("quote", code), TTL_QUOTE, get_quote_and_stats, target),
        _cached(("series", code, period), series_ttl, get_price_series, target, period),
        _cached(("signals", code), TTL_SIGNALS, get_chart_signals, code, target["market"]),
    )
    series = chart["series"]
    # 기준선: 1일 차트는 전일 종가, 그 외 기간은 기간 시작가 (구글 파이낸스와 동일한 방식)
    if period == "1d":
        baseline, baseline_label = qs["stats"]["prev_close"], "전일 종가"
    else:
        baseline, baseline_label = (series[0]["price"] if series else None), "기간 시작가"
    return {
        "quote": qs["quote"], "stats": qs["stats"], "chart_signals": signals,
        "signal_rules": [{"key": k, "label": v["label"], "desc": v["desc"]} for k, v in SIGNAL_INFO.items()],
        "series": series, "intraday": chart["intraday"],
        "baseline": baseline, "baseline_label": baseline_label,
    }


RELATED_COUNT = 4
RELATED_MAX_ATTEMPTS = 3


async def _related_section(target: dict) -> list:
    """AI가 추천한 관련주 중 실존 확인된 종목만 최대 4개.
    AI가 가끔 존재하지 않는 종목명만 내놓기 때문에, 부족하면 이미 시도한 이름을 빼고 다시 요청합니다."""
    related, tried = [], set()
    for attempt in range(1, RELATED_MAX_ATTEMPTS + 1):
        try:
            candidates = await recommend_related_stocks(
                target["display_name"], target["code"], target["market"], exclude=sorted(tried))
        except Exception as e:
            print(f"⚠️ 관련주 추천 실패 ({attempt}회차): {e}")
            continue
        candidates = [c for c in candidates if c["company_name"] not in tried]
        tried.update(c["company_name"] for c in candidates)
        prices = await asyncio.gather(
            *(asyncio.to_thread(get_stock_price, c["company_name"]) for c in candidates), return_exceptions=True)
        for cand, p in zip(candidates, prices):
            # 실존 확인(주가 조회 성공)된 종목만, 기준 종목 자신·중복은 제외
            if isinstance(p, Exception) or p.get("current_price") is None or p.get("ticker") == target["code"]:
                continue
            if any(r["ticker"] == p["ticker"] for r in related):
                continue
            related.append({
                "display_name": p["company_name"], "ticker": p["ticker"], "market": p["market"],
                "price_text": p["price_text"], "change_rate": p["change_rate"], "change_text": p["change_text"],
                "reason": cand.get("reason"),
            })
        if len(related) >= RELATED_COUNT:
            break
        print(f"🔁 관련주 실존 확인 {len(related)}개뿐 → 재요청 ({attempt}/{RELATED_MAX_ATTEMPTS})")
    return related[:RELATED_COUNT]


async def _news_section(target: dict) -> dict:
    articles = await get_stock_news(target["ko_name"], target["code"])
    summary = None
    if articles:
        try:
            summary = await summarize_stock_news(target["display_name"], articles)
        except Exception as e:
            print(f"⚠️ 뉴스 요약 실패: {e}")
    return {"news_summary": summary, "articles": articles}


async def _insights_section(target: dict) -> dict:
    # 관련주와 뉴스는 따로 캐시: 한쪽만 실패해도 실패한 쪽은 다음 요청에서 다시 시도
    related_key, news_key = ("related", target["code"]), ("news", target["code"])
    related, news = detail_cache.get(related_key), detail_cache.get(news_key)

    async def load_related():
        result = await _related_section(target)
        if result:  # 빈 결과는 캐시하지 않음
            detail_cache.set(related_key, result, TTL_INSIGHTS)
        return result

    async def load_news():
        result = await _news_section(target)
        if result["articles"]:
            detail_cache.set(news_key, result, TTL_INSIGHTS)
        return result

    related, news = await asyncio.gather(
        asyncio.sleep(0, related) if related is not None else load_related(),
        asyncio.sleep(0, news) if news is not None else load_news(),
    )
    return {"related": related, **news}


@app.get("/api/stock/detail")
async def stock_detail(ticker: str = "", name: str = "", period: str = "1m", include: str = "all"):
    """종목 상세 정보.
    include: all(전체) | market(시세·차트·지표만) | insights(관련주·뉴스·AI요약만)
    프론트엔드는 market과 insights를 동시에 요청해서 차트를 먼저 보여줍니다."""
    period = period.lower()
    if period not in VALID_PERIODS:
        return {"error": f"period는 {', '.join(VALID_PERIODS)} 중 하나여야 합니다."}
    if include not in ("all", "market", "insights"):
        return {"error": "include는 all, market, insights 중 하나여야 합니다."}
    if not ticker.strip() and not name.strip():
        return {"error": "ticker 또는 name이 필요합니다."}

    target_key = ("target", ticker.strip().upper(), name.strip())
    target = detail_cache.get(target_key)
    if target is None:
        target = await asyncio.to_thread(resolve_detail_target, ticker, name)
        if target is None:
            return {"error": "종목을 찾을 수 없습니다."}
        detail_cache.set(target_key, target, TTL_TARGET)

    result = {
        "ticker": target["code"], "market": target["market"],
        "display_name": target["display_name"], "ko_name": target["ko_name"], "en_name": target["en_name"],
        "period": period,
    }
    tasks = []
    if include in ("all", "market"):
        tasks.append(_market_section(target, period))
    if include in ("all", "insights"):
        tasks.append(_insights_section(target))
    for part in await asyncio.gather(*tasks):
        result.update(part)
    return result


# ──────────────────────────────────────────────────────────────
# 메인 대시보드 API: 실시간 환율 + 증시 섹터 히트맵
# ──────────────────────────────────────────────────────────────
TTL_MARKET = 240                      # 4분
_market_last_good = {}                # 갱신 실패 시 보여줄 마지막 정상 데이터
_market_locks = {}                    # 같은 데이터를 동시에 여러 번 계산하지 않도록


async def _market_part(key: str, func, ttl: int = TTL_MARKET):
    """캐시 → (없으면) 계산. 계산이 실패하면 마지막 정상 데이터를 stale 표시와 함께 반환"""
    hit = detail_cache.get(("market", key))
    if hit is not None:
        return hit
    lock = _market_locks.setdefault(key, asyncio.Lock())
    async with lock:
        hit = detail_cache.get(("market", key))   # 기다리는 동안 다른 요청이 채웠을 수 있음
        if hit is not None:
            return hit
        try:
            # 동기 함수는 스레드에서, async 함수는 그대로 실행
            data = await func() if asyncio.iscoroutinefunction(func) else await asyncio.to_thread(func)
            part = {"data": data, "stale": False, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            _market_last_good[key] = part
            return detail_cache.set(("market", key), part, ttl)
        except Exception as e:
            print(f"⚠️ 시장 데이터 갱신 실패({key}): {e}")
            last = _market_last_good.get(key)
            return {**last, "stale": True} if last else {"data": None, "stale": True, "updated_at": None,
                                                         "error": "시장 데이터를 불러오지 못했습니다."}


@app.get("/api/market/overview")
async def market_overview():
    """메인 화면 대시보드: 환율 6종 + 국내/미국 섹터 히트맵"""
    fx, domestic, us = await asyncio.gather(
        _market_part("fx", get_exchange_rates),
        _market_part("domestic", get_domestic_heatmap),
        _market_part("us", get_us_heatmap),
    )
    return {
        "exchange_rates": fx.get("data") or [],
        "market_heatmap": {"domestic": domestic.get("data"), "us": us.get("data")},
        "updated_at": {"exchange_rates": fx.get("updated_at"), "domestic": domestic.get("updated_at"),
                       "us": us.get("updated_at")},
        "stale": {"exchange_rates": fx.get("stale"), "domestic": domestic.get("stale"), "us": us.get("stale")},
    }


# ──────────────────────────────────────────────────────────────
# 추천 카드용 차트 신호
# ──────────────────────────────────────────────────────────────
async def attach_chart_signals(categories: list) -> None:
    """각 종목 dict에 chart_signals를 붙입니다 (종목별 10분 캐시, 병렬 계산).
    카드에는 신호 이름만 쓰므로 설명·수치는 상세 화면에서 보여줍니다."""
    stocks = [s for cat in categories for s in cat.get("stocks", []) if s.get("ticker") and s.get("market")]
    results = await asyncio.gather(
        *(_cached(("signals", s["ticker"]), TTL_SIGNALS, get_chart_signals, s["ticker"], s["market"]) for s in stocks),
        return_exceptions=True,
    )
    for stock, res in zip(stocks, results):
        if isinstance(res, Exception):
            print(f"⚠️ 차트 신호 실패({stock.get('ticker')}): {res}")
            continue
        stock["chart_signals"] = res


# ──────────────────────────────────────────────────────────────
# 미국 하원의원 주식 거래 공시 (trader-pelosi 파서, congress_trades.py)
# ──────────────────────────────────────────────────────────────
TTL_CONGRESS = 1800   # 30분 (공시는 하루에 몇 번만 올라옴)


@app.get("/api/market/congress")
async def congress_trades_api():
    """최근 30일 하원 PTR 공시 중 최신 15건의 거래 내역 + 여러 의원이 거래한 종목"""
    part = await _market_part("congress", get_congress_trades, ttl=TTL_CONGRESS)
    return {**(part.get("data") or {}), "updated_at": part.get("updated_at"), "stale": part.get("stale"),
            **({"error": part["error"]} if part.get("error") else {})}


# ──────────────────────────────────────────────────────────────
# 홈 화면: 오늘의 AI 추천 종목
# ──────────────────────────────────────────────────────────────
TTL_TODAY = 3600      # 1시간 (AI 호출 비용·시간을 아끼고, 뉴스 흐름은 1시간 단위면 충분)
TODAY_MAX_PICKS = 6
# AI가 부정적인 기사를 긍정 근거로 잘못 읽는 경우가 있어(예: '목표가 하향'을 '상향'으로),
# 제목에 이런 말이 있는 기사는 근거에서 제외
NEGATIVE_HEADLINE_WORDS = ("하향", "급락", "폭락", "매도의견", "매도 의견", "적자전환", "적자 전환", "손실")


async def build_today_picks() -> dict:
    """시장 뉴스 수집 → AI가 근거 기사 번호와 함께 후보 선정 → 실존·근거 검증 → 주가·차트 신호 첨부"""
    articles = await get_market_news()
    if not articles:
        raise RuntimeError("최근 시장 뉴스를 가져오지 못했습니다.")
    ai = await pick_today_stocks(articles)
    by_id = {a["id"]: a for a in articles}

    candidates = ai["picks"]
    prices = await asyncio.gather(
        *(asyncio.to_thread(get_stock_price, c["company_name"]) for c in candidates), return_exceptions=True)

    picks, seen = [], set()
    for cand, p in zip(candidates, prices):
        # ① 실제 상장 종목인지 (주가 조회 성공)
        if isinstance(p, Exception) or p.get("current_price") is None or p.get("ticker") in seen:
            print(f"🙈 오늘의 추천 제외(실존 확인 불가): {cand.get('company_name')}")
            continue
        # ② 근거 기사 번호가 실제 목록에 있는지 — 없는 번호는 버리고, 근거가 하나도 없으면 제외
        evidence = []
        for ev in cand.get("evidence") or []:
            ids = [i for i in (ev.get("article_ids") or []) if isinstance(i, int) and i in by_id
                   and not any(w in by_id[i]["title"] for w in NEGATIVE_HEADLINE_WORDS)]
            if ids and ev.get("why"):
                evidence.append({"why": ev["why"], "articles": [
                    {k: by_id[i].get(k) for k in ("id", "title", "source", "published_at", "url")} for i in ids]})
        if not evidence:
            print(f"🙈 오늘의 추천 제외(근거 기사 없음): {cand.get('company_name')}")
            continue
        seen.add(p["ticker"])
        picks.append({
            "display_name": p["company_name"], "ticker": p["ticker"], "market": p["market"],
            "price_text": p["price_text"], "change_rate": p["change_rate"], "change_text": p["change_text"],
            "theme": cand.get("theme"), "reason": cand.get("reason"), "risk": cand.get("risk"),
            "evidence": evidence,
        })
        if len(picks) == TODAY_MAX_PICKS:
            break

    if not picks:
        raise RuntimeError("검증을 통과한 추천 종목이 없습니다.")
    await attach_chart_signals([{"stocks": picks}])
    return {
        "market_summary": ai.get("market_summary"),
        "news_count": len(articles),
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "picks": picks,
    }


@app.get("/api/today-picks")
async def today_picks():
    """홈 화면 '오늘의 AI 추천 종목' (1시간 캐시, 실패 시 마지막 결과를 stale로 표시)"""
    part = await _market_part("today_picks", build_today_picks, ttl=TTL_TODAY)
    return {**(part.get("data") or {}), "stale": part.get("stale"),
            **({"error": part["error"]} if part.get("error") else {})}
