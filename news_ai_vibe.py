# news_ai_vibe.py
import asyncio
import json
import aiohttp
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import os
import re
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

async def analyze_trends_with_ai(keyword, news_items, kr_candidates=None, price_rule: str = ""):
    """kr_candidates: 실제 상장된 한국 종목명 후보. 주어지면 한국 종목은 이 목록 안에서만 고르게 함
    (AI가 그럴듯한 가짜 종목명을 지어내는 문제를 막기 위함)"""
    print("🤖 Groq AI가 뉴스를 읽고 수혜주를 분석하는 중...")
    news_titles = "\n".join([f"- {item['title']}" for item in news_items])
    candidate_rule = ""
    if kr_candidates:
        candidate_rule = (
            "\n   - **한국 종목은 아래 '한국 종목 후보' 목록에 있는 이름만 그대로 쓸 것. 목록에 없는 한국 종목은 절대 쓰지 말 것.**"
            f"\n   - 한국 종목 후보 ({len(kr_candidates)}개, 모두 실제 상장 종목): {', '.join(kr_candidates)}"
        )
    if price_rule:
        candidate_rule += f"\n   - **가격 조건: 1주 가격이 {price_rule}인 종목만 추천할 것.** (미국 종목은 원화로 환산해 판단)"

    prompt = f"""키워드: {keyword}
뉴스:
{news_titles}
요청:
1. 시장 트렌드를 3개 요약 문장으로 trend_summary 배열에 담기.
2. 검색 키워드에 맞춰 AI가 스스로 3~4개의 세부 카테고리(밸류체인 및 파생 테마)를 나누어 분석하고, 각 카테고리별로 3~4개씩 추천할 것. 한국 종목(코스닥 중소형주·전문 부품/솔루션 기업 위주)과 미국 종목을 섞어서, 관련된 미국 상장 기업이 있으면 카테고리마다 미국 종목을 1개 이상 넣을 것.
3. **중요: 반드시 KRX(코스피·코스닥) 또는 미국 증시(나스닥·뉴욕)에 상장된 실존 기업명 또는 티커만 추천할 것. 확실하지 않은 종목은 절대 생성하지 말 것.**
   - 한국 종목: company_name에 KRX에 등록된 정확한 종목명만 쓸 것 (예: "한미반도체"). 괄호·코드·설명을 붙이지 말 것.
   - 미국 종목: "한글명(영문 정식 회사명, 티커)" 형식으로 쓸 것 (예: "엔비디아(NVIDIA Corporation, NVDA)").
   - 실존 여부가 조금이라도 의심되면 그 종목은 빼고, 차라리 잘 알려진 대표 기업을 넣을 것.{candidate_rule}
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

    system = ("You are a professional financial analyst. You must write ALL output values "
              "(trend_summary, company_name, reason) strictly in natural, fluent Korean. "
              "Do not use English in the values. Only output valid JSON matching the requested format.")
    text = await call_groq(system, prompt, max_tokens=4096, json_mode=True)
    return parse_json_text(text)  # 주가 조회는 main.py에서 한 번만 수행


# 키워드와 테마 이름이 글자로는 안 겹치는 흔한 동의어 (예: '원전' ↔ '원자력발전')
THEME_ALIASES = {
    "원전": ["원자력"], "원자력": ["원전"], "배터리": ["2차전지"], "이차전지": ["2차전지"], "2차전지": ["배터리"],
    "전기차": ["2차전지", "전기차"], "휴머노이드": ["로봇"], "로봇": ["휴머노이드"], "인공지능": ["AI"], "AI": ["인공지능"],
    "방산": ["방위산업"], "방위산업": ["방산"], "제약": ["바이오"], "바이오": ["제약"], "비만": ["비만치료제"],
    "자율주행": ["자율주행차"], "우주": ["우주항공"], "조선": ["조선"], "가상화폐": ["비트코인", "가상화폐"], "코인": ["비트코인"],
}


def _bigrams(text: str) -> set:
    t = re.sub(r"\s+", "", text.lower())
    return {t[i:i + 2] for i in range(len(t) - 1)}


def rank_themes(keyword: str, texts: list, themes: list, top: int = 30) -> list:
    """AI에게 보낼 테마를 미리 추림 (무료 등급 분당 토큰 한도 때문에 265개 전체를 보내지 않음).
    키워드·동의어가 테마 이름에 들어가면 큰 점수, 키워드·뉴스 제목과 겹치는 두 글자 조각 수만큼 작은 점수"""
    words = [keyword] + THEME_ALIASES.get(keyword, []) + [w for k, v in THEME_ALIASES.items() if k in keyword for w in v]
    key_grams = set().union(*(_bigrams(w) for w in words))
    news_grams = _bigrams(" ".join(texts))
    scored = []
    for t in themes:
        name = t["name"].lower()
        grams = _bigrams(name)
        score = 10 * sum(1 for w in words if w.lower() in name) + 3 * len(grams & key_grams) + len(grams & news_grams) / max(len(grams), 1)
        if score >= 1:
            scored.append((score, t))
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored[:top]]


def valid_theme_ids(raw, allowed: set, max_n: int = 4) -> list:
    """AI가 고른 테마 번호 중 실제 목록에 있는 것만 (순서 유지, 중복 제거, 최대 max_n개)"""
    out = []
    for x in raw if isinstance(raw, list) else []:
        try:
            n = int(x)
        except (TypeError, ValueError):
            continue
        if n in allowed and n not in out:
            out.append(n)
        if len(out) == max_n:
            break
    return out


async def select_themes(keyword: str, news_items: list, themes: list, max_n: int = 4) -> list:
    """네이버 테마 목록(닫힌 선택지) 중 키워드와 관련된 테마 번호를 AI가 고름"""
    theme_lines = "\n".join(f"[{t['no']}] {t['name']}" for t in themes)
    headlines = "\n".join(f"- {a['title']}" for a in news_items[:10])
    system = "You map a Korean stock keyword to related themes. Choose only from the given list. Output JSON only."
    user = f"""키워드: {keyword}
