# main.py
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from news_ai_vibe import get_news_titles, analyze_trends_with_ai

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
        return {"keyword": keyword, "ai_analysis": search_cache[keyword]}

    print(f"🌐 웹에서 '{keyword}' 새로운 분석 요청 (최초 1회는 AI 대기 필요)")
    try:
        news_data = await get_news_titles(keyword, count=5)
        if not news_data:
            return {"error": "뉴스를 가져오지 못했습니다."}

        ai_result = await analyze_trends_with_ai(keyword, news_data)

        # 💡 2. 캐시 저장: AI가 힘들게 분석한 결과를 다음 사람을 위해 저장해둡니다.
        search_cache[keyword] = ai_result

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