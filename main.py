# main.py
import os
import shutil
import tempfile


def _ascii_ca_bundle():
    """프로젝트 경로에 한글이 있으면 curl이 인증서(cacert.pem)를 못 읽어 yfinance가 실패함 → 한글 없는 임시 폴더로 복사해 쓰게 함"""
    try:
        import certifi
        src = certifi.where()
        if src.isascii() or os.environ.get("CURL_CA_BUNDLE"):
            return
        for base in (os.environ.get("PROGRAMDATA"), tempfile.gettempdir(), os.path.splitdrive(src)[0] + os.sep):
            if not base or not base.isascii():
                continue
            try:
                dst_dir = os.path.join(base, "gsv_ca")
                os.makedirs(dst_dir, exist_ok=True)
                dst = os.path.join(dst_dir, "cacert.pem")
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                    shutil.copyfile(src, dst)
            except OSError:
                continue
            for key in ("CURL_CA_BUNDLE", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
                os.environ[key] = dst
            return
    except Exception as e:  # 실패해도 서버는 그대로 뜸
        print(f"⚠️ 인증서 경로 보정 실패: {e}")


_ascii_ca_bundle()

import asyncio
import copy
import json
import time
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from news_ai_vibe import (get_news_titles, analyze_trends_with_ai, get_market_news, pick_today_stocks, select_themes, rank_themes,
                          get_stock_news, summarize_stock_news, recommend_related_stocks, ai_error_reason)
from contextlib import asynccontextmanager
from chart_signals import SIGNAL_INFO
from congress_trades import get_congress_trades
from stock_price import (enrich_categories_with_price, get_stock_price, resolve_detail_target,
                         get_price_series, get_quote_and_stats, VALID_PERIODS,
                         get_exchange_rates, get_domestic_heatmap, get_us_heatmap, get_chart_signals)


@asynccontextmanager
async def lifespan(_app):
    _mount_web()   # 빌드된 화면(frontend/dist)이 있으면 같은 서버에서 내려줌 (폰 접속용)
    # 서버가 뜨자마자 메인 대시보드 데이터를 미리 계산해 두어 첫 화면을 빠르게
    tasks = [asyncio.create_task(market_overview()), asyncio.create_task(congress_trades_api()),
             asyncio.create_task(famous_investors_api()), asyncio.create_task(screen_result_api("small-growth")),
             asyncio.create_task(flows_api()),   # 주식 카테고리 대상 종목 지표와 수급도 미리 계산
             asyncio.create_task(rank_api()), asyncio.create_task(market_indices_api()),   # 첫 화면의 순위·지수도 미리
             asyncio.create_task(_event_seed_loop())]   # 뉴스 유형별 반응 '전체 종목' 기록을 천천히 채움
    yield
    for task in tasks:
        task.cancel()

app = FastAPI(title="Gone API", lifespan=lifespan)

# 개발할 때 화면 서버(localhost:5173)가 이 서버에 요청하는 것만 허용. 폰에서는 이 서버가 화면까지 내려주므로(같은 주소) CORS가 필요 없음
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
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
async def analyze_keyword(keyword: str = "AI 안경", min_price: float | None = None, max_price: float | None = None):
    """min_price·max_price: 1주 가격대(원). 미국 종목은 원·달러 환율로 환산해 비교"""
    keyword = keyword.strip()
    if not keyword:
        return {"error": "검색할 키워드를 입력해주세요."}
    band = (min_price, max_price)
    cache_key = (keyword, min_price, max_price)

    if cache_key in search_cache:
        # ⚡ 캐시 적중: AI 호출 없이 저장된 분석 결과 사용
        print(f"⚡ [캐시 적중] '{keyword}' {band_text(*band)}")
        analysis = search_cache[cache_key]
    else:
        print(f"🌐 '{keyword}' 새로운 분석 요청")
        try:
            news_data = await get_news_titles(keyword, count=12)
            if not news_data:
                return {"error": "뉴스를 가져오지 못했습니다."}

            # 실제 상장 종목 후보를 만들어 AI가 그 안에서만 한국 종목을 고르게 함 (실패하면 후보 없이 진행)
            kr_candidates = await build_kr_candidates(keyword, news_data, band)
            ai_result = await analyze_trends_with_ai(keyword, news_data, kr_candidates=kr_candidates,
                                                     price_rule=band_text(*band) if any(x is not None for x in band) else "")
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
        search_cache[cache_key] = analysis

    # 캐시 원본이 주가 정보로 오염되지 않도록 복사본에 주가를 붙임
    result = copy.deepcopy(analysis)
    result["categories"] = await enrich_categories_with_price(result["categories"])

    # 💡 실존 여부를 확인할 수 없는 종목(주가 조회 실패)은 화면에서 숨김
    result["categories"] = hide_unverified_stocks(result["categories"])
    if not result["categories"]:
        return {"error": "AI가 추천한 종목을 실제 상장 종목에서 찾지 못했습니다. 다른 키워드로 시도해주세요."}

    # 💰 원화 기준 1주 가격(price_krw)을 붙이고, 가격대를 골랐다면 그 밖의 종목은 뺌
    result["categories"] = apply_price_band(result["categories"], min_price, max_price, await usd_krw_rate())
    if not result["categories"]:
        return {"error": f"'{keyword}' 관련 종목 중 {band_text(min_price, max_price)} 가격대에서 추천할 종목을 찾지 못했어요. 가격대를 넓혀 보세요."}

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
    summary, note = None, None
    if articles:
        try:
            summary = await summarize_stock_news(target["display_name"], articles)
        except Exception as e:
            print(f"⚠️ 뉴스 요약 실패: {e}")
            limited = "(TPD)" in str(e) or "tokens per day" in str(e)
            note = ("AI 무료 사용량(하루 한도)을 다 써서 지금은 요약하지 못했어요. 아래 기사 제목을 직접 확인해 주세요."
                    if limited else "지금은 AI가 요약하지 못했어요. 아래 기사 제목을 직접 확인해 주세요.")
        if summary is None and note is None:
            note = "지금은 AI가 요약하지 못했어요. 아래 기사 제목을 직접 확인해 주세요."
    return {"news_summary": summary, "news_summary_note": note, "articles": articles}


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
        if result["articles"] and result["news_summary"]:   # 요약이 실패한 결과는 저장하지 않아 다음에 다시 시도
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
            # 새로고침으로 안 풀리는 원인(AI 키·하루 한도)과 우리 코드가 낸 안내(RuntimeError)는 그대로 화면에 보여줌
            reason = ai_error_reason(e) or (str(e) if isinstance(e, RuntimeError) else None)
            last = _market_last_good.get(key)
            if last:
                return {**last, "stale": True, **({"stale_reason": reason} if reason else {})}
            return {"data": None, "stale": True, "updated_at": None, "error": reason or "시장 데이터를 불러오지 못했습니다."}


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
TODAY_MAX_PICKS = 6        # 화면에 보여줄 최대 개수 (종합 분석 통과 종목 중)
TODAY_CANDIDATE_MAX = 10   # 종합 분석으로 거르기 전 후보 최대 개수
# AI가 부정적인 기사를 긍정 근거로 잘못 읽는 경우가 있어(예: '목표가 하향'을 '상향'으로),
# 제목에 이런 말이 있는 기사는 근거에서 제외
NEGATIVE_HEADLINE_WORDS = ("하향", "급락", "폭락", "매도의견", "매도 의견", "적자전환", "적자 전환", "손실")


async def build_today_picks() -> dict:
    """시장 뉴스 수집 → AI가 근거 기사 번호와 함께 후보 선정 → 실존·근거 검증 → 주가·차트 신호 첨부"""
    articles = await get_market_news()
    if not articles:
        raise RuntimeError("최근 시장 뉴스를 가져오지 못했습니다.")
    ai = await pick_today_stocks(articles, n=12)   # 종합 분석으로 거르고 남길 것이라 넉넉히 받음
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
            "current_price": p["current_price"],
            "evidence": evidence,
        })
        if len(picks) == TODAY_CANDIDATE_MAX:
            break

    if not picks:
        raise RuntimeError("검증을 통과한 추천 종목이 없습니다.")

    # ③ 종합 분석(호재 뉴스 성적·지금 뉴스·차트 신호 성적)이 긍정인 종목만 남김 — 점수 높은 순
    total = len(picks)
    picks = await filter_by_outlook(picks)
    if not picks:
        raise RuntimeError(f"뉴스로 고른 {total}개 종목이 모두 종합 분석 기준(긍정)을 통과하지 못했어요.")
    # 종합 분석을 통과한 후보 전부(최대 10개)를 풀로 둠. 화면에는 6개만 내보내고, 투자 스타일 필터를 켜면 이 풀 전체에서 고름
    await attach_chart_signals([{"stocks": picks}])
    fx = await usd_krw_rate()
    for p in picks:   # 화면의 가격대 필터용 (원화 기준 1주 가격)
        p["price_krw"] = to_krw(p.get("current_price"), p.get("market"), fx)
    try:   # 성적표용 기록. 실패해도 추천은 그대로 보여줌
        await asyncio.to_thread(_picklog.log_picks, time.strftime("%Y-%m-%d"), picks[:TODAY_MAX_PICKS])
    except Exception as e:
        print(f"⚠️ 추천 기록 저장 실패: {e}")
    return {
        "market_summary": ai.get("market_summary"),
        "news_count": len(articles),
        "screened_from": total,
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "picks": picks[:TODAY_MAX_PICKS],
        "pool": picks,
    }


async def filter_by_outlook(picks: list) -> list:
    """각 추천 종목에 종합 분석 판정(outlook)을 붙이고, 긍정인 것만 점수 높은 순으로 돌려줌.
    판정을 못 만든 종목(기록 부족·조회 실패)은 확인할 수 없으니 제외. 종목별 24시간 캐시"""
    sem = asyncio.Semaphore(3)   # 구글 뉴스·야후를 한꺼번에 너무 많이 두드리지 않게

    async def one(p):
        key = ("outlook", p["ticker"])
        hit = detail_cache.get(key)
        if hit is not None:
            return hit
        async with sem:
            target = await asyncio.to_thread(resolve_detail_target, p["ticker"], p["display_name"])
            if target is None:
                raise RuntimeError("종목 정보를 찾지 못했어요.")
            return detail_cache.set(key, await quick_outlook(target), TTL_ANALYSIS)

    results = await asyncio.gather(*(one(p) for p in picks), return_exceptions=True)
    kept = []
    for p, o in zip(picks, results):
        if isinstance(o, Exception):
            print(f"🙈 오늘의 추천 제외(종합 분석 불가): {p['display_name']} — {o}")
        elif not o["positive"]:
            print(f"🙈 오늘의 추천 제외(종합 분석 {o['label']}, {o['score']}점): {p['display_name']} — {'; '.join(o['reasons']) or '긍정 근거 없음'}")
        else:
            kept.append({**p, "outlook": o})
    return sorted(kept, key=lambda p: -p["outlook"]["score"])