관련 뉴스:
{headlines}

아래 네이버 증권 테마 목록에서 이 키워드와 가장 직접 관련된 테마를 최대 {max_n}개 고르세요.
목록에 있는 번호만 쓰고, 관련이 약하면 적게 골라도 됩니다.

테마 목록:
{theme_lines}

반환 형식: {{"theme_ids": [번호, 번호]}}"""
    data = parse_json_text(await call_groq(system, user, max_tokens=800, temperature=0.0, json_mode=True))
    return valid_theme_ids((data or {}).get("theme_ids"), {t["no"] for t in themes}, max_n)


# ──────────────────────────────────────────────────────────────
# Groq 공통 호출
# ──────────────────────────────────────────────────────────────
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

async def call_groq(system: str, user: str, max_tokens: int = 2048, temperature: float = 0.3,
                    json_mode: bool = False) -> str:
    """Groq(OpenAI 호환) 채팅 API를 호출해 응답 텍스트를 반환합니다.
    json_mode=True면 Groq의 JSON 모드로 항상 문법상 올바른 JSON만 받음 (프롬프트에 JSON 지시가 있어야 함)"""
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {GROQ_API_KEY}"}
    payload = {
        "model": GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": "low",
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    timeout = aiohttp.ClientTimeout(total=60)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for attempt in range(2):
                async with session.post(GROQ_URL, headers=headers, json=payload) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        text = data["choices"][0]["message"]["content"] or ""
                        print(f"📥 Groq 응답 수신 ({len(text)}자)")
                        return text.strip()
                    body = await resp.text()
                    # 무료 등급은 분당 토큰 한도(8,000)가 작아 다른 AI 기능과 겹치면 걸림 → 1분 이내면 한 번 기다렸다 재시도.
                    # 하루 한도(TPD)는 기다려도 소용없으니 바로 실패
                    wait = _retry_after_seconds(body) if resp.status == 429 else None
                    per_day = "per day" in body or "(TPD)" in body
                    if attempt == 0 and wait is not None and wait <= GROQ_RETRY_MAX_WAIT and not per_day:
                        print(f"⏳ Groq 분당 한도 → {wait:.1f}초 뒤 재시도")
                        await asyncio.sleep(wait + 0.5)
                        continue
                    # JSON 모드 검사에 걸리면 Groq가 답을 버리고 400을 줌. 버린 답(failed_generation)이 멀쩡하면 그대로 쓰고,
                    # 아니면 JSON 모드를 끄고 한 번 더 (받은 글은 parse_json_text가 처리)
                    if resp.status == 400 and "json_validate_failed" in body:
                        recovered = _recover_failed_json(body)
                        if recovered is not None:
                            print("🩹 Groq JSON 검사 실패 → 버려진 답을 그대로 사용")
                            return recovered
                        if attempt == 0:
                            print("🩹 Groq JSON 검사 실패 → JSON 모드 없이 재시도")
                            payload.pop("response_format", None)
                            continue
                    raise Exception(f"Groq API 서버 응답 에러 (코드: {resp.status}): {body}")
    except asyncio.TimeoutError:
        raise Exception("Groq API 서버 타임아웃")


GROQ_RETRY_MAX_WAIT = 60   # 분당 한도는 길어야 1분이면 풀림


def _recover_failed_json(body: str):
    """Groq 400 json_validate_failed 응답에서 failed_generation을 꺼내, 올바른 JSON이면 그 글을 돌려줌. 아니면 None"""
    try:
        gen = json.loads(body)["error"]["failed_generation"]
        json.loads(gen)
        return gen.strip()
    except (ValueError, KeyError, TypeError):
        return None


def ai_error_reason(e) -> str | None:
    """AI 호출 실패를 화면에 보여줄 이유로 바꿈. 새로고침으로 안 풀리는 원인(키·하루 한도)을 구분. AI 오류가 아니면 None"""
    s = str(e)
    if "코드: 401" in s or "invalid_api_key" in s or "GROQ_API_KEY" in s:
        return "AI 키(GROQ_API_KEY)가 잘못됐거나 만료됐어요. .env의 키를 새로 발급한 키로 바꿔 주세요."
    if "(TPD)" in s or "tokens per day" in s:
        return "AI 무료 사용량(하루 한도)을 다 썼어요. 한도가 풀리면(보통 다음 날) 다시 만들어져요."
    if "코드: 429" in s:
        return "AI 요청이 잠깐 몰렸어요. 1~2분 뒤 새로고침해 주세요."
    if "Groq" in s:
        return "AI 서버가 응답하지 않았어요. 잠시 후 새로고침해 주세요."
    return None


def _retry_after_seconds(body: str):
    """Groq 429 메시지의 'try again in 5.12s' / '480ms' / '1m55.7s' / '2h3m1s'에서 대기 시간(초)을 꺼냄"""
    m = re.search(r"try again in ((?:\d+h)?(?:\d+m(?!s))?(?:[\d.]+(?:ms|s))?)", body or "")
    if not m or not m.group(1):
        return None
    total = 0.0
    for num, unit in re.findall(r"([\d.]+)(ms|h|m|s)", m.group(1)):
        total += float(num) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[unit]
    return total

def parse_json_text(text: str):
    """마크다운 코드블록(```json ... ```)을 벗겨내고 JSON으로 파싱합니다."""
    text = (text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as jde:
        print(f"⚠️ JSON 파싱 실패: {jde}\n원문 앞부분: {text[:300]}")
        raise ValueError("AI 응답을 JSON으로 해석하지 못했습니다.") from jde


# ──────────────────────────────────────────────────────────────
# 종목 상세 화면용: 관련 뉴스 / AI 요약 / 관련주
# ──────────────────────────────────────────────────────────────
from email.utils import parsedate_to_datetime
import datetime as dt

KST = dt.timezone(dt.timedelta(hours=9))

async def _fetch_google_news(query: str) -> list:
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
        async with session.get(url) as resp:
            xml = await resp.text()
    soup = BeautifulSoup(xml, "xml")   # html.parser는 <link> 내용을 버리므로 xml 파서 사용
    articles = []
    for item in soup.find_all("item"):
        title = item.title.get_text(strip=True) if item.title else ""
        source = item.source.get_text(strip=True) if item.source else ""
        # 구글 뉴스 제목 끝의 " - 언론사" 제거
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        published, ts = None, 0.0
        if item.pubDate:
            try:
                d = parsedate_to_datetime(item.pubDate.get_text(strip=True)).astimezone(KST)
                published, ts = d.strftime("%Y-%m-%d %H:%M"), d.timestamp()
            except Exception:
                pass
        if title:
            articles.append({"title": title, "source": source or None, "published_at": published,
                             "url": item.link.get_text(strip=True) if item.link else None, "_ts": ts})
    return articles

async def get_stock_news(ko_name: str, ticker: str = None, count: int = 8) -> list:
    """종목 관련 최신 기사 (최신순, 중복 제목 제거)"""
    queries = [f"{ko_name} 주가", ko_name]
    if ticker and not ticker.isdigit():
        queries.append(f"{ticker} 주식")
    results = await asyncio.gather(*(_fetch_google_news(q) for q in queries), return_exceptions=True)

    seen, merged = set(), []
    for res in results:
        if isinstance(res, Exception):
            print(f"⚠️ 뉴스 수집 실패: {res}")
            continue
        for a in res:
            key = re.sub(r"\s+", "", a["title"])[:40]
            if key not in seen:
                seen.add(key)
                merged.append(a)
    merged.sort(key=lambda a: a["_ts"], reverse=True)
    # 최근 한 달 기사 우선
    cutoff = dt.datetime.now(KST).timestamp() - 30 * 86400
    recent = [a for a in merged if a["_ts"] >= cutoff] or merged
    return [{k: v for k, v in a.items() if k != "_ts"} for a in recent[:count]]

async def summarize_stock_news(display_name: str, articles: list) -> str | None:
    """기사 제목들을 바탕으로 약 10줄 분량의 쉬운 한국어 요약을 만듭니다."""
    if not articles:
        return None
    headlines = "\n".join(
        f"- [{a.get('published_at') or '날짜 미상'}] {a['title']} ({a.get('source') or '출처 미상'})" for a in articles
    )
    system = ("당신은 개인 투자자에게 종목 뉴스를 쉽게 풀어 설명하는 한국어 증권 해설가입니다. "
              "주어진 기사 제목에 근거한 내용만 쓰고, 기사에 없는 숫자나 사실을 지어내지 마세요. "
              "매수·매도 권유는 하지 마세요.")
    user = f"""종목: {display_name}
