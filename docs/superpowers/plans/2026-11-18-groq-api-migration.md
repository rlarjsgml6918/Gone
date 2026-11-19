# Groq API Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate stock vibe news analysis app from Gemini API to Groq API using Llama 3.1 model to resolve quota limits and improve speed.

**Architecture:** Replace Google Generative AI REST calls with Groq OpenAI-compatible API endpoint, keep existing news fetching logic and caching layer intact.

**Tech Stack:** Python 3.x, aiohttp, Groq API (OpenAI-compatible), Llama 3.1 model

**Spec:** docs/superpowers/specs/2026-11-18-groq-api-migration-design.md

## Global Constraints

- API key must be stored in `news_ai_vibe.py` as `GROQ_API_KEY`
- Existing FastAPI endpoints and caching behavior must be preserved
- News fetching from Google News RSS must remain unchanged
- JSON output format must be identical to existing Gemini implementation

## Review Focus

- Invalid API key format → 401 Unauthorized error message
- Empty news items list → graceful error handling without API call
- Groq API timeout → fallback to cached result or clear error
- Malformed JSON response from Groq → parsing error handling
- Rate limiting from Groq → proper 429 error handling

---
### Task 1: Update Configuration and Imports

**Files:**
- Modify: `news_ai_vibe.py:8-9`

**Interfaces:**
- Produces: `GROQ_API_KEY` constant, `analyze_trends_with_groq()` function signature

- [ ] **Step 1: Read existing file to confirm API key location**

Read: `C:\Users\김건희\Desktop\geonis-stock-vibe\news_ai_vibe.py`
Expected: Line 8 contains `GEMINI_API_KEY`

- [ ] **Step 2: Replace API key constant**

Replace `GEMINI_API_KEY = "..."` with `GROQ_API_KEY = "AQ.Ab8RN6IH0mWI4D8m7GOSR0IgyOPp2B3JaJx4NT1gS3JsgVy3gQ"`

- [ ] **Step 3: Commit configuration change**

```bash
git add news_ai_vibe.py
git commit -m "feat: add Groq API key configuration"
```

### Task 2: Implement Groq API Client

**Files:**
- Modify: `news_ai_vibe.py:34-78`

**Interfaces:**
- Consumes: `GROQ_API_KEY`, `news_items` list from `get_news_titles()`
- Produces: `analyze_trends_with_groq(keyword: str, news_items: list) -> str`

- [ ] **Step 1: Write failing test for Groq API client**

```python
def test_groq_api_client_structure():
    # Verify function exists with correct signature
    from news_ai_vibe import analyze_trends_with_groq
    import inspect
    sig = inspect.signature(analyze_trends_with_groq)
    assert 'keyword' in sig.parameters
    assert 'news_items' in sig.parameters
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_groq_migration.py::test_groq_api_client_structure -v`
Expected: FAIL - function not defined

- [ ] **Step 3: Implement `analyze_trends_with_groq` function**

Replace `analyze_trends_with_ai` with Groq implementation:
- Endpoint: `https://api.groq.com/openai/v1/chat/completions`
- Model: `llama-3.1-8b-instant`
- Headers: `Authorization: Bearer {GROQ_API_KEY}`, `Content-Type: application/json`
- Payload structure: OpenAI chat completions format

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_groq_migration.py::test_groq_api_client_structure -v`
Expected: PASS

- [ ] **Step 5: Commit implementation**

```bash
git add news_ai_vibe.py tests/test_groq_migration.py
git commit -m "feat: implement Groq API client with Llama 3.1"
```

### Task 3: Update Main API Integration

**Files:**
- Modify: `main.py:5,20`

**Interfaces:**
- Consumes: `analyze_trends_with_groq` from `news_ai_vibe`
- Produces: Updated import and function call

- [ ] **Step 1: Update import statement**

Change `from news_ai_vibe import get_news_titles, analyze_trends_with_ai` to `from news_ai_vibe import get_news_titles, analyze_trends_with_groq`

- [ ] **Step 2: Update function call in analyze_keyword endpoint**

Change `ai_result = await analyze_trends_with_ai(keyword, news_data)` to `ai_result = await analyze_trends_with_groq(keyword, news_data)`

- [ ] **Step 3: Test integration**

Start FastAPI server and test `/api/analyze?keyword=AI` endpoint
Expected: Returns valid JSON with trend_summary and potential_stocks

- [ ] **Step 4: Commit integration changes**

```bash
git add main.py
git commit -m "feat: update FastAPI integration to use Groq API"
```

### Task 4: Verification and Error Handling

**Files:**
- Modify: `news_ai_vibe.py:34-78`

**Interfaces:**
- Consumes: Groq API responses
- Produces: Consistent error messages matching existing format

- [ ] **Step 1: Add error handling for 401 Unauthorized**

Test with invalid API key → returns clear error message

- [ ] **Step 2: Add error handling for 429 Rate Limit**

Test Groq rate limit scenario → returns appropriate error message

- [ ] **Step 3: Add JSON parsing validation**

Test malformed response handling → raises clear parsing error

- [ ] **Step 4: Verify backward compatibility**

Run existing tests with Groq implementation
Expected: All existing functionality preserved

- [ ] **Step 5: Commit verification**

```bash
git add news_ai_vibe.py
git commit -m "feat: add error handling and validation for Groq API"
```