@app.get("/api/today-picks")
async def today_picks(styles: str = ""):
    """홈 화면 '오늘의 AI 추천 종목' (1시간 캐시, 실패 시 마지막 결과를 stale로 표시).
    styles=buffett,graham 처럼 켜 둔 투자 스타일을 주면, 뉴스 근거 검증과 종합 분석을 통과한 후보 중
    그 스타일을 **전부** 합격한 종목만 남김 (합격은 기준을 채웠다는 뜻이지 오른다는 보장이 아님)"""
    part = await _market_part("today_picks", build_today_picks, ttl=TTL_TODAY)
    data = part.get("data") or {}
    tail = {"stale": part.get("stale"), **{k: part[k] for k in ("error", "stale_reason") if part.get(k)}}
    ids = [x for x in dict.fromkeys(i.strip() for i in styles.split(",")) if x in _sh.STYLE_BY_ID]
    pool = data.get("pool") or data.get("picks") or []
    base = {k: v for k, v in data.items() if k != "pool"}
    if not ids or not pool:
        return {**base, **tail}

    fx = await usd_krw_rate()
    sem = asyncio.Semaphore(4)

    async def metrics_of(p):
        mk = market_of(p["ticker"])
        async with sem:
            try:
                args = (p["ticker"],) if mk == "KR" else (p["ticker"], fx)
                return await _cached(("style-metrics", p["ticker"]), TTL_STYLE_METRICS,
                                     _sh.kr_metrics if mk == "KR" else _sh.us_metrics, *args)
            except Exception as e:
                print(f"🙈 스타일 판정 제외(지표 조회 실패): {p.get('display_name')} — {e}")
                return None

    metrics = dict(zip((p["ticker"] for p in pool), await asyncio.gather(*(metrics_of(p) for p in pool))))
    kept, rejected = _sh.split_style_gate(pool, ids, lambda p: metrics.get(p["ticker"]))
    names = [{"id": i, "name": _sh.STYLE_BY_ID[i]["name"]} for i in ids]
    return {**base, **tail, "picks": kept[:TODAY_MAX_PICKS],
            "style_gate": {"styles": names, "pool": len(pool), "passed": len(kept),
                           "near_miss": _sh.near_misses(rejected, "display_name")}}


import pick_record as _picklog
from stock_analysis import _yf_series, load_history

TTL_PICK_RECORD = 6 * 3600   # 일봉 기준이라 하루 몇 번이면 충분


def _build_pick_record() -> dict:
    """저장된 AI 추천마다 5·20거래일 뒤 수익률을 같은 기간 코스피/S&P 500과 비교 (동기, 스레드에서 실행)"""
    rows = _picklog.load_log()
    bench = {mk: _yf_series(sym) for mk, (sym, _) in _picklog.BENCH.items() if any(r["market"] == mk for r in rows)}
    series = {}
    for t, name in {r["ticker"]: r["name"] for r in rows}.items():
        try:
            target = resolve_detail_target(t, name)
            series[t] = load_history(target)[0] if target else []
        except Exception as e:
            print(f"⚠️ 추천 성적 시세 실패({t}): {e}")
            series[t] = []
    scored = [{**r, **{f"d{h}": v for h, v in _picklog.score_row(r, series[r["ticker"]], bench.get(r["market"], [])).items()}}
              for r in rows if series.get(r["ticker"])]
    by_h = [{h: s.get(f"d{h}") for h in _picklog.HORIZONS} for s in scored]
    return {"since": rows[0]["date"] if rows else None, "total": len(rows), "summary": _picklog.summarize(by_h),
            "bench": {mk: name for mk, (_, name) in _picklog.BENCH.items()},
            "recent": list(reversed(scored))[:30], "generated_at": time.strftime("%Y-%m-%d %H:%M")}


@app.get("/api/today-picks/record")
async def today_picks_record():
    """AI 추천 성적표: 지금까지 기록된 추천이 시장보다 나았는지"""
    part = await _market_part("pick_record", _build_pick_record, ttl=TTL_PICK_RECORD)
    return {**(part.get("data") or {}), **{k: part[k] for k in ("error", "stale") if part.get(k)}}


# ──────────────────────────────────────────────────────────────
# 홈 화면: 한국·미국 장 시간 (market_clock.py)
# ──────────────────────────────────────────────────────────────
from market_clock import get_market_clock, get_market_indices

TTL_CLOCK = 60   # 실시간 장 상태는 1분마다 다시 확인 (카운트다운은 화면에서 매초 계산)


@app.get("/api/market/indices")
async def market_indices_api():
    """시장 홈 맨 위 한 줄 카드: 코스피·코스닥·나스닥 + 원/달러 환율 (환율은 대시보드가 쓰는 캐시를 그대로 씀)"""
    idx, fx = await asyncio.gather(_market_part("indices", get_market_indices, ttl=TTL_CLOCK), _market_part("fx", get_exchange_rates))
    usd = next((r for r in (fx.get("data") or []) if r.get("key") == "USD"), None)
    items = list(idx.get("data") or [])
    if usd:
        items.append({"key": "USD", "name": "원/달러", "price": usd["price"], "change": usd["change"], "change_rate": usd["change_rate"]})
    return {"items": items, "stale": bool(idx.get("stale"))}


@app.get("/api/market/clock")
async def market_clock_api():
    """한국·미국 장 상태(개장 전/장중/마감/휴장)와 다음 개장·마감 시각"""
    part = await _market_part("clock", get_market_clock, ttl=TTL_CLOCK)
    data = part.get("data") or {}
    # 캐시된 응답이어도 화면이 시계 오차를 보정할 수 있게 지금 서버 시각을 다시 넣음
    import datetime as _dt
    return {**data, "server_now": _dt.datetime.now(_dt.timezone.utc).isoformat(), "stale": part.get("stale")}


# ──────────────────────────────────────────────────────────────
# 유명 투자자 보유 현황 (SEC 13F, famous_investors.py)
# ──────────────────────────────────────────────────────────────
from famous_investors import get_famous_investors

TTL_INVESTORS = 6 * 3600   # 6시간 (13F는 분기마다 한 번 나옴)


@app.get("/api/market/investors")
async def famous_investors_api():
    """유명 투자자 13명의 최신 13F 보유 종목과 직전 분기 대비 변화"""
    part = await _market_part("investors", get_famous_investors, ttl=TTL_INVESTORS)
    return {**(part.get("data") or {}), "updated_at": part.get("updated_at"), "stale": part.get("stale"),
            **({"error": part["error"]} if part.get("error") else {})}


# ──────────────────────────────────────────────────────────────
# AI 추천용 한국 종목 후보 (가짜 종목 방지)
# ──────────────────────────────────────────────────────────────
from stock_price import get_naver_themes, theme_stocks, krx_names_in_text

KR_CANDIDATE_LIMIT = 60     # 프롬프트가 너무 길어지지 않게


async def build_kr_candidates(keyword: str, news_items: list, band=(None, None)) -> list:
    """① 뉴스 제목에 직접 나온 상장사 + ② 키워드 관련 네이버 테마의 시총 상위 종목.
    실패하면 빈 목록 (AI는 예전처럼 후보 없이 추천하고, 실존 검증 단계에서 걸러짐)"""
    try:
        all_themes = await asyncio.to_thread(get_naver_themes)
        # 265개 테마 중 키워드·뉴스와 겹치는 것만 추려 AI에게 보냄 (무료 등급 분당 토큰 한도 절약)
        themes = rank_themes(keyword, [a["title"] for a in news_items], all_themes)
        theme_ids = await select_themes(keyword, news_items, themes) if themes else []
        in_news = await asyncio.to_thread(krx_names_in_text, [a["title"] for a in news_items])
        per_theme = await asyncio.gather(*(asyncio.to_thread(theme_stocks, no) for no in theme_ids))
        names = list(dict.fromkeys(in_news + [n for group in per_theme for n in group]))
        if any(x is not None for x in band):
            # 가격을 아는 후보는 가격대 밖이면 뺌 (가격을 모르는 후보는 남기고, 최종 단계에서 다시 거름)
            names = [n for n in names if NAVER_NAME_TO_PRICE.get(n) is None or in_band(NAVER_NAME_TO_PRICE[n], *band)]
        names = names[:KR_CANDIDATE_LIMIT]
        picked = [t["name"] for t in themes if t["no"] in theme_ids]
        print(f"🎯 한국 종목 후보 {len(names)}개 (뉴스 {len(in_news)}개 + 테마 {picked})")
        return names
    except Exception as e:
        print(f"⚠️ 종목 후보 만들기 실패, 후보 없이 진행: {e}")
        return []


# ──────────────────────────────────────────────────────────────
# 종목 'AI 종합 분석' (stock_analysis.py) — 버튼을 눌렀을 때만, 하루 캐시
# ──────────────────────────────────────────────────────────────
from stock_analysis import build_stock_analysis, quick_outlook

TTL_ANALYSIS = 24 * 3600
_analysis_locks = {}


@app.get("/api/stock/analysis")
async def stock_analysis_api(ticker: str = "", name: str = ""):
    """급등·급락 이유, 호재 뉴스 성적표, 지금 뉴스, 예상 가격 범위, 차트 신호 성적"""
    if not ticker.strip() and not name.strip():
        return {"error": "ticker 또는 name이 필요합니다."}
    target_key = ("target", ticker.strip().upper(), name.strip())
    target = detail_cache.get(target_key)
    if target is None:
        target = await asyncio.to_thread(resolve_detail_target, ticker, name)
        if target is None:
            return {"error": "종목을 찾을 수 없습니다."}
        detail_cache.set(target_key, target, TTL_TARGET)

    key = ("analysis", target["code"])
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    lock = _analysis_locks.setdefault(target["code"], asyncio.Lock())
    async with lock:                       # 같은 종목을 동시에 여러 번 분석하지 않도록
        hit = detail_cache.get(key)
        if hit is not None:
            return hit
        try:
            result = await build_stock_analysis(target)
        except Exception as e:
            print(f"⚠️ 종합 분석 실패({target['code']}): {e}")
            return {"error": "종합 분석을 만들지 못했어요. 잠시 뒤 다시 시도해 주세요."}
        return detail_cache.set(key, result, TTL_ANALYSIS)


# ──────────────────────────────────────────────────────────────
# 가격대 필터 (1주 가격, 원화 기준 — 미국 종목은 원·달러 환율로 환산)
# ──────────────────────────────────────────────────────────────
from stock_price import NAVER_NAME_TO_PRICE, yf_price_prev

FALLBACK_USD_KRW = 1400.0


async def usd_krw_rate() -> float:
    """원·달러 환율 (10분 캐시). 실패하면 대략값"""
    hit = detail_cache.get(("fx", "usd_krw"))
    if hit is not None:
        return hit
    try:
        price, _ = await asyncio.to_thread(yf_price_prev, "KRW=X")
        rate = float(price) if price else FALLBACK_USD_KRW
    except Exception:
        rate = FALLBACK_USD_KRW
    return detail_cache.set(("fx", "usd_krw"), rate, 600)


def to_krw(price, market, fx: float):
    if price is None:
        return None
    return round(price * fx) if market == "US" else round(price)


def in_band(price_krw, lo=None, hi=None) -> bool:
    return price_krw is not None and (lo is None or price_krw >= lo) and (hi is None or price_krw <= hi)


def _won(v: float) -> str:
    return f"{v / 10000:g}만원" if v >= 10000 else f"{int(v):,}원"


def band_text(lo=None, hi=None) -> str:
    if lo is None and hi is None:
        return "전체 가격대"
    if lo is None:
        return f"{_won(hi)} 이하"
    if hi is None:
        return f"{_won(lo)} 이상"
    return f"{_won(lo)}~{_won(hi)}"


