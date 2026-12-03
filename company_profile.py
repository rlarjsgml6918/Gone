"""종목 상세 화면용 '이 회사는 무슨 회사인가요?' 소개.

국내: 네이버 증권 재무 응답의 기업개요(comment1, comment2, …) — 한국어
미국: 네이버 증권 해외 종목의 기업개요(한국어). 없으면 yfinance 영문 소개를 그대로 돌려줌
"""
import re

import requests

HEADERS = {"User-Agent": "Mozilla/5.0"}
NAVER_M = "https://m.stock.naver.com/api"
NAVER_API = "https://api.stock.naver.com/stock"
US_SUFFIXES = (".O", ".K", "")      # 나스닥 · 뉴욕증권거래소 · 접미사 없음 순으로 시도


def clean_summary(parts, max_sentences: int = 3, max_chars: int = 420) -> list:
    """소개 문장들을 정리: 공백 정리, 중복 제거, 최대 N문장·글자 수로 줄임. 반환: 문장 목록"""
    if isinstance(parts, str):
        parts = [parts]
    text = " ".join(p.strip() for p in parts if isinstance(p, str) and p.strip())
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    # 마침표(., 다.) 뒤에서 문장을 나눔. 숫자 안의 소수점(3.5)은 나누지 않음
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[^\d])", text) if s.strip()]
    out, total, seen = [], 0, set()
    for s in sentences:
        if s in seen:
            continue
        if out and total + len(s) > max_chars:
            break
        seen.add(s)
        out.append(s[:max_chars])
        total += len(s)
        if len(out) == max_sentences:
            break
    return out


def _get(url: str, timeout: int = 10):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


def kr_profile(code: str) -> dict | None:
    data = _get(f"{NAVER_M}/stock/{code}/finance/annual")
    cs = data.get("corporationSummary") or {}
    parts = [cs[k] for k in sorted(cs) if k.startswith("comment") and isinstance(cs[k], str)]
    sentences = clean_summary(parts)
    return {"language": "ko", "sentences": sentences, "source": "네이버 증권 기업개요"} if sentences else None


def us_profile(symbol: str) -> dict | None:
    for suffix in US_SUFFIXES:
        try:
            data = _get(f"{NAVER_API}/{symbol}{suffix}/integration")
        except Exception:
            continue
        overview = data.get("corporateOverview") or (data.get("summaries") or {}).get("summary")
        sentences = clean_summary(overview or "")
        if sentences:
            return {"language": "ko", "sentences": sentences, "source": "네이버 증권 기업개요"}
    # 영문 소개라도 보여줌 (번역은 AI 한도를 쓰므로 하지 않음)
    try:
        import yfinance as yf
        info = yf.Ticker(symbol).info
        sentences = clean_summary(info.get("longBusinessSummary") or "", max_sentences=2, max_chars=360)
        if sentences:
            return {"language": "en", "sentences": sentences, "source": "Yahoo Finance (영문)",
                    "sector": info.get("sector"), "industry": info.get("industry")}
    except Exception:
        pass
    return None


def get_profile(ticker: str, market: str) -> dict | None:
    return kr_profile(ticker) if market == "KR" else us_profile(ticker)
