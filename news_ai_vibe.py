# news_ai_vibe.py
import asyncio
import json
import aiohttp
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from stock_price import enrich_categories_with_price

# Groq API Key (OpenAI 호환)
GROQ_API_KEY = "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"

async def get_news_titles(keyword, count=10):
    print(f"🔍 '{keyword}' 관련 뉴스를 안전하게 가져오는 중...")
    url = f"https://news.google.com/rss/search?q={keyword}&hl=ko&gl=KR&ceid=KR:ko"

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
4. 반환 JSON 형식은 아래와 같이 정확히 따를 것:
{{
  "trend_summary": ["요약1", "요약2", "요약3"],
  "categories": [
    {{
      "category_name": "카테고리명",
      "category_desc": "해당 카테고리가 수혜를 받는 이유 한 줄",
      "stocks": [
        {{
          "company_name": "종목명(또는 영문티커)",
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
        "model": "openai/gpt-oss-20b",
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

                    # 디버깅: Groq API 원본 응답 로그 출력
                    print(f"📥 Groq API 응답 (choices[0]): {data.get('choices', [{}])[0].get('message', {}).get('content', 'content 필드가 없음')}")
                    print(f"📥 응답 완전 JSON: {data}")

                    text = data["choices"][0]["message"]["content"]

                    # 1. 마크다운 코드블록 제거
                    text = text.strip()
                    if text.startswith('```'):
                        lines = text.splitlines()
                        if lines[0].strip().startswith('```'):
                            lines = lines[1:]
                        if lines and lines[-1].strip().startswith('```'):
                            lines = lines[:-1]
                        text = '\n'.join(lines).strip()

                    # 2. 백엔드에서 JSON 파싱 검증
                    try:
                        parsed_json = json.loads(text)
                        # 주가 정보 추가
                        if "categories" in parsed_json:
                            categories_enriched = enrich_categories_with_price(parsed_json["categories"])
                            result = {
                                "trend_summary": parsed_json.get("trend_summary", []),
                                "categories": categories_enriched
                            }
                            return json.dumps(result, ensure_ascii=False)
                        # 검증 통과 시 문자열로 직렬화하여 반환하거나 그대로 반환
                        return json.dumps(parsed_json, ensure_ascii=False)
                    except json.JSONDecodeError as jde:
                        print(f"⚠️ JSON 파싱 실패, 원본 텍스트 반환: {jde}")
                        return text

                else:
                    text = await resp.text()
                    raise Exception(f"Groq API 서버 응답 에러 (코드: {resp.status}): {text}")
    except asyncio.TimeoutError:
        raise Exception("Groq API 서버 타임아웃")
    except Exception as e:
        raise Exception(str(e))