def apply_price_band(categories: list, lo, hi, fx: float) -> list:
    """각 종목에 price_krw를 붙이고, 가격대 밖 종목은 빼며, 비게 된 카테고리도 뺌"""
    kept = []
    for cat in categories:
        stocks = []
        for s in cat["stocks"]:
            s["price_krw"] = to_krw(s.get("current_price"), s.get("market"), fx)
            if lo is None and hi is None or in_band(s["price_krw"], lo, hi):
                stocks.append(s)
        if stocks:
            kept.append({**cat, "stocks": stocks})
    return kept


# ──────────────────────────────────────────────────────────────
# 포털 화면: 뉴스 · 시세 일괄 조회 · 종목 찾기 · AI 주식 교육 · 증시 캘린더 (portal.py)
# ──────────────────────────────────────────────────────────────
import datetime as _dt
from fastapi import Query
from news_ai_vibe import call_groq, parse_json_text
from stock_analysis import classify_headline
from stock_price import fetch_price
from portal import EDU_BY_ID, LESSON_SYSTEM, calendar_month, clean_lesson, edu_topics, lesson_prompt, market_of

TTL_NEWS = 600        # 뉴스 10분
TTL_QUOTE = 45        # 관심목록·알림용 시세 45초
TTL_LESSON = 7 * 24 * 3600
QUOTE_MAX = 30


@app.get("/api/news")
async def news_api():
    """최근 48시간 시장 뉴스 (호재·악재 표현 표시는 제목 속 단어로만 판단)"""
    async def build():
        arts = await get_market_news(limit=60, hours=48)
        if not arts:
            raise RuntimeError("뉴스를 가져오지 못했습니다.")
        return [{**a, "tone": classify_headline(a["title"])} for a in arts]
    part = await _market_part("news", build, ttl=TTL_NEWS)
    return {"articles": part.get("data") or [], "updated_at": part.get("updated_at"), "stale": part.get("stale"),
            **({"error": part["error"]} if part.get("error") else {})}


@app.get("/api/quotes")
async def quotes_api(tickers: str = ""):
    """관심목록·알림용 현재가. tickers=005930,NVDA (최대 30개). 못 찾은 종목은 price=null"""
    items = list(dict.fromkeys(t.strip().upper() for t in tickers.split(",") if t.strip()))[:QUOTE_MAX]

    async def one(t):
        mk = market_of(t)
        if mk is None:
            return t, {"price": None, "change_rate": None, "market": None}
        q = await _cached(("qsimple", t), TTL_QUOTE, fetch_price, t, mk)   # ("quote", …)는 상세 화면의 시세·지표 캐시와 모양이 달라 쓰면 안 됨
        return t, {"price": q.get("current_price"), "change_rate": q.get("change_rate"), "market": mk}

    return {"quotes": dict(await asyncio.gather(*(one(t) for t in items))),
            "server_time": _dt.datetime.now(_dt.timezone.utc).isoformat()}


@app.get("/api/stock/resolve")
async def stock_resolve(q: str = ""):
    """종목 이름·티커 → 확정된 종목 (관심목록·알림 추가용)"""
    q = q.strip()
    if not q or len(q) > 40:
        return {"error": "종목 이름이나 티커를 입력해 주세요."}
    key = ("target", q.upper() if market_of(q) else "", "" if market_of(q) else q)
    target = detail_cache.get(key)
    if target is None:
        try:
            target = await asyncio.to_thread(resolve_detail_target, q if market_of(q) else "", "" if market_of(q) else q)
        except Exception:
            target = None
        if target is None:
            return {"error": f"'{q}' 종목을 찾지 못했어요."}
        detail_cache.set(key, target, TTL_TARGET)
    return {"ticker": target["code"], "name": target["ko_name"], "market": target["market"]}


@app.get("/api/education/topics")
async def education_topics():
    return edu_topics()


_lesson_locks = {}


@app.get("/api/education/lesson")
async def education_lesson(topic: str = ""):
    """AI 주식 교육 강의 (주제별 7일 캐시). 정해진 주제 목록에 있는 것만 만들어 줌"""
    if topic not in EDU_BY_ID:
        return {"error": "없는 교육 주제예요."}
    key = ("lesson", topic)
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    async with _lesson_locks.setdefault(topic, asyncio.Lock()):
        hit = detail_cache.get(key)
        if hit is not None:
            return hit
        try:
            raw = await call_groq(LESSON_SYSTEM, lesson_prompt(topic), max_tokens=2200, temperature=0.4, json_mode=True)
            lesson = clean_lesson(parse_json_text(raw))
        except Exception as e:
            print(f"⚠️ 교육 강의 생성 실패({topic}): {e}")
            lesson = None
        if lesson is None:
            return {"error": "강의를 만들지 못했어요. 잠시 후 다시 시도해 주세요."}
        t = EDU_BY_ID[topic]
        return detail_cache.set(key, {"id": topic, "title": t[2], "summary": t[3], **lesson,
                                      "generated_at": time.strftime("%Y-%m-%d %H:%M")}, TTL_LESSON)


@app.get("/api/calendar")
async def calendar_api(year: int = Query(None), month: int = Query(None)):
    """그 달의 한국·미국 증시 휴장일·조기 폐장·늦은 개장"""
    today = _dt.date.today()
    year, month = year or today.year, month or today.month
    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        return {"error": "연도와 월을 확인해 주세요."}
    return calendar_month(year, month)


# ──────────────────────────────────────────────────────────────
# 시장 탭: 실시간 순위 · 지금 뜨는 산업 · 외국인·기관 수급 · 미니 차트 (market_rank.py)
#          주식 카테고리 (screener.py)
# ──────────────────────────────────────────────────────────────
from market_rank import SORTS as RANK_SORTS, MARKETS as RANK_MARKETS, candles as chart_candles, hot_groups, investor_flows, rank as rank_rows
from screener import SCREEN_BY_ID, apply_screen, load_universe, screen_list

TTL_RANK = 5            # 실시간 순위: 화면이 5초마다 물어보므로 서버도 5초 캐시
TTL_GROUPS = 60
TTL_FLOWS = 300         # 수급은 직전 거래일 확정치라 5분이면 충분
TTL_CHART = 120
TTL_UNIVERSE = 1800     # 주식 카테고리 대상(국내 전체 약 2,600종목) 지표: 30분


@app.get("/api/rank")
async def rank_api(sort: str = "value", market: str = "ALL", etf: bool = False, limit: int = 50):
    """실시간 순위. sort: value(거래대금)|volume(거래량)|up(급상승)|down(급하락)|cap(시가총액), market: ALL|KR|US"""
    if sort not in RANK_SORTS or market not in RANK_MARKETS:
        return {"error": "sort 또는 market 값이 올바르지 않아요."}
    limit = max(1, min(limit, 100))
    fx = await usd_krw_rate()
    try:
        rows = await _cached(("rank", sort, market, etf), TTL_RANK, rank_rows, sort, market, etf, 100, fx)
    except Exception as e:
        print(f"⚠️ 순위 조회 실패: {e}")
        return {"error": "순위를 불러오지 못했어요. 잠시 후 다시 시도해 주세요."}
    return {"items": rows[:limit], "server_time": _dt.datetime.now(_dt.timezone.utc).isoformat()}


@app.get("/api/market/groups")
async def groups_api(kind: str = "industry"):
    """지금 뜨는 업종/테마 (등락률 순) + 대표 종목"""
    if kind not in ("industry", "theme"):
        return {"error": "kind는 industry 또는 theme이어야 해요."}
    part = await _market_part(f"groups-{kind}", lambda: hot_groups(kind, 20), ttl=TTL_GROUPS)
    return {"items": part.get("data") or [], "stale": part.get("stale"), **({"error": part["error"]} if part.get("error") else {})}


@app.get("/api/market/flows")
async def flows_api():
    """거래대금 상위 종목의 외국인·기관 순매수 (직전 거래일 확정 기준)"""
    part = await _market_part("flows", investor_flows, ttl=TTL_FLOWS)
    return {**(part.get("data") or {"items": []}), "stale": part.get("stale"), **({"error": part["error"]} if part.get("error") else {})}


@app.get("/api/chart/mini")
async def mini_chart_api(ticker: str = "", days: int = 90):
    """마우스를 올렸을 때 옆에 보여 줄 일봉 차트"""
    from portal import market_of
    ticker = ticker.strip().upper()
    mk = market_of(ticker)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    days = max(20, min(days, 180))
    try:
        data = await _cached(("mini", ticker, days), TTL_CHART, chart_candles, ticker, mk, days)
    except Exception as e:
        print(f"⚠️ 미니 차트 실패({ticker}): {e}")
        return {"error": "차트를 불러오지 못했어요."}
    return {"ticker": ticker, "market": mk, "candles": data}


from us_screener import US_SCREEN_BY_ID, US_TTL, run_us_screen, us_screen_list


@app.get("/api/screens")
async def screens_api(market: str = "KR"):
    """카테고리 목록. market=US면 미국 주식용 카테고리 (국내와 쓸 수 있는 자료가 달라 목록·기준이 조금 다름)"""
    return {"screens": us_screen_list() if market == "US" else screen_list(), "market": "US" if market == "US" else "KR"}


async def _us_screen(screen_id: str) -> dict:
    """미국 카테고리 결과 (야후 조건 검색 한 번, 1시간 캐시)"""
    fx = await usd_krw_rate()
    data = await _cached(("us-screen", screen_id), US_TTL, run_us_screen, screen_id, fx)
    return {**data, "updated_at": time.strftime("%Y-%m-%d %H:%M")}


_universe = {"data": None, "at": 0.0, "updated_at": None, "task": None}
_universe_lock = asyncio.Lock()


async def _refresh_universe():
    try:
        data = await asyncio.to_thread(load_universe)
        if data:
            _universe.update(data=data, at=time.time(), updated_at=time.strftime("%Y-%m-%d %H:%M"))
    except Exception as e:
        print(f"⚠️ 주식 카테고리 지표 갱신 실패: {e}")


async def get_universe():
    """국내 전체 종목 지표. 처음 한 번만 기다리고(약 1분), 이후에는 이전 결과를 바로 주면서 30분마다 뒤에서 새로 모음"""
    if _universe["data"] is not None:
        expired = time.time() - _universe["at"] >= TTL_UNIVERSE
        if expired and (_universe["task"] is None or _universe["task"].done()):
            _universe["task"] = asyncio.create_task(_refresh_universe())
        return _universe["data"]
    async with _universe_lock:          # 처음에 여러 요청이 동시에 2,600종목을 모으지 않도록
        if _universe["data"] is None:
            await _refresh_universe()
    return _universe["data"]


@app.get("/api/screens/{screen_id}")
async def screen_result_api(screen_id: str, market: str = "KR"):
    """주식 카테고리 결과. 국내는 코스피·코스닥 전체 일반 주식 (첫 호출은 지표를 모으느라 1분 정도 걸릴 수 있음),
    market=US면 나스닥·뉴욕 상장 종목을 야후 조건 검색으로 고름"""
    if market == "US":
        if screen_id not in US_SCREEN_BY_ID:
            return {"error": "없는 카테고리예요."}
        try:
            return await _us_screen(screen_id)
        except Exception as e:
            print(f"⚠️ 미국 카테고리 실패({screen_id}): {e}")
            return {"error": "미국 종목을 불러오지 못했어요. 잠시 후 다시 시도해 주세요."}
    if screen_id not in SCREEN_BY_ID:
        return {"error": "없는 카테고리예요."}
    universe = await get_universe()
    if not universe:
        return {"error": "종목 지표를 불러오지 못했어요. 잠시 후 다시 시도해 주세요."}
    return {**apply_screen(universe, screen_id), "updated_at": _universe["updated_at"]}


