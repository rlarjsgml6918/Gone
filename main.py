# main.py
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from news_ai_vibe import get_news_titles, analyze_trends_with_ai
from stock_price import enrich_categories_with_price
import json

app = FastAPI(title="Geoni's Stock Vibe API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 💡 [핵심 전략] 결과를 기억해 둘 메모리 공간(딕셔너리)을 만듭니다.
search_cache = {}

@app.get("/api/analyze")
async def analyze_keyword(keyword: str = "AI 안경"):

    # 💡 1. 캐시 확인: 방명록에 있는 키워드면 구글 안 거치고 즉시 반환! (0.1초 컷)
    if keyword in search_cache:
        print(f"⚡ [캐시 적중] '{keyword}' - 저장된 결과를 즉시 반환합니다!")
        cached = search_cache[keyword]
        # 캐시된 결과에도 주가 정보 추가 (실시간성 보장)
        try:
            parsed = json.loads(cached)
            if "categories" in parsed:
                parsed["categories"] = enrich_categories_with_price(parsed["categories"])
                # trend_summary 유지
                return {"keyword": keyword, "ai_analysis": json.dumps(parsed, ensure_ascii=False)}
        except Exception as e:
            print(f"⚠️ 캐시 파싱 실패: {e}")
        return {"keyword": keyword, "ai_analysis": cached}

    print(f"🌐 웹에서 '{keyword}' 새로운 분석 요청 (최초 1회는 AI 대기 필요)")
    try:
        news_data = await get_news_titles(keyword, count=5)
        if not news_data:
            return {"error": "뉴스를 가져오지 못했습니다."}

        ai_result = await analyze_trends_with_ai(keyword, news_data)

        # 💡 2. 캐시 저장: AI가 힘들게 분석한 결과를 다음 사람을 위해 저장해둡니다.
        search_cache[keyword] = ai_result

        # 응답 구조 검증 및 안전 처리
        try:
            parsed = json.loads(ai_result)

            # 주가 조회 성공 여부와 상관없이 AI 분석 결과는 최대한 유지
            # 다만, stocks가 아예 없는 카테고리는 필터링
            if "categories" in parsed:
                valid_categories = []
                total_valid_stocks = 0
                for cat in parsed["categories"]:
                    stocks = cat.get("stocks", [])
                    if isinstance(stocks, list) and len(stocks) > 0:
                        valid_categories.append(cat)
                        # 주가 조회 성공한 종목 수 계산
                        total_valid_stocks += sum(1 for s in stocks if s.get("current_price") is not None)
                    else:
                        print(f"⚠️ 종목이 없는 카테고리 제외: {cat.get('category_name', 'Unknown')}")

                parsed["categories"] = valid_categories

                # 모든 종목이 주가 조회 실패하더라도 AI 결과는 반환하되,
                # 로그로 상황만 알림
                if total_valid_stocks == 0:
                    print(f"⚠️ 모든 추천 종목의 주가 조회 실패 (키워드: {keyword})")

            # 카테고리 자체가 하나도 없으면 에러 반환
            if not parsed.get("categories") or len(parsed["categories"]) == 0:
                return {"error": "AI가 분석한 수혜주 카테고리가 없습니다. 다른 키워드로 시도해주세요."}

            ai_result = json.dumps(parsed, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️ 응답 검증 실패: {e}")

        return {
            "keyword": keyword,
            "ai_analysis": ai_result
        }
    except asyncio.TimeoutError:
        return {"error": "현재 구글 AI 서버에 사용자가 많아 지연되고 있습니다. 잠시 후 다시 시도해주세요."}
    except Exception as e:
        # 429 쿼터 초과/503 등 에러 메시지 정리
        msg = str(e)
        if "429" in msg or "quota" in msg.lower():
            error_msg = "API 사용 한도가 초과되었습니다. 잠시 후 다시 시도해주세요."
        elif "503" in msg or "High demand" in msg:
            error_msg = "현재 구글 AI 서버에 사용자가 많아 지연되고 있습니다. 잠시 후 다시 시도해주세요."
        else:
            error_msg = f"분석 중 에러가 발생했습니다: {msg}"
        return {"error": error_msg}