최신 기사 제목:
{headlines}

위 기사들을 바탕으로 이 종목의 최근 상황을 10줄 내외로 요약해 주세요.
- 최근 주요 이슈 → 실적·사업 동향 → 주가에 영향을 줄 수 있는 포인트 순서로 자연스럽게 이어지게 써 주세요.
- 한 줄에 한 문장씩, 줄바꿈으로 구분하고 번호·기호·마크다운은 쓰지 마세요.
- 전문용어는 처음 보는 사람도 이해할 수 있게 풀어서 써 주세요.
- 요약문만 출력하세요."""
    text = await call_groq(system, user, max_tokens=1500, temperature=0.4)
    return split_summary_lines(text) or None


def split_summary_lines(text: str) -> str:
    """요약문을 '한 줄에 한 문장'으로 정리합니다.
    AI가 줄바꿈 지시를 무시하고 한 문단으로 줄 때도 문장 끝(. ! ?) 기준으로 나눕니다."""
    lines = [re.sub(r"^\s*(?:[-*•·]|\d+[.)])\s*", "", ln).replace("**", "").strip() for ln in (text or "").splitlines()]
    lines = [ln for ln in lines if ln]
    # 한 줄 안에 여러 문장이 있으면 문장 단위로 쪼갬 (숫자 소수점 "1.5%"는 뒤에 공백이 없어 안전)
    sentences = []
    for ln in lines:
        sentences.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", ln) if s.strip())
    return "\n".join(sentences)

async def recommend_related_stocks(display_name: str, ticker: str, market: str, n: int = 7,
                                   exclude: list | None = None) -> list:
    """동종업계·테마 관련주 후보 이름 목록 (실존 검증은 호출하는 쪽에서 수행)
    exclude: 이전 시도에서 실존 확인이 안 됐거나 이미 쓴 이름 (다시 추천하지 않도록)"""
    exclude_line = ""
    if exclude:
        exclude_line = (f"\n- 다음 이름은 상장 종목에서 찾지 못했거나 이미 사용했으니 절대 다시 쓰지 마세요: {', '.join(exclude)}"
                        "\n- 이름이 비슷한 가상의 회사를 만들지 말고, 시가총액이 큰 잘 알려진 실제 상장사를 고르세요.")
    system = ("You are a professional equity analyst. Only output valid JSON. "
              "Recommend only real companies currently listed on KRX (KOSPI/KOSDAQ) or US exchanges.")
    user = f"""기준 종목: {display_name} (티커: {ticker}, 시장: {"한국" if market == "KR" else "미국"})