# ──────────────────────────────────────────────────────────────
# 주식 카테고리: 현재 화면(규모·가격대·시장 필터) 후보 중 AI가 고른 5종목
# ──────────────────────────────────────────────────────────────
from screener import (PICK_CANDIDATES, PICK_COUNT, PICK_MIN_CANDIDATES, SCREEN_BY_ID as _SCREENS, build_pick_prompt as _pick_prompt,
                      caution_flags, filter_items, validate_picks)

TTL_SCREEN_PICKS = 1800
_screen_pick_locks = {}
PICK_SYSTEM = ("당신은 개인 투자자에게 조건 검색 결과를 정리해 주는 한국어 애널리스트입니다. 주어진 숫자만 근거로 쓰고 "
               "없는 사실을 지어내지 마세요. 오른다·내린다를 예측하거나 매수·매도를 권하지 마세요. 유효한 JSON만 출력하세요.")


def _rule_picks(items: list, n: int) -> list:
    """AI 없이 숫자만으로 만든 추천 카드 (스타일 필터로 후보가 적거나, AI를 못 쓸 때)"""
    return [{"ticker": it["ticker"], "name": it["name"], "exchange": it["exchange"], "price": it["price"],
             "price_text": it.get("price_text"), "market": it.get("market", "KR"),
             "change_rate": it.get("change_rate"), "cap_text": it["cap_text"], "per": it.get("per"), "pbr": it.get("pbr"),
             "roe": it.get("roe"), "rev_growth": it.get("rev_growth"), "ni_growth": it.get("ni_growth"),
             "div_yield": it.get("div_yield"), "eps_growth": it.get("eps_growth"),
             "reason": _sh.rule_reason(it) if it.get("style_results") else _rule_reason_plain(it), "risk": None,
             "flags": caution_flags(it), **({"style_results": it["style_results"]} if it.get("style_results") else {})}
            for it in items[:n]]


def _rule_reason_plain(it: dict) -> str:
    """스타일 필터 없이 AI도 못 쓸 때: 이 카테고리 조건을 채운 종목이라는 사실과 핵심 숫자"""
    text = _sh.rule_reason(it)
    return text.replace("켜 둔 투자 스타일 기준을 모두 통과했어요", "이 카테고리 조건을 채웠어요")


@app.get("/api/screens/{screen_id}/picks")
async def screen_picks_api(screen_id: str, size: str = "all", exchange: str = "all",
                           min_price: float | None = None, max_price: float | None = None, styles: str = "", market: str = "KR"):
    """카테고리 결과 중 현재 필터에 남은 후보에서 AI가 균형 잡힌 5종목을 고름 (30분 캐시).
    styles를 주면 켜 둔 투자 스타일을 전부 합격한 종목만 후보로 삼음. market=US면 미국 카테고리에서 따로 고름(가격은 달러)"""
    us = market == "US"
    if screen_id not in (US_SCREEN_BY_ID if us else _SCREENS):
        return {"error": "없는 카테고리예요."}
    if size not in ("all", "large", "mid", "small") or exchange not in (("all", "NASDAQ", "NYSE") if us else ("all", "KOSPI", "KOSDAQ")):
        return {"error": "필터 값이 올바르지 않아요."}
    ids = [x for x in dict.fromkeys(i.strip() for i in styles.split(",")) if x in _sh.STYLE_BY_ID]
    key = ("screen-picks", "US" if us else "KR", screen_id, size, exchange, min_price, max_price, tuple(ids))
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    universe = None if us else await get_universe()
    if not us and not universe:
        return {"error": "종목 지표를 불러오지 못했어요."}
    async with _screen_pick_locks.setdefault(key, asyncio.Lock()):
        hit = detail_cache.get(key)
        if hit is not None:
            return hit
        try:
            res = await _us_screen(screen_id) if us else apply_screen(universe, screen_id)
        except Exception as e:
            print(f"⚠️ 미국 카테고리 실패({screen_id}): {e}")
            return {"error": "미국 종목을 불러오지 못했어요."}
        items = filter_items(res["items"], size, exchange, min_price, max_price)
        gate = None
        if ids:
            # 켜 둔 투자 스타일을 전부 합격한 종목만 남김. 국내는 카테고리 표의 지표로 판정(52주 고가·20일선 기준은 '정보 없음'),
            # 미국은 표에 ROE·성장률이 없어서 위쪽 후보만 종목별 지표를 받아 판정
            get_metrics = _sh.metrics_from_item
            if us:
                items = items[:PICK_CANDIDATES]          # 종목마다 지표를 받아야 해서 위쪽 후보만 (안내 문구의 '후보 N개'도 이 수)
                fx = await usd_krw_rate()
                sem = asyncio.Semaphore(4)

                async def us_m(t):
                    async with sem:
                        try:
                            return await _cached(("us-style-metrics", t), TTL_STYLE_METRICS, _sh.us_metrics, t, fx)
                        except Exception:
                            return None
                ms = dict(zip((it["ticker"] for it in items), await asyncio.gather(*(us_m(it["ticker"]) for it in items))))
                get_metrics = lambda it: ms.get(it["ticker"])  # noqa: E731
            pool_n = len(items)
            items, rejected = _sh.split_style_gate(items, ids, get_metrics)
            gate = {"styles": [{"id": i, "name": _sh.STYLE_BY_ID[i]["name"]} for i in ids], "pool": pool_n, "passed": len(items),
                    "near_miss": _sh.near_misses(rejected)}
            if not items:
                return detail_cache.set(key, {"picks": [], "candidates": 0, "style_gate": gate}, 300)
            if len(items) < PICK_MIN_CANDIDATES:
                # 후보가 적으면 고를 필요 없이 통과한 종목을 그대로 보여줌 (AI 호출 없이 숫자로 만든 이유)
                picks = _rule_picks(items, PICK_COUNT)
                return detail_cache.set(key, {"picks": picks, "candidates": len(items), "style_gate": gate, "ai": False,
                                              "generated_at": time.strftime("%Y-%m-%d %H:%M")}, TTL_SCREEN_PICKS)
        if len(items) < PICK_MIN_CANDIDATES:
            return detail_cache.set(key, {"picks": [], "reason": "후보가 적어서 고르지 않았어요.", "candidates": len(items)}, 300)
        candidates = items[:PICK_CANDIDATES]
        prompt = _pick_prompt(res["title"], res["desc"], res["filters"], candidates,
                              basis="야후 파이낸스의 최근 12개월 값과 현재 주가, 가격은 달러" if us else None)
        picks, limited = [], False
        for attempt in range(2):      # 무료 AI는 분당 한도·형식 오류로 가끔 실패해서 한 번 더 시도
            try:
                raw = parse_json_text(await call_groq(PICK_SYSTEM, prompt, max_tokens=1400, temperature=0.2, json_mode=True))
                picks = validate_picks(raw, candidates)
            except Exception as e:
                print(f"⚠️ 카테고리 AI 선정 실패({screen_id}, {attempt + 1}번째): {e}")
                picks = []
                if "(TPD)" in str(e) or "tokens per day" in str(e):
                    limited = True        # 하루 사용량 한도는 재시도해도 소용없음
                    break
            if picks:
                break
            await asyncio.sleep(2)
        if not picks:
            # AI를 못 쓰면(하루 한도·형식 오류) 빈 화면 대신 숫자 기준 상위 종목을 그대로 보여줌 (오래 캐시하지 않음)
            note = ("AI 무료 사용량(하루 한도)을 거의 다 써서, AI 없이 이 카테고리의 핵심 지표 순으로 보여줘요." if limited
                    else "AI가 종목을 고르지 못해, AI 없이 이 카테고리의 핵심 지표 순으로 보여줘요.")
            return detail_cache.set(key, {"picks": _rule_picks(candidates, PICK_COUNT), "candidates": len(candidates),
                                          "style_gate": gate, "ai": False, "ai_note": note,
                                          "generated_at": time.strftime("%Y-%m-%d %H:%M")}, 120)
        by_ticker = {c["ticker"]: c.get("style_results") for c in candidates}
        for p in picks:
            if by_ticker.get(p["ticker"]):
                p["style_results"] = by_ticker[p["ticker"]]
        return detail_cache.set(key, {"picks": picks, "candidates": len(candidates), "style_gate": gate, "ai": True,
                                      "generated_at": time.strftime("%Y-%m-%d %H:%M")}, TTL_SCREEN_PICKS)


# ──────────────────────────────────────────────────────────────
# 모의투자 시뮬레이터: 가상 계좌 200만원 · 매수/매도 · 손익 · 보유 종목 점검 (simulator.py)
# ──────────────────────────────────────────────────────────────
import simulator as sim
from pydantic import BaseModel, Field
from chart_signals import rsi as _rsi

TTL_SIM_QUOTE = 8
TTL_SIM_NEWS = 600
TTL_SIM_SUMMARY = 1800
_sim_lock = asyncio.Lock()     # 주문·초기화는 한 번에 하나씩 (계좌 파일을 동시에 고치지 않도록)


class OrderIn(BaseModel):
    ticker: str
    side: str       # buy | sell
    qty: int
    name: str | None = None     # 화면이 이미 아는 종목 이름 (있으면 서버가 종목을 다시 조회하지 않아 빨라짐)


async def _sim_quotes(tickers: list) -> dict:
    async def one(t):
        mk = market_of(t)
        if mk is None:
            return t, {"price": None, "change_rate": None}
        q = await _cached(("simq", t), TTL_SIM_QUOTE, fetch_price, t, mk)
        return t, {"price": q.get("current_price"), "change_rate": q.get("change_rate")}
    return dict(await asyncio.gather(*(one(t) for t in tickers)))


async def _sim_view(acct: dict) -> tuple:
    """(평가 결과, 시세) — 시세를 못 받은 종목은 평가에서 빠지고 priced_all=False"""
    quotes = await _sim_quotes(list(acct["positions"]))
    fx = await usd_krw_rate()
    return sim.valuation(acct, quotes, fx), quotes


def _trades_view(acct: dict, n: int = 50) -> list:
    return list(reversed(acct["trades"][-n:]))


@app.get("/api/sim/account")
async def sim_account(visit: bool = False):
    """내 가상 계좌 현황. visit=true(화면에 처음 들어올 때)면 지난 접속 이후 변화를 같이 주고, 지금 상태를 기억해 둠"""
    acct = sim.load_account()
    view, quotes = await _sim_view(acct)
    out = {"account": view, "trades": _trades_view(acct), "created_at": acct["created_at"],
           "fees": {"kr": sim.KR_FEE, "kr_sell_tax": sim.KR_SELL_TAX, "us": sim.US_FEE}}
    if visit:
        out["visit"] = sim.visit_changes(acct, quotes)
        if view["priced_all"]:
            async with _sim_lock:
                acct = sim.load_account()
                acct["snapshot"] = sim.make_snapshot(view)
                sim.save_account(acct)
    return out


