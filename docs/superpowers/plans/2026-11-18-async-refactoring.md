# Async Refactoring and Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refactor backend (`main.py` and `news_ai_vibe.py`) into asynchronous `aiohttp` calls with prompt optimization and robust exception handling.

**Architecture:** Replace synchronous `requests` calls with `aiohttp` async requests (`async def`), diet Gemini prompt to reduce latency and token usage, maintain in-memory search cache, and catch timeouts and 503/server errors returning friendly JSON error responses.

**Tech Stack:** FastAPI, aiohttp, BeautifulSoup4, Gemini API (REST)

**Spec:** User prompt requirements (async conversion, caching, prompt diet, error handling).

## Global Constraints

- Must use `aiohttp` for async HTTP calls instead of `requests`.
- Must retain existing cache behavior (`search_cache` in `main.py`).
- Must handle 503 and timeouts gracefully without crashing FastAPI.
- Prompt must ask for minimal JSON output with trend summary and top 3 stocks.

## Review Focus

1. **Timeout or 503 from Gemini API:** Ensures server returns friendly error `{"error": "현재 구글 AI 서버에 사용자가 많아 지연되고 있습니다. 잠시 후 다시 시도해주세요."}` instead of 500 status or crash.
2. **RSS fetching failure/timeout:** Handles missing or failed RSS fetch safely.
3. **Cache hit performance:** Returns cached response without calling external APIs.

---

### Task 1: Install `aiohttp` Dependency

**Files:**
- Modify: `venv` / python environment

- [ ] **Step 1: Install `aiohttp`**

Run: `.\venv\Scripts\python.exe -m pip install aiohttp`
Expected: Successfully installed `aiohttp`

- [ ] **Step 2: Verify `aiohttp` import in python**

Run: `.\venv\Scripts\python.exe -c "import aiohttp; print(aiohttp.__version__)"`
Expected: Prints `aiohttp` version (e.g., 3.x.x)

---

### Task 2: Refactor `news_ai_vibe.py` to Async & Prompt Optimization

**Files:**
- Modify: `news_ai_vibe.py`

**Interfaces:**
- Produces:
  - `async def get_news_titles(keyword: str, count: int = 10) -> list[dict]`
  - `async def analyze_trends_with_ai(keyword: str, news_items: list[dict]) -> str`

- [ ] **Step 1: Update `news_ai_vibe.py` with `aiohttp` and compact prompt**

Refactor `get_news_titles` to use `aiohttp.ClientSession` with 10s timeout (`asyncio.TimeoutError` handling).
Refactor `analyze_trends_with_ai` to use `aiohttp.ClientSession` with 15s timeout (`asyncio.TimeoutError` handling).
Optimize `prompt` to be short, asking for concise JSON output without verbose preambles.

- [ ] **Step 2: Test `news_ai_vibe.py` functions via standalone test script or snippet**

Run: `.\venv\Scripts\python.exe -c "import asyncio; from news_ai_vibe import get_news_titles; print(asyncio.run(get_news_titles('AI 안경', 3)))"`
Expected: Output list of news titles without error.

---

### Task 3: Refactor `main.py` Router and Error Handling

**Files:**
- Modify: `main.py`

**Interfaces:**
- Consumes:
  - `get_news_titles(keyword, count)`
  - `analyze_trends_with_ai(keyword, news_data)`
- Produces:
  - `@app.get("/api/analyze") async def analyze_keyword(keyword: str = "AI 안경")`

- [ ] **Step 1: Update `main.py` to `async def analyze_keyword`**

Ensure `await get_news_titles(...)` and `await analyze_trends_with_ai(...)` are called.
Maintain `search_cache` for instant 0.1s response on cache hit.
Add try-except block capturing exceptions/timeouts/API errors and returning standard error format: `{"error": "현재 구글 AI 서버에 사용자가 많아 지연되고 있습니다. 잠시 후 다시 시도해주세요."}`.

- [ ] **Step 2: Verify FastAPI app startup**

Run: `.\venv\Scripts\python.exe -c "from main import app; print(app.title)"`
Expected: Prints `Geoni's Stock Vibe API`

---

### Task 4: Verify Full Flow & Provide Execution Commands

**Files:**
- Test with FastAPI app running or direct async call test.

- [ ] **Step 1: Run full async analyze function check**

Run: `.\venv\Scripts\python.exe -c "import asyncio; from main import analyze_keyword; print(asyncio.run(analyze_keyword('자율주행')))"`
Expected: Returns JSON with `keyword` and `ai_analysis`.

- [ ] **Step 2: Verify Cache Hit**

Run: `.\venv\Scripts\python.exe -c "import asyncio; from main import analyze_keyword, search_cache; asyncio.run(analyze_keyword('자율주행')); print('Cache:', search_cache.keys())"`
Expected: `search_cache` contains `'자율주행'`.