이 종목과 같은 업종이거나 같은 테마로 함께 움직이는 관련 종목 {n}개를 추천해 주세요.
- 기준 종목 자신은 제외하세요.
- 직접 경쟁사·공급망 기업 위주로, 기준 종목과 같은 시장({"한국" if market == "KR" else "미국"}) 종목을 먼저 추천하세요. 업종이 다른 종목은 넣지 마세요.
- 한국 종목: company_name에 KRX에 등록된 정확한 종목명만 쓰세요 (예: "한미반도체"). 괄호·코드를 붙이지 마세요.
- 미국 종목: "한글명(영문 정식 회사명, 티커)" 형식으로 쓰세요 (예: "엔비디아(NVIDIA Corporation, NVDA)").
- 실존 여부가 조금이라도 의심되면 빼고, 잘 알려진 대표 기업을 넣으세요.
- reason은 관련된 이유를 15자 내외 한국어로.{exclude_line}

반환 형식:
{{"related": [{{"company_name": "...", "reason": "..."}}]}}"""
    data = parse_json_text(await call_groq(system, user, max_tokens=1200, temperature=0.1, json_mode=True))
    items = data.get("related", []) if isinstance(data, dict) else []
    return [i for i in items if isinstance(i, dict) and i.get("company_name")]


# ──────────────────────────────────────────────────────────────
# 홈 화면: 오늘의 AI 추천 종목
# ──────────────────────────────────────────────────────────────
# 시장 전반 뉴스 검색어 (when:Nd = 최근 N일 기사만)
MARKET_NEWS_QUERIES = [
    "특징주 when:1d", "증시 마감 when:1d", "미국 증시 when:1d", "급등 종목 when:1d",
    "수혜주 when:2d", "목표주가 when:2d", "실적 주가 when:2d", "수주 계약 주가 when:2d",
    # 한국 종목 전용: 한국 밤에는 위의 일반 검색어도 미국 기사로 채워져서 한국 회사 기사를 따로 모음
    "코스피 특징주 when:2d", "코스닥 특징주 when:2d", "코스닥 상한가 when:2d",
    # 미국 종목도 근거 기사를 갖고 추천될 수 있게 미국 쪽 뉴스도 모음
    "뉴욕증시 특징주 when:1d", "나스닥 급등 when:1d", "미국 주식 실적 when:2d",
]
KR_NEWS_QUERIES = MARKET_NEWS_QUERIES[-6:-3]
US_NEWS_QUERIES = MARKET_NEWS_QUERIES[-3:]
# 최신순으로 자르면 시간대에 따라 한쪽이 밀려남 (한국 밤에는 미국 기사가, 낮에는 한국 기사가 최신) → 양쪽 최소 개수를 먼저 확보
US_NEWS_MIN = 15
KR_NEWS_MIN = 30


async def get_market_news(limit: int = 50, hours: int = 48) -> list:
    """여러 검색어로 최근 시장 뉴스를 모아 중복을 빼고 최신순으로 반환 (id는 1부터)"""
    results = await asyncio.gather(*(_fetch_google_news(q) for q in MARKET_NEWS_QUERIES), return_exceptions=True)
    cutoff = dt.datetime.now(KST).timestamp() - hours * 3600
    seen, merged = set(), []
    for q, res in zip(MARKET_NEWS_QUERIES, results):
        if isinstance(res, Exception):
            print(f"⚠️ 시장 뉴스 수집 실패: {res}")
            continue
        for a in res:
            key = re.sub(r"\s+", "", a["title"])[:40]
            if a["_ts"] >= cutoff and key not in seen:
                seen.add(key)
                merged.append({**a, "_us": q in US_NEWS_QUERIES, "_kr": q in KR_NEWS_QUERIES})
    picked = pick_recent_news(merged, limit, US_NEWS_MIN, KR_NEWS_MIN)
    return [{"id": i + 1, **{k: v for k, v in a.items() if not k.startswith("_")}} for i, a in enumerate(picked)]


def pick_recent_news(items: list, limit: int, us_min: int, kr_min: int = 0) -> list:
    """최신순으로 limit개를 고르되, 미국 뉴스(_us)와 한국 종목 뉴스(_kr)를 각각 최소 개수만큼 먼저 확보하고 나머지는 최신순으로 채움"""
    by_time = sorted(items, key=lambda a: a["_ts"], reverse=True)
    us_min = min(us_min, limit)
    keep = [a for a in by_time if a.get("_us")][:us_min]
    keep += [a for a in by_time if a.get("_kr")][:min(kr_min, limit - len(keep))]
    ids = {id(a) for a in keep}
    keep += [a for a in by_time if id(a) not in ids][:limit - len(keep)]
    return sorted(keep, key=lambda a: a["_ts"], reverse=True)


async def pick_today_stocks(articles: list, n: int = 8) -> dict:
    """뉴스 제목 목록을 근거로 오늘 주목할 종목 후보를 고릅니다.
    반드시 기사 번호를 근거로 달게 해서, 화면에서 '어느 뉴스 때문인지'를 보여줄 수 있게 합니다.
    (실존 확인·근거 번호 검증은 호출하는 쪽에서 수행)"""
    headlines = "\n".join(
        f"[{a['id']}] ({a.get('source') or '출처 미상'}, {a.get('published_at') or '시간 미상'}) {a['title']}"
        for a in articles
    )
    system = ("당신은 뉴스 흐름을 읽어 주목할 종목을 정리하는 한국어 증시 애널리스트입니다. "
              "주어진 기사 제목에 근거한 내용만 쓰고, 기사에 없는 숫자·사실을 지어내지 마세요. "
              "확정적인 표현(반드시 오른다, 확실하다 등)은 쓰지 마세요. 유효한 JSON만 출력하세요.")
    us_n = max(2, n // 3)          # 미국 종목 칸 (나머지는 한국). 문장으로만 비율을 말하면 AI가 한쪽으로 쏠려서 칸을 나눔
    kr_n = n - us_n
    user = f"""최근 48시간 증시 뉴스 제목 ({len(articles)}건):
{headlines}