@app.post("/api/sim/order")
async def sim_order(order: OrderIn):
    """시장가 주문. 서버가 그 순간 현재가로 체결함 (화면에 보인 가격이 아니라)"""
    ticker = order.ticker.strip().upper()
    mk = market_of(ticker)
    if order.side not in ("buy", "sell") or mk is None:
        return {"error": "주문 내용을 확인해 주세요."}
    if not (1 <= order.qty <= 1_000_000):
        return {"error": "수량은 1주 이상 100만 주 이하로 입력해 주세요."}
    async with _sim_lock:
        acct = sim.load_account()
        name = None
        if order.side == "buy":
            given = (order.name or "").strip()
            if given and len(given) <= 40:
                name = given                      # 이름은 화면에 보여 줄 표시일 뿐이라 그대로 씀 (시장은 티커로 판별)
            else:
                target = await asyncio.to_thread(resolve_detail_target, ticker, "")
                if target is None:
                    return {"error": "종목을 찾을 수 없어요."}
                name, mk = target["ko_name"], target["market"]
        # 현재가와 환율은 서로 기다릴 필요가 없어 동시에 가져옴
        quote, fx = await asyncio.gather(asyncio.to_thread(fetch_price, ticker, mk), usd_krw_rate())
        price = quote.get("current_price")
        try:
            if order.side == "buy":
                trade = sim.buy(acct, ticker=ticker, name=name, market=mk, qty=order.qty, price=price, fx=fx)
            else:
                trade = sim.sell(acct, ticker=ticker, qty=order.qty, price=price, fx=fx)
        except sim.OrderError as e:
            return {"error": str(e)}
        sim.save_account(acct)
    view, _ = await _sim_view(acct)
    return {"trade": trade, "account": view, "trades": _trades_view(acct)}


@app.post("/api/sim/reset")
async def sim_reset():
    """계좌를 처음 상태(현금 200만원)로 되돌림"""
    async with _sim_lock:
        acct = sim.new_account()
        sim.save_account(acct)
    view, _ = await _sim_view(acct)
    return {"account": view, "trades": []}


SIM_AI_SYSTEM = ("당신은 모의투자 연습생에게 보유 종목의 최근 뉴스를 쉽게 요약해 주는 한국어 도우미입니다. 주어진 기사 제목에 있는 내용만 쓰고, "
                 "없는 사실을 지어내지 마세요. 오른다·내린다를 예측하거나 사라·팔라고 말하지 마세요. 유효한 JSON만 출력하세요.")


async def _sim_news_summaries(items: list) -> dict:
    """보유 종목들의 뉴스 요약을 AI 한 번 호출로 (실패하거나 한도면 빈 결과 — 점검 의견은 규칙으로 이미 계산됨)"""
    rows = [it for it in items if it["news"]]
    if not rows:
        return {}
    key = ("sim-summary", tuple((it["ticker"], it["news"][0]["title"]) for it in rows))
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    lines = []
    for i, it in enumerate(rows, 1):
        lines.append(f"[{i}] {it['name']}\n" + "\n".join(f"  - {n['title']}" for n in it["news"][:5]))
    user = ("보유 종목별 최근 기사 제목입니다.\n" + "\n".join(lines) +
            '\n\n각 종목마다 기사들이 전하는 핵심을 한두 문장(90자 이내)으로 요약해 주세요. 반환 형식: {"items": [{"i": 1, "summary": "..."}]}')
    try:
        data = parse_json_text(await call_groq(SIM_AI_SYSTEM, user, max_tokens=900, temperature=0.2, json_mode=True))
    except Exception as e:
        print(f"⚠️ 시뮬레이터 뉴스 요약 실패: {e}")
        return {}
    out = {}
    for x in (data.get("items") if isinstance(data, dict) else None) or []:
        if isinstance(x, dict) and isinstance(x.get("i"), int) and 1 <= x["i"] <= len(rows) and isinstance(x.get("summary"), str):
            out[rows[x["i"] - 1]["ticker"]] = x["summary"].strip()[:160]
    return detail_cache.set(key, out, TTL_SIM_SUMMARY) if out else {}


async def _advice_for(p: dict) -> dict:
    """보유 종목 한 개의 점검 의견 (p: ticker·name·market·pnl_rate가 있는 딕셔너리). 차트·뉴스는 캐시"""
    mk = p["market"]
    try:
        candles = await _cached(("mini", p["ticker"], 90), TTL_CHART, chart_candles, p["ticker"], mk, 90)
    except Exception:
        candles = []
    try:
        news = await _cached_async(("sim-news", p["ticker"]), TTL_SIM_NEWS, lambda: get_stock_news(p["name"], p["ticker"], count=8))
    except Exception:
        news = []
    closes = [c["c"] for c in candles]
    tones = [classify_headline(n["title"]) for n in news]
    verdict = sim.judge(p, closes, tones, _rsi(closes) if len(closes) >= 15 else None)
    return {"ticker": p["ticker"], "name": p["name"], "market": mk, "pnl_rate": p["pnl_rate"], **verdict,
            "news": [{**{k: n.get(k) for k in ("title", "source", "published_at", "url")}, "tone": t}
                     for n, t in zip(news[:6], tones[:6])],
            "news_counts": {"positive": tones.count("positive"), "negative": tones.count("negative"), "total": len(tones)}}


async def _sim_advice_items() -> list:
    """보유 종목마다 최근 뉴스와 가격 흐름으로 점검한 의견 (규칙 기반, AI 호출 없음 — 뉴스·차트는 캐시)"""
    acct = sim.load_account()
    if not acct["positions"]:
        return []
    view, _ = await _sim_view(acct)
    return list(await asyncio.gather(*(_advice_for(p) for p in view["positions"])))


@app.get("/api/sim/advice")
async def sim_advice():
    """'계속 들고 있어도 될까?' 점검 의견과 최근 뉴스. AI 요약은 느릴 수 있어 따로 받음(/api/sim/advice/summary).
    연습용 참고 자료이며 투자 자문이 아님"""
    return {"items": await _sim_advice_items(), "generated_at": time.strftime("%Y-%m-%d %H:%M")}


@app.get("/api/sim/advice/summary")
async def sim_advice_summary():
    """보유 종목 뉴스의 AI 요약 ({티커: 요약}). 한도에 걸리거나 실패하면 빈 결과 — 화면은 요약 없이도 문제없음"""
    items = await _sim_advice_items()
    return {"summaries": await _sim_news_summaries(items) if items else {}}


async def _cached_async(key, ttl, make):
    """비동기 함수 결과를 캐시"""
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    return detail_cache.set(key, await make(), ttl)


# ──────────────────────────────────────────────────────────────
# 종목 소개(회사 설명) · 투자 스타일 헬퍼 (company_profile.py, style_helpers.py)
# ──────────────────────────────────────────────────────────────
import company_profile as _cprofile
import style_helpers as _sh
import investor_profiles as _ip

TTL_PROFILE = 7 * 24 * 3600
TTL_STYLE_METRICS = 6 * 3600
STYLE_TICKERS_MAX = 20


@app.get("/api/stock/profile")
async def stock_profile(ticker: str = ""):
    """종목을 눌렀을 때 보여 줄 '이 회사는?' 소개 (한국어, 7일 캐시)"""
    ticker = ticker.strip().upper()
    mk = market_of(ticker)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    key = ("profile", ticker)
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    try:
        prof = await asyncio.to_thread(_cprofile.get_profile, ticker, mk)
    except Exception as e:
        print(f"⚠️ 회사 소개 조회 실패({ticker}): {e}")
        prof = None
    if prof is None:
        return detail_cache.set(key, {"ticker": ticker, "sentences": []}, 600)   # 못 찾은 결과는 짧게만 기억
    return detail_cache.set(key, {"ticker": ticker, **prof}, TTL_PROFILE)


@app.get("/api/styles")
async def styles_api():
    """투자 스타일 헬퍼 소개 (이름, 철학, 보는 기준)"""
    return {"styles": _sh.styles_catalog()}


@app.get("/api/investors/profiles")
async def investor_profiles_api():
    """투자 대가 도감 (6개 분야 × 7명): 이름·한 줄 설명·자세한 소개. 소개 자료일 뿐 추천이 아님"""
    return _ip.catalog()


@app.get("/api/styles/evaluate")
async def styles_evaluate_api(tickers: str = "", styles: str = ""):
    """관심 종목을 켜 둔 투자 스타일 기준으로 점검. 지표는 종목별 6시간 캐시, 판정은 코드가 계산 (AI 호출 없음)"""
    ids = [s for s in dict.fromkeys(x.strip() for x in styles.split(",")) if s in _sh.STYLE_BY_ID]
    items = [t for t in dict.fromkeys(x.strip().upper() for x in tickers.split(",")) if market_of(t)][:STYLE_TICKERS_MAX]
    if not ids:
        return {"error": "켜져 있는 투자 스타일이 없어요."}
    if not items:
        return {"items": []}
    fx = await usd_krw_rate()
    sem = asyncio.Semaphore(4)       # yfinance·네이버를 한꺼번에 너무 두드리지 않게

    async def one(t):
        mk = market_of(t)
        async with sem:
            try:
                args = (t,) if mk == "KR" else (t, fx)
                m = await _cached(("style-metrics", t), TTL_STYLE_METRICS, _sh.kr_metrics if mk == "KR" else _sh.us_metrics, *args)
            except Exception as e:
                print(f"⚠️ 스타일 지표 조회 실패({t}): {e}")
                return {"ticker": t, "market": mk, "error": "재무 정보를 가져오지 못했어요."}
        return {"ticker": t, "market": mk, "name": m.get("name"), "metrics": _sh.public_metrics(m),
                "styles": _sh.evaluate_many(ids, m)}

    return {"items": list(await asyncio.gather(*(one(t) for t in items))), "generated_at": time.strftime("%Y-%m-%d %H:%M")}


from scorecard import scorecard as _scorecard
from street import fetch_street

TTL_STREET = 6 * 3600   # 컨센서스·일정은 하루에 몇 번만 바뀜


@app.get("/api/stock/snapshot")
async def stock_snapshot_api(ticker: str = ""):
    """종목 한눈에 보기: 5개 축 점수(스타일 점검과 같은 지표 캐시) + 증권사 컨센서스 + 다가오는 일정. 각각 실패해도 나머지는 보여줌"""
    t = ticker.strip().upper()
    mk = market_of(t)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    try:
        args = (t,) if mk == "KR" else (t, await usd_krw_rate())
        m = await _cached(("style-metrics", t), TTL_STYLE_METRICS, _sh.kr_metrics if mk == "KR" else _sh.us_metrics, *args)
    except Exception as e:
        print(f"⚠️ 한눈에 보기 지표 실패({t}): {e}")
        m = None
    try:
        street = await _cached(("street", t), TTL_STREET, fetch_street, t, mk, (m or {}).get("price"))
    except Exception as e:
        print(f"⚠️ 컨센서스 조회 실패({t}): {e}")
        street = {"consensus": None, "reports": [], "events": []}
    return {"ticker": t, "market": mk, "scores": _scorecard(m) if m else None, **street}


# ──────────────────────────────────────────────────────────────
# 뉴스 유형별 과거 반응 + 사자 vs 팔자 토론 + 투자 대가 관점 (event_study.py)
# 숫자와 '언제 들어가는 게 과거에 나았나' 판정은 코드가, AI는 그 숫자로 토론과 관점 정리만
# ──────────────────────────────────────────────────────────────
import event_study as _ev
from news_ai_vibe import get_stock_news as _stock_news

