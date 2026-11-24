# main.py
import asyncio
import copy
import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from news_ai_vibe import get_news_titles, analyze_trends_with_ai
from stock_price import enrich_categories_with_price

app = FastAPI(title="Geoni's Stock Vibe API")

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

    return {
        "keyword": keyword,
        "ai_analysis": json.dumps(result, ensure_ascii=False),
    }