위 뉴스에서 주가에 긍정적인 재료가 있는 종목을 골라 주세요. 한국 종목은 kr_picks에 {kr_n}개, 미국 종목은 us_picks에 {us_n}개.
- kr_picks: KRX(코스피·코스닥) 상장 한국 회사만. company_name은 KRX 정확한 종목명만 (예: "한미반도체"). 미국 회사, 지수, 시장 상황 문장은 넣지 마세요.
- us_picks: 미국 증시 상장 종목만. company_name은 "한글명(영문 정식 회사명, 티커)" (예: "엔비디아(NVIDIA Corporation, NVDA)"). 근거 기사가 부족하면 개수를 채우지 않아도 됩니다.
- 뉴스에 직접 나오거나 뉴스 내용과 분명히 연결되는 실존 종목만 고르세요.
- reason: 왜 주목하는지 한 문장, 40자 이내.
- evidence: 근거 1~3개. 각 근거는 article_ids(위 대괄호 번호, 반드시 목록에 있는 번호)와 why(그 기사가 왜 주가에 긍정적인 재료인지 80자 이내).
- 목표가 하향·급락·매도 의견·적자·손실처럼 부정적인 기사는 절대 긍정 근거로 쓰지 마세요. 제목에 '하향'이 있으면 '상향'으로 바꿔 읽지 마세요.
- risk: 이 판단이 틀릴 수 있는 이유나 주의할 점 한 문장, 50자 이내.
- theme: 2~6자 테마 (예: 반도체, 원전, 2차전지).
- market_summary: 오늘 뉴스 전체 흐름 요약 2문장.