TTL_EVENT_STUDY = 24 * 3600
TTL_INSIGHT_AI = 6 * 3600
EVENT_SEED_EVERY_DAYS = 7
_event_locks = {}

INSIGHT_SYSTEM = ("당신은 개인 투자자를 돕는 한국어 주식 리서치 팀입니다. 주어진 뉴스 제목·숫자·판정에 있는 내용만 쓰고, "
                  "없는 사실이나 숫자를 지어내지 마세요. 미래 수익을 장담하지 말고 '과거 패턴상', '이 기준으로 보면'처럼 근거를 밝혀 말하세요. "
                  "'언제 들어가는 게 나았나'는 반드시 코드 판정과 같은 방향으로 쓰세요. 유효한 JSON만 출력하세요.")


async def _target_of(ticker: str):
    key = ("target", ticker, "")
    t = detail_cache.get(key)
    if t is None:
        t = await asyncio.to_thread(resolve_detail_target, ticker, "")
        if t:
            detail_cache.set(key, t, TTL_TARGET)
    return t


async def _event_study(target: dict) -> dict:
    """이 종목 지난 18개월 뉴스를 유형별로 나눠 뉴스 뒤 0~20거래일 흐름을 계산하고, 전체 종목 기록(event_log.json)에도 저장"""
    key = ("event-study", target["code"])
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    async with _event_locks.setdefault(target["code"], asyncio.Lock()):
        hit = detail_cache.get(key)
        if hit is not None:
            return hit
        series, _ = await asyncio.to_thread(load_history, target)
        if len(series) < 80:
            raise RuntimeError("주가 기록이 부족해요.")
        events = await _ev.collect_events(target["ko_name"], series)
        bases = _ev.type_baselines(series, events, _ev.window_start())
        await asyncio.to_thread(_ev.save_stock, target["code"], events, bases)
        return detail_cache.set(key, {"events": events, "bases": bases}, TTL_EVENT_STUDY)


async def _event_seed_loop():
    """'전체 종목' 통계를 채우려고 대표 종목을 천천히 하나씩 분석 (구글 뉴스를 몰아서 두드리지 않게 20초 간격, 7일마다 갱신)"""
    await asyncio.sleep(120)
    while True:
        log = await asyncio.to_thread(_ev.load_log)
        cutoff = (_dt.date.today() - _dt.timedelta(days=EVENT_SEED_EVERY_DAYS)).isoformat()
        for t in _ev.SEED_TICKERS:
            try:
                target = await _target_of(t)
                if not target or log.get(target["code"], {}).get("updated", "") >= cutoff:
                    continue
                await _event_study(target)
            except Exception as e:
                print(f"⚠️ 뉴스 반응 기록 실패({t}): {e}")
            await asyncio.sleep(20)
        await asyncio.sleep(24 * 3600)


def _fmt_stat(s: dict) -> str:
    if not s or not s.get("count"):
        return "기록 없음"
    return (f"{s['count']}번, 당일 {s['d0']:+.1f}%, 5일 {s['d5']:+.1f}%, 20일 {s['d20']:+.1f}% (평소 20일 {s['baseline20']:+.1f}%), "
            f"20일 뒤 전날보다 높았던 경우 {s['count']}번 중 {round(s['up_ratio'] * s['count'] / 100)}번 / 판정: {s['timing']['text']}")


def _insight_prompt(name, recent, focus, mine, pooled, legends, scores) -> str:
    news = "\n".join(f"- [{r['label']}] {r['title']} ({r['date']})" for r in recent[:8]) or "- (최근 30일 유형이 잡힌 뉴스 없음)"
    stats = "\n".join(f"- {_ev.LABEL[k]}: 이 종목 {_fmt_stat(mine.get(k))} | 전체 종목 {_fmt_stat(pooled.get(k))}" for k in focus) or "- (없음)"
    leg = "\n".join(f"- {l['id']} {l['name']}: {l['label']} (기준 {l['passed']}/{l['counted']} 통과"
                    + (f", 미달: {', '.join(l['failed'][:3])}" if l["failed"] else "") + ")" for l in legends) or "- (켜 둔 투자 대가 없음)"
    sc = ", ".join(f"{s['label']} {s['score']}/5" for s in scores if s.get("score") is not None) if scores else "정보 없음"
    return f"""종목: {name}

최근 30일 뉴스 (유형별):
{news}

뉴스 유형별 과거 반응 (전날 종가 대비, 코드 계산):
{stats}

재무 점수 (5점 만점): {sc}

투자 대가 기준 점검 결과 (코드 계산):
{leg}

요청:
- bull: 사자는 쪽 근거 3개, bear: 팔자는 쪽 근거 3개. 각 근거는 위 자료에서만, 60자 이내. 서로 반박하듯 쓸 것.
- judge: 토론 판정. side는 "bull"|"bear"|"even", reason은 어느 쪽 근거가 더 탄탄했는지 80자 이내.
- timing: 최근 뉴스 유형의 과거 반응 판정을 바탕으로 '언제쯤 들어가는 게 과거 패턴상 나았는지' 두 문장. 판정이 '패턴을 말하기 어려움·뚜렷하지 않음'이면 그렇다고 솔직히 쓸 것.
- legends: 위 투자 대가마다 id와, 그 사람 기준으로 이 종목과 지금 뉴스·시점을 어떻게 볼지 한 문장(70자 이내).

반환 형식:
{{"bull": ["..."], "bear": ["..."], "judge": {{"side": "even", "reason": "..."}}, "timing": "...", "legends": [{{"id": "buffett", "view": "..."}}]}}"""


def _clean_insight(data, legend_ids) -> dict:
    data = data if isinstance(data, dict) else {}
    s = lambda v, n: str(v).strip()[:n] if isinstance(v, str) and v.strip() else None
    judge = data.get("judge") if isinstance(data.get("judge"), dict) else {}
    return {
        "bull": [x for x in (s(v, 120) for v in (data.get("bull") or [])[:3]) if x],
        "bear": [x for x in (s(v, 120) for v in (data.get("bear") or [])[:3]) if x],
        "judge": {"side": judge.get("side") if judge.get("side") in ("bull", "bear", "even") else "even", "reason": s(judge.get("reason"), 160)},
        "timing": s(data.get("timing"), 300),
        "legends": [{"id": l["id"], "view": s(l.get("view"), 140)} for l in (data.get("legends") or [])
                    if isinstance(l, dict) and l.get("id") in legend_ids and s(l.get("view"), 140)],
    }


@app.get("/api/stock/insight")
async def stock_insight_api(ticker: str = "", styles: str = ""):
    """뉴스 유형별 과거 반응(이 종목·전체 종목) + 지금 뉴스 + 사자 vs 팔자 토론 + 켜 둔 투자 대가 관점. 참고용, 투자 자문 아님"""
    t = ticker.strip().upper()
    target = await _target_of(t) if t else None
    if not target:
        return {"error": "종목을 찾을 수 없습니다."}
    try:
        study = await _event_study(target)
    except Exception as e:
        print(f"⚠️ 뉴스 반응 분석 실패({t}): {e}")
        return {"error": "뉴스 반응 기록을 만들지 못했어요. 잠시 뒤 다시 시도해 주세요."}
    mine = _ev.summarize_by_type(study["events"], study["bases"])
    pooled = _ev.pooled_summary(await asyncio.to_thread(_ev.load_log))

    try:
        news = await _stock_news(target["ko_name"], target["code"], count=12)
    except Exception:
        news = []
    since = (_dt.date.today() - _dt.timedelta(days=30)).isoformat()
    recent = [{"title": a["title"], "url": a.get("url"), "date": a["published_at"][:10], "type": k, "label": _ev.LABEL[k]}
              for a in news if a.get("published_at", "") >= since and (k := _ev.classify_event(a["title"]))]
    focus = list(dict.fromkeys([r["type"] for r in recent] + sorted(mine, key=lambda k: -mine[k]["count"])))[:4]

    ids = [s for s in dict.fromkeys(x.strip() for x in styles.split(",")) if s in _sh.STYLE_BY_ID]
    mk = market_of(t)
    legends, scores = [], None
    try:
        args = (t,) if mk == "KR" else (t, await usd_krw_rate())
        m = await _cached(("style-metrics", t), TTL_STYLE_METRICS, _sh.kr_metrics if mk == "KR" else _sh.us_metrics, *args)
        legends, scores = _sh.evaluate_many(ids, m), _scorecard(m)
    except Exception as e:
        print(f"⚠️ 투자 대가 점검 실패({t}): {e}")

    prompt = _insight_prompt(target["display_name"], recent, focus, mine, pooled["types"], legends, scores)
    ai_key = ("insight-ai", prompt)
    ai, ai_error = detail_cache.get(ai_key), None
    if ai is None:
        try:
            raw = parse_json_text(await call_groq(INSIGHT_SYSTEM, prompt, max_tokens=1500, temperature=0.3, json_mode=True))
            ai = detail_cache.set(ai_key, _clean_insight(raw, {l["id"] for l in legends}), TTL_INSIGHT_AI)
        except Exception as e:
            print(f"⚠️ 토론 AI 실패({t}): {e}")
            ai_error = ai_error_reason(e) or "AI가 지금 답하지 못했어요. 숫자 기록은 그대로 볼 수 있어요."
    names = {l["id"]: l["name"] for l in legends}
    if ai:
        ai = {**ai, "legends": [{**l, "name": names[l["id"]]} for l in ai["legends"]]}
    return {
        "ticker": t, "name": target["display_name"],
        "recent": recent[:8],
        "types": [{"id": k, "label": _ev.LABEL[k], "mine": mine.get(k) or {"count": 0}, "pooled": pooled["types"].get(k) or {"count": 0}}
                  for k in focus],
        "pooled_stocks": pooled["stocks"],
        "legends": [{"id": l["id"], "name": l["name"], "label": l["label"], "verdict": l["verdict"]} for l in legends],
        "ai": ai, "ai_error": ai_error,
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
    }


# ──────────────────────────────────────────────────────────────
# 검색창 자동완성: 글자를 치면 국내·미국 종목 후보 (stock_search.py)
# ──────────────────────────────────────────────────────────────
from stock_search import clean_query, search_stocks

TTL_SEARCH = 300


@app.get("/api/search")
async def search_api(q: str = ""):
    """종목 검색. 한글 이름·영문 이름·티커·종목 코드로 찾음 (5분 캐시, 네이버가 안 되면 내 종목 목록으로 대체)"""
    q = clean_query(q)
    if not q:
        return {"items": []}
    items = await _cached(("search", q.lower()), TTL_SEARCH, search_stocks, q, 8)
    return {"q": q, "items": items}


# ──────────────────────────────────────────────────────────────
# AI 주식 헬퍼 챗봇 (chat_helper.py): 질문 속 종목의 실제 자료를 모아 AI에게 근거로 주고, 안 되면 자료만 정리해 답함
# ──────────────────────────────────────────────────────────────
import chat_helper as _chat

_chat_rows_cache = {"rows": None}


def _chat_rows() -> list:
    """질문에서 종목을 찾을 때 쓰는 이름표: 국내 상장 전체 + 앱에 등록된 미국 대표 종목 (한 번만 만들어 둠)"""
    if _chat_rows_cache["rows"] is None:
        from stock_price import TICKER_MAP, get_krx_listing
        rows = [{"ticker": i["Code"], "name": i["Name"], "market": "KR"} for i in get_krx_listing()]
        rows += [{"ticker": v["ticker"], "name": v["name"], "market": "US"} for v in TICKER_MAP.values()]
        _chat_rows_cache["rows"] = rows
    return _chat_rows_cache["rows"]


