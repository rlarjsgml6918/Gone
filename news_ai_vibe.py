# news_ai_vibe.py
import asyncio
import json
import aiohttp
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import os
import warnings
from dotenv import load_dotenv
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from urllib.parse import quote

# Groq API Key (OpenAI 호환) - .env 파일에서 읽어옵니다
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
# 사용할 모델 (.env의 GROQ_MODEL로 변경 가능). 20b보다 큰 120b가 실존 종목을 훨씬 잘 고름
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
if not GROQ_API_KEY:
    raise RuntimeError("GROQ_API_KEY가 설정되지 않았습니다. .env.example을 참고해 .env 파일을 만들어주세요.")

async def get_news_titles(keyword, count=10):
    print(f"🔍 '{keyword}' 관련 뉴스를 안전하게 가져오는 중...")
    url = f"https://news.google.com/rss/search?q={quote(keyword)}&hl=ko&gl=KR&ceid=KR:ko"

    timeout = aiohttp.ClientTimeout(total=10)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                text = await resp.text()
        soup = BeautifulSoup(text, 'html.parser')
        items = soup.find_all('item')

        news_list = []
        for item in items[:count]:
            title = item.find('title').get_text()
            news_list.append({"title": title})
        return news_list
    except asyncio.TimeoutError:
        print(f"⏱️ 타임아웃: '{keyword}' 뉴스 수집을 실패했습니다.")
        return []
    except Exception as e:
        print(f"❌ 뉴스 수집 중 에러: {e}")
        return []

async def analyze_trends_with_ai(keyword, news_items):
    print("🤖 Groq AI가 뉴스를 읽고 수혜주를 분석하는 중...")
    news_titles = "\n".join([f"- {item['title']}" for item in news_items])

    prompt = f"""키워드: {keyword}
뉴스:
{news_titles}
요청:
1. 시장 트렌드를 3개 요약 문장으로 trend_summary 배열에 담기.
2. 검색 키워드에 맞춰 AI가 스스로 3~4개의 세부 카테고리(밸류체인 및 파생 테마)를 나누어 분석하고, 각 카테고리별로 코스닥 중소형주·전문 부품/솔루션 기업을 위주로 3~4개씩 추천할 것.
3. **중요: 반드시 KRX(코스피·코스닥) 또는 미국 증시(나스닥·뉴욕)에 상장된 실존 기업명 또는 티커만 추천할 것. 확실하지 않은 종목은 절대 생성하지 말 것.**
   - 한국 종목: company_name에 KRX에 등록된 정확한 종목명만 쓸 것 (예: "한미반도체"). 괄호·코드·설명을 붙이지 말 것.
   - 미국 종목: "한글명(영문 정식 회사명, 티커)" 형식으로 쓸 것 (예: "엔비디아(NVIDIA Corporation, NVDA)").
   - 실존 여부가 조금이라도 의심되면 그 종목은 빼고, 차라리 잘 알려진 대표 기업을 넣을 것.
4. 반환 JSON 형식은 아래와 같이 정확히 따를 것:
{{
  "trend_summary": ["요약1", "요약2", "요약3"],
  "categories": [
    {{
      "category_name": "카테고리명",
      "category_desc": "해당 카테고리가 수혜를 받는 이유 한 줄",
      "stocks": [
        {{
          "company_name": "한미반도체 또는 엔비디아(NVIDIA Corporation, NVDA)",
          "tag": "핵심 키워드",
          "reason": "구체적인 수혜 이유"
        }}
      ]
    }}
  ]
}}
"""

    api_url = "https://api.groq.com/openai/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are a professional financial analyst. You must write ALL output values (trend_summary, company_name, reason) strictly in natural, fluent Korean. Do not use English in the values. Only output valid JSON matching the requested format."
            },
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
        "reasoning_effort": "low",
        #response_format": {"type": "json_object"}
    }

    timeout = aiohttp.ClientTimeout(total=60)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(api_url, headers=headers, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    text = data["choices"][0]["message"]["content"] or ""
                    print(f"📥 Groq 응답 수신 ({len(text)}자)")

                    # 1. 마크다운 코드블록 제거
                    text = text.strip()
                    if text.startswith('```'):
                        lines = text.splitlines()
                        if lines[0].strip().startswith('```'):
                            lines = lines[1:]
                        if lines and lines[-1].strip().startswith('```'):
                            lines = lines[:-1]
                        text = '\n'.join(lines).strip()

                    # 2. JSON 파싱 (주가 조회는 main.py에서 한 번만 수행)
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError as jde:
                        print(f"⚠️ JSON 파싱 실패: {jde}\n원문 앞부분: {text[:300]}")
                        raise ValueError("AI 응답을 JSON으로 해석하지 못했습니다.") from jde

                else:
                    text = await resp.text()
                    raise Exception(f"Groq API 서버 응답 에러 (코드: {resp.status}): {text}")
    except asyncio.TimeoutError:
        raise Exception("Groq API 서버 타임아웃")