반환 형식 (kr_picks와 us_picks의 각 항목 모양은 같음):
{{"market_summary": "...", "kr_picks": [{{"company_name": "...", "theme": "...", "reason": "...", "evidence": [{{"article_ids": [1, 3], "why": "..."}}], "risk": "..."}}], "us_picks": [...]}}"""
    data = parse_json_text(await call_groq(system, user, max_tokens=3500, temperature=0.2, json_mode=True))
    if isinstance(data, dict) and not merge_market_picks(data, kr_n, 0):
        # 가끔 한국 칸을 통째로 비워 보냄 → 한 번만 다시 물어봄 (평소에는 추가 호출 없음)
        print("🔁 오늘의 추천: 한국 종목이 비어서 한 번 더 요청")
        retry = parse_json_text(await call_groq(system, user, max_tokens=3500, temperature=0.4, json_mode=True))
        if isinstance(retry, dict) and merge_market_picks(retry, kr_n, 0):
            data = retry
    if not isinstance(data, dict):
        raise ValueError("AI 응답 형식이 올바르지 않습니다.")
    return {"market_summary": data.get("market_summary"), "picks": merge_market_picks(data, kr_n, us_n)}


def merge_market_picks(data: dict, kr_n: int, us_n: int) -> list:
    """AI 답의 kr_picks·us_picks를 개수 제한해 한 목록으로 (한국 → 미국 순). 예전 형식(picks 하나)도 받아 줌"""
    ok = lambda arr: [p for p in (arr if isinstance(arr, list) else []) if isinstance(p, dict) and p.get("company_name")]
    if "kr_picks" not in data and "us_picks" not in data:
        return ok(data.get("picks"))
    return ok(data.get("kr_picks"))[:kr_n] + ok(data.get("us_picks"))[:us_n]