class ChatIn(BaseModel):
    message: str = Field(max_length=4000)
    history: list[dict] = Field(default=[], max_length=60)        # 이번 질문 이전의 대화 [{role, content}]. 개수 제한: 터무니없이 큰 요청으로 AI 사용량을 쓰는 것 방지
    use_my_data: bool = False       # 켜면 내 모의투자 보유 종목과 관심목록을 참고 자료로 함께 보냄 (AI 서비스로 전달됨)
    watchlist: list[str] = Field(default=[], max_length=100)       # 관심목록 종목 이름들 (use_my_data일 때만 씀)


async def _chat_stock_facts(s: dict, fx: float) -> dict:
    """종목 하나의 자료: 숫자 지표 + 투자 스타일 점검 + 회사 소개 + 최근 뉴스 (일부가 실패해도 나머지는 씀)"""
    t, mk = s["ticker"], s["market"]
    facts = {"ticker": t, "name": s["name"], "market": mk}
    try:
        args = (t,) if mk == "KR" else (t, fx)
        m = await _cached(("style-metrics", t), TTL_STYLE_METRICS,
                          _sh.kr_metrics if mk == "KR" else _sh.us_metrics, *args)
        facts["metrics"] = _sh.public_metrics(m)
        facts["styles"] = _sh.evaluate_many(list(_sh.STYLE_BY_ID), m)
    except Exception as e:
        print(f"⚠️ 챗봇 지표 조회 실패({t}): {e}")
    try:
        facts["profile"] = (await stock_profile(t)).get("sentences") or []
    except Exception:
        pass
    try:
        news = await _cached_async(("chat-news", t), 600, lambda: get_stock_news(s["name"], t, count=5))
        facts["news"] = [{"title": n["title"], "tone": classify_headline(n["title"])} for n in news[:4]]
    except Exception:
        pass
    return facts


@app.post("/api/chat")
async def chat_api(body: ChatIn):
    """AI 주식 헬퍼 챗봇. 종목 이름이 나오면 그 종목의 실제 자료를 근거로 답함 (자료에 없는 말은 하지 않도록 지시)"""
    question = _chat.clean_message(body.message)
    if not question:
        return {"error": "질문을 입력해 주세요."}
    history = _chat.trim_history(body.history)

    mentions = _chat.find_mentions(question, _chat_rows())
    if len(mentions) < _chat.MAX_STOCKS:
        # 이름표에 없는 종목(미국 종목 등)은 질문의 단어를 검색에 던져서, 이름이 정확히 같은 것만 인정
        for cand in _chat.candidate_tokens(question, [m["name"] for m in mentions]):
            cand = _chat.ALIASES.get(cand, cand)
            try:
                found = await _cached(("search", cand.lower()), TTL_SEARCH, search_stocks, cand, 8)
            except Exception:
                continue
            hit = _chat.pick_exact(cand, found)
            if hit and all(hit["ticker"] != m["ticker"] for m in mentions) and len(mentions) < _chat.MAX_STOCKS:
                mentions.append(hit)
    fx = await usd_krw_rate()
    sem = asyncio.Semaphore(3)

    async def one(s):
        async with sem:
            return await _chat_stock_facts(s, fx)

    stock_facts = list(await asyncio.gather(*(one(s) for s in mentions))) if mentions else []

    texts = [_chat.format_stock_facts(f) for f in stock_facts]
    if body.use_my_data:
        acct = sim.load_account()
        view, _ = await _sim_view(acct)
        texts.append(_chat.format_holdings(view["positions"]))
        texts.append(_chat.format_watchlist(body.watchlist))

    prompt = _chat.compose_user_prompt(question, history, texts)
    mentioned = [{"ticker": f["ticker"], "name": f["name"], "market": f["market"]} for f in stock_facts]
    try:
        reply = (await call_groq(_chat.SYSTEM_PROMPT, prompt, max_tokens=700, temperature=0.3)).strip()
        if not reply:
            raise RuntimeError("빈 응답")
        return {"reply": reply, "ai": True, "stocks": mentioned}
    except Exception as e:
        print(f"⚠️ 챗봇 AI 응답 실패: {e}")
        limited = "(TPD)" in str(e) or "tokens per day" in str(e)
        reason = ("AI 무료 사용량(하루 한도)을 거의 다 써서 지금은 AI가 답할 수 없어요." if limited
                  else "지금은 AI가 답을 만들지 못했어요.")
        return {"reply": _chat.fallback_answer(question, stock_facts, reason), "ai": False, "stocks": mentioned, "note": reason}


# ──────────────────────────────────────────────────────────────
# 상세 화면 캔들(양봉·음봉)+거래량 차트와 실시간 시세 (market_rank.candles_for_period)
# ──────────────────────────────────────────────────────────────
from market_rank import CANDLE_PERIODS, INTRADAY as _INTRADAY, candles_for_period
from stock_price import kr_yf_symbol

TTL_CANDLES_INTRADAY = 20     # 분봉은 20초
TTL_CANDLES_DAILY = 60        # 일봉은 1분 (오늘 봉이 장중에 계속 바뀜)
TTL_LIVE = 3                  # 실시간 시세는 3초


@app.get("/api/chart/candles")
async def candles_api(ticker: str = "", period: str = "1m"):
    """기간별 캔들 [{t, o, h, l, c, v}]. 1d·5d는 분봉(5분·15분), 나머지는 일봉"""
    ticker = ticker.strip().upper()
    mk = market_of(ticker)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    if period not in CANDLE_PERIODS:
        return {"error": f"period는 {', '.join(CANDLE_PERIODS)} 중 하나여야 해요."}
    intraday = period in _INTRADAY
    sym = None
    if intraday and mk == "KR":
        sym = await asyncio.to_thread(kr_yf_symbol, ticker)        # 국내 분봉은 yfinance 심볼(.KS/.KQ)이 필요 (한 번 찾으면 기억함)
    try:
        data = await _cached(("candles", ticker, period), TTL_CANDLES_INTRADAY if intraday else TTL_CANDLES_DAILY,
                             candles_for_period, ticker, mk, period, sym)
    except Exception as e:
        print(f"⚠️ 캔들 조회 실패({ticker}, {period}): {e}")
        return {"error": "차트 데이터를 불러오지 못했어요."}
    return {"ticker": ticker, "market": mk, "period": period, "interval": _INTRADAY[period][1] if intraday else "1d", "candles": data}


@app.get("/api/quote/live")
async def live_quote_api(ticker: str = ""):
    """지금 가격과 전일 대비 등락률 (3초 캐시) — 차트 화면이 5초마다 물어봐서 오르내림을 실시간처럼 보여줌"""
    ticker = ticker.strip().upper()
    mk = market_of(ticker)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    q = await _cached(("live", ticker), TTL_LIVE, fetch_price, ticker, mk)
    if q.get("current_price") is None:
        return {"error": "현재가를 확인하지 못했어요."}
    return {"ticker": ticker, "market": mk, "price": q["current_price"], "change_rate": q.get("change_rate"),
            "server_time": _dt.datetime.now(_dt.timezone.utc).isoformat()}


# ───────────────────────────── 한국투자증권(KIS) 내 실계좌 (조회 전용) ─────────────────────────────
import kis_client as _kis

TTL_KIS_BALANCE = 10   # 한투 호출 횟수 제한을 아끼려고 10초 캐시


@app.get("/api/kis/status")
async def kis_status():
    """어느 쪽(실전/모의) 키가 .env에 들어 있는지만 알려줌 (키 값은 절대 내보내지 않음)"""
    return {"configured": _kis.configured(), "read_only": True}


@app.get("/api/kis/balance")
async def kis_balance(env: str = "real"):
    """내 한국투자증권 계좌의 보유 종목·예수금·평가손익. 조회만 하며 주문 기능은 없음"""
    if env not in ("real", "paper"):
        return {"error": "env는 real 또는 paper여야 해요."}
    if not _kis.configured().get(env):
        return {"error": "키가 설정되지 않았어요. .env의 KIS_ 항목을 확인한 뒤 서버를 다시 시작해 주세요.", "not_configured": True}
    try:
        return await _cached(("kis-balance", env), TTL_KIS_BALANCE, _kis.fetch_balance, env)
    except _kis.KisError as e:
        return {"error": str(e)}
    except Exception as e:
        print(f"⚠️ KIS 잔고 조회 실패({env}): {type(e).__name__}")
        return {"error": "잔고를 불러오지 못했어요."}


# ───────────────────────────── 내가 직접 입력한 보유 종목 (예: 토스증권) ─────────────────────────────
import manual_holdings as _mh

_manual_lock = asyncio.Lock()


class ManualIn(BaseModel):
    ticker: str
    name: str | None = None
    qty: float
    avg_price: float      # 평균 매입가 (국내는 원, 미국은 달러)


async def _manual_view(holdings: list) -> dict:
    quotes = await _sim_quotes([h["ticker"] for h in holdings])
    fx = await usd_krw_rate()
    return {**_mh.valuation(holdings, quotes, fx), "source": "manual"}


@app.get("/api/manual/holdings")
async def manual_holdings_list():
    """내가 직접 입력한 보유 종목과 현재 시세로 계산한 평가손익 (입력한 숫자 그대로라 실제 잔고와 다를 수 있음)"""
    return await _manual_view(_mh.load())


@app.post("/api/manual/holdings")
async def manual_holdings_save(item: ManualIn):
    """종목 한 개 추가. 같은 종목을 다시 보내면 수량·평균 매입가를 덮어씀"""
    ticker = item.ticker.strip().upper()
    mk = market_of(ticker)
    if mk is None:
        return {"error": "티커를 확인해 주세요."}
    quote = (await _sim_quotes([ticker]))[ticker]
    if quote["price"] is None:
        return {"error": "이 종목의 현재가를 확인하지 못했어요. 종목을 다시 골라 주세요."}
    try:
        entry = _mh.make_entry(ticker, item.name, mk, item.qty, item.avg_price)
        async with _manual_lock:
            _mh.save(_mh.upsert(_mh.load(), entry))
    except _mh.ManualError as e:
        return {"error": str(e)}
    return await _manual_view(_mh.load())


@app.delete("/api/manual/holdings/{ticker}")
async def manual_holdings_delete(ticker: str):
    async with _manual_lock:
        _mh.save(_mh.remove(_mh.load(), ticker))
    return await _manual_view(_mh.load())


# ───────────────────────────── 내 종목 점검 (실계좌 + 직접 입력 합산, 조회·참고용) ─────────────────────────────
import portfolio_review as _pr

TTL_REVIEW_SUMMARY = 1800


async def _review_data() -> dict:
    """한국투자증권 실계좌와 직접 입력한 종목을 합쳐 숫자(비중·손익)와 살펴볼 점을 계산. 종목별 의견은 simulator.judge(규칙)"""
    kis_pos, cash = [], None
    if _kis.configured().get("real"):
        try:
            bal = await _cached(("kis-balance", "real"), TTL_KIS_BALANCE, _kis.fetch_balance, "real")
            kis_pos = bal.get("positions") or []
            if kis_pos:   # 한투에 종목이 없으면 예수금 0은 '현금 없음'이 아니라 '다른 증권사 계좌를 쓴다'는 뜻일 수 있어 빼 둠
                cash = (bal.get("summary") or {}).get("cash")
        except Exception as e:
            print(f"⚠️ 내 종목 점검: KIS 잔고 조회 실패({type(e).__name__})")
    manual_pos = (await _manual_view(_mh.load()))["positions"]
    positions = _pr.merge_positions(kis_pos, manual_pos)
    if not positions:
        return {"empty": True}
    facts = _pr.portfolio_facts(positions, cash)
    advice = await asyncio.gather(*(_advice_for(p) for p in positions if p.get("pnl_rate") is not None))
    by_ticker = {a["ticker"]: a for a in advice}
    rows = []
    for p in positions:
        a = by_ticker.get(p["ticker"])
        rows.append({**p, "stance": a["stance"] if a else None, "label": a["label"] if a else None, "tone": a["tone"] if a else None,
                     "reasons": a["reasons"] if a else [], "notes": a["notes"] if a else [],
                     "news_counts": a["news_counts"] if a else None})
    return {"empty": False, "positions": rows, "facts": facts, "checkpoints": _pr.checkpoints(facts)}


@app.get("/api/portfolio/review")
async def portfolio_review():
    """내 종목 점검: 합산 숫자, 살펴볼 점, 종목별 의견. AI 없이 계산 (참고용이며 투자 자문이 아님)"""
    data = await _review_data()
    return {**data, "generated_at": time.strftime("%Y-%m-%d %H:%M")}


TTL_RISK_STATS = 6 * 3600
_BENCH_SYMBOL = {"KR": "^KS11", "US": "^GSPC"}


def _risk_stats_sync(ticker: str) -> dict:
    target = resolve_detail_target(ticker, "")
    if not target:
        return {}
    series = load_history(target)[0]
    bench = _yf_series(_BENCH_SYMBOL.get(target["market"], "^GSPC"))
    return _pr.risk_stats(series, bench) if series and bench else {}


@app.get("/api/portfolio/stress")
async def portfolio_stress():
    """리스크팀 점검: 비중 15% 넘는 종목, 시장 -10%일 때 예상 손실(베타), 종목별 최근 60일 최저가, 흔들림 큰 종목. 참고용, 주문 아님"""
    data = await _review_data()
    if data["empty"]:
        return {"empty": True}
    sem = asyncio.Semaphore(4)

    async def one(t):
        async with sem:
            try:
                return t, await _cached(("risk-stats", t), TTL_RISK_STATS, _risk_stats_sync, t)
            except Exception as e:
                print(f"⚠️ 리스크 지표 실패({t}): {e}")
                return t, {}

    stats = dict(await asyncio.gather(*(one(p["ticker"]) for p in data["positions"])))
    return {"empty": False, **_pr.stress_test(data["positions"], stats), "generated_at": time.strftime("%Y-%m-%d %H:%M")}


@app.get("/api/portfolio/review/summary")
async def portfolio_review_summary():
    """내 종목 점검의 AI 요약. 한도에 걸리거나 실패하면 같은 계산 결과를 그대로 정리한 글로 대신함"""
    data = await _review_data()
    if data["empty"]:
        return {"summary": "점검할 종목이 아직 없어요.", "ai": False}
    facts, checks = data["facts"], data["checkpoints"]
    items = {r["ticker"]: {**r, "reasons": r["reasons"] or []} for r in data["positions"] if r["label"]}
    prompt = _pr.build_prompt(facts, checks, items)
    key = ("review-summary", prompt)
    hit = detail_cache.get(key)
    if hit is not None:
        return hit
    try:
        text = (await call_groq(_pr.SUMMARY_SYSTEM, prompt, max_tokens=500, temperature=0.3, json_mode=False)).strip()
        if not text:
            raise RuntimeError("빈 응답")
        return detail_cache.set(key, {"summary": text, "ai": True}, TTL_REVIEW_SUMMARY)
    except Exception as e:
        print(f"⚠️ 내 종목 점검 AI 요약 실패: {e}")
        limited = "(TPD)" in str(e) or "tokens per day" in str(e)
        reason = ("AI 무료 사용량(하루 한도)을 거의 다 써서 계산 결과로 대신 정리했어요." if limited
                  else "지금은 AI가 답하지 못해서 계산 결과로 대신 정리했어요.")
        return {"summary": _pr.fallback_summary(facts, checks), "ai": False, "note": reason}


# ───────────────────────────── 접속 보안 (폰 등 다른 기기에서 쓸 때) ─────────────────────────────
# 이 PC(127.0.0.1)에서 직접 쓸 때는 그대로. 다른 기기는 Tailscale 주소(집 모드에서는 집 와이파이도)에서만 들어올 수 있고, 비밀번호 로그인이 필요함.
# 비밀번호를 설정하지 않았다면 다른 기기는 모두 막힘. 설정: 비밀번호 설정.bat (set_password.py)
import security as _sec
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import Field
from dotenv import load_dotenv as _load_dotenv

_load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
_login_limiter = _sec.LoginLimiter()
_rate_limiter = _sec.RateLimiter(limit=300, window_sec=60)
_PROXY_HEADERS = ("x-forwarded-for", "forwarded", "x-real-ip", "x-forwarded-host")
_DENY_MESSAGES = {
    "blocked_network": "이 주소에서는 접속할 수 없어요. Tailscale 안에서만 쓸 수 있어요.",
    "password_not_set": "다른 기기에서 쓰려면 먼저 이 PC에서 '비밀번호 설정.bat'으로 비밀번호를 정해 주세요.",
    "login_required": "로그인이 필요해요.",
}


_ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
_env_mtime = os.path.getmtime(_ENV_PATH) if os.path.exists(_ENV_PATH) else None


def _sync_auth_env(path: str = None) -> bool:
    """.env가 바뀌었으면(비밀번호 설정.bat) 로그인 설정 두 값만 다시 읽음 → 서버를 다시 켜지 않아도 새 비밀번호가 바로 적용되고,
    비밀 값이 바뀌어서 이미 로그인한 모든 기기가 로그아웃됨. (서버가 켜진 뒤 한 번도 안 바뀌었으면 아무것도 안 함)"""
    global _env_mtime
    from dotenv import dotenv_values
    path = path or _ENV_PATH
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return False
    if mtime == _env_mtime:
        return False
    _env_mtime = mtime
    vals = dotenv_values(path)
    for key in ("APP_PASSWORD_HASH", "APP_SESSION_SECRET"):
        os.environ[key] = (vals.get(key) or "").strip()
    print("🔑 .env가 바뀌어서 로그인 설정을 다시 읽었어요 (이미 로그인한 기기는 로그아웃돼요)")
    return True


def _auth_config():
    _sync_auth_env()
    h = os.getenv("APP_PASSWORD_HASH", "").strip()
    s = os.getenv("APP_SESSION_SECRET", "").strip()
    return h, s, bool(h and s)


def _allow_lan() -> bool:
    """집 와이파이 같은 내부망 접속을 허용할지. 기본은 꺼짐(Tailscale만). 집에서만 '폰용 시작(집 와이파이).bat'으로 켬"""
    return os.getenv("APP_ALLOW_LAN", "").strip() == "1"


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _is_proxied(request: Request) -> bool:
    return any(k in request.headers for k in _PROXY_HEADERS)


@app.middleware("http")
async def access_guard(request: Request, call_next):
    host, path = _client_ip(request), request.url.path
    _, secret, configured = _auth_config()
    authed = _sec.verify_session(request.cookies.get(_sec.COOKIE_NAME), secret)
    allowed, status, reason = _sec.decide_access(host=host, proxied=_is_proxied(request), path=path, authed=authed, configured=configured, allow_lan=_allow_lan())
    if not allowed:
        if reason != "login_required":
            print(f"🔒 접속 차단({reason}): {host} {request.method} {path}")      # 주소만 기록하고 비밀번호·쿠키는 남기지 않음
        return JSONResponse({"error": _DENY_MESSAGES[reason], "code": reason}, status_code=status)
    if reason == "local":
        if not _sec.local_request_ok(request.headers.get("origin"), request.headers.get("host")):
            print(f"🔒 이 PC로 온 낯선 요청 차단: Host={request.headers.get('host')} Origin={request.headers.get('origin')} {request.method} {path}")
            return JSONResponse({"error": "허용되지 않은 요청이에요.", "code": "bad_origin"}, status_code=403)
    else:
        if not _rate_limiter.allow(host):
            return JSONResponse({"error": "요청이 너무 많아요. 잠시 뒤 다시 시도해 주세요.", "code": "rate_limited"}, status_code=429, headers={"Retry-After": "30"})
        if not _sec.same_origin_ok(request.method, request.headers.get("origin"), request.headers.get("host")):
            print(f"🔒 다른 사이트에서 온 요청 차단: {host} {request.method} {path}")
            return JSONResponse({"error": "허용되지 않은 요청이에요.", "code": "bad_origin"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"           # 계좌·보유 종목 응답이 기기에 캐시로 남지 않게
    else:
        response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
    return response


class LoginIn(BaseModel):
    password: str = Field(max_length=200)


@app.get("/api/auth/status")
async def auth_status(request: Request):
    """화면이 로그인 화면을 보여줄지 정함: 이 PC에서 직접 쓰면 로그인 불필요"""
    _, secret, configured = _auth_config()
    local = _sec.is_loopback(_client_ip(request)) and not _is_proxied(request)
    authed = _sec.verify_session(request.cookies.get(_sec.COOKIE_NAME), secret)
    return {"required": not local, "configured": configured, "authenticated": local or authed}


@app.post("/api/auth/login")
async def auth_login(body: LoginIn, request: Request):
    ip = _client_ip(request)
    wait = _login_limiter.locked_for(ip)
    if wait:
        return JSONResponse({"error": f"비밀번호를 여러 번 틀려서 잠시 막았어요. {max(1, -(-wait // 60))}분 뒤에 다시 시도해 주세요.", "code": "locked"}, status_code=429, headers={"Retry-After": str(wait)})
    stored, secret, configured = _auth_config()
    if configured and await asyncio.to_thread(_sec.verify_password, body.password, stored):     # 해시 계산이 느려서 스레드에서 (서버가 멈추지 않게)
        _login_limiter.ok(ip)
        resp = JSONResponse({"ok": True})
        resp.set_cookie(_sec.COOKIE_NAME, _sec.make_session(secret), max_age=_sec.SESSION_DAYS * 86400, httponly=True,
                        samesite="strict", secure=request.url.scheme == "https", path="/")
        print(f"🔓 로그인 성공: {ip}")
        return resp
    locked = _login_limiter.fail(ip)
    print(f"🔒 로그인 실패: {ip}" + (" → 잠금" if locked else ""))
    return JSONResponse({"error": "비밀번호가 맞지 않아요.", "code": "bad_password"}, status_code=401)


@app.post("/api/auth/logout")
async def auth_logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(_sec.COOKIE_NAME, path="/")
    return resp


def _mount_web():
    """frontend/dist(빌드한 화면)가 있으면 이 서버가 함께 내려줌. 빌드 폴더만 열고 프로젝트의 다른 파일(.env, data 등)은 열지 않음"""
    from fastapi.staticfiles import StaticFiles
    dist = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "dist")
    if os.path.isfile(os.path.join(dist, "index.html")) and not any(getattr(r, "name", "") == "web" for r in app.routes):
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
