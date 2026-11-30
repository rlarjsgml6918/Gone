# famous_investors.py
"""유명 투자자(운용사)의 미국 주식 보유 현황 — SEC 13F 공시 기반.

운용자산 1억 달러 이상인 투자사는 분기마다 미국 주식 보유 내역(13F)을 SEC에 공시합니다.
최신 공시와 직전 공시를 비교해 '신규 매수 / 추가 매수 / 일부 매도 / 전량 매도'를 계산합니다.

※ 공시는 분기 말 기준이고 최대 45일 늦게 나옵니다. 매수 포지션(long)만 나오며, 매수 이유는 공시에 없습니다.
※ CUSIP → 티커 변환: OpenFIGI 공개 API (키 없이 분당 25회 제한)
"""
import datetime as dt
import json
import os
import threading
import time
import xml.etree.ElementTree as ET

import requests

# SEC는 자동 접속 시 연락처가 담긴 User-Agent를 요구합니다. 필요하면 .env의 SEC_USER_AGENT로 바꾸세요.
SEC_UA = os.getenv("SEC_USER_AGENT", "geonis-stock-vibe research tool admin@example.com")
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache", "13f")
MAX_AGE_DAYS = 270          # 보고 기준일이 이보다 오래된 투자자는 제외 (공시 중단 등)
CHANGE_THRESHOLD = 0.05     # 주식 수 ±5% 미만 변화는 '유지'로 봄

# 회사(운용사) 단위 공시이므로, 창업자가 지금 직접 운용하지 않는 곳은 label에 그 사실을 드러냄
INVESTORS = [
    {"key": "buffett", "name": "워런 버핏", "firm": "버크셔 해서웨이", "cik": 1067983, "style": "우량 기업을 싸게 사서 오래 보유하는 가치투자"},
    {"key": "ackman", "name": "빌 애크먼", "firm": "퍼싱 스퀘어", "cik": 1336528, "style": "소수 종목 집중 투자, 경영 개선을 요구하는 행동주의"},
    {"key": "druckenmiller", "name": "스탠리 드러켄밀러", "firm": "듀케인 패밀리 오피스", "cik": 1536411, "style": "금리·경기 흐름을 읽는 매크로 투자"},
    {"key": "dalio", "name": "브리지워터", "firm": "레이 달리오가 세운 운용사", "cik": 1350694, "style": "거시경제 기반 대규모 분산 투자"},
    {"key": "wood", "name": "캐시 우드", "firm": "ARK 인베스트", "cik": 1697748, "style": "AI·로봇·바이오 등 혁신 성장주"},
    {"key": "marks", "name": "하워드 막스", "firm": "오크트리 캐피털", "cik": 949509, "style": "위기 때 싸게 사는 역발상·부실자산 투자"},
    {"key": "tepper", "name": "데이비드 테퍼", "firm": "아팔루사", "cik": 1656456, "style": "경기 회복 국면의 역발상 투자"},
    {"key": "klarman", "name": "세스 클라먼", "firm": "바우포스트 그룹", "cik": 1061768, "style": "안전마진을 중시하는 가치투자"},
    {"key": "loeb", "name": "댄 로브", "firm": "서드 포인트", "cik": 1040273, "style": "기업 변화에 베팅하는 행동주의·이벤트 투자"},
    {"key": "icahn", "name": "칼 아이칸", "firm": "아이칸 엔터프라이즈", "cik": 921669, "style": "지분을 쌓아 경영 변화를 요구하는 행동주의"},
    {"key": "lilu", "name": "리루", "firm": "히말라야 캐피털", "cik": 1709323, "style": "소수 종목 장기 집중 가치투자"},
    {"key": "coleman", "name": "체이스 콜먼", "firm": "타이거 글로벌", "cik": 1167483, "style": "기술·인터넷 성장주"},
    {"key": "soros", "name": "소로스 펀드", "firm": "조지 소로스가 세운 운용사", "cik": 1029160, "style": "거시경제 흐름에 따른 매크로 투자"},
]

_throttle_lock = threading.Lock()
_last_request = [0.0]


def _sec_get(url: str):
    """SEC 공정 이용 정책(초당 10회 이하)을 지키도록 요청 간격을 둠"""
    with _throttle_lock:
        wait = 0.12 - (time.time() - _last_request[0])
        if wait > 0:
            time.sleep(wait)
        _last_request[0] = time.time()
    r = requests.get(url, headers={"User-Agent": SEC_UA, "Accept-Encoding": "gzip, deflate"}, timeout=30)
    r.raise_for_status()
    return r


# ──────────────────────────────── 13F 해석 (순수 함수, 테스트 대상) ────────────────────────────────

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_info_table(xml_text: str) -> dict:
    """13F 정보표 XML → {cusip: {name, value, shares}}. 같은 종목(여러 운용 계좌)은 합산, 옵션(put/call) 행은 제외"""
    root = ET.fromstring(xml_text)
    out = {}
    for row in root.iter():
        if _local(row.tag) != "infoTable":
            continue
        f = {}
        for el in row.iter():
            name = _local(el.tag)
            if el.text and el.text.strip():
                f[name] = el.text.strip()
        if f.get("putCall") or f.get("sshPrnamtType", "SH") != "SH":
            continue
        cusip = f.get("cusip")
        if not cusip:
            continue
        h = out.setdefault(cusip, {"name": f.get("nameOfIssuer", ""), "value": 0, "shares": 0})
        h["value"] += int(float(f.get("value", 0)))
        h["shares"] += int(float(f.get("sshPrnamt", 0)))
    return out


MIN_13F_TOTAL = 100_000_000  # 13F는 운용자산 1억 달러 이상만 공시 대상


def normalize_units(holdings: dict) -> dict:
    """2023년부터 금액은 '달러' 단위가 원칙이지만 일부는 여전히 '천 달러'로 냄.
    합계가 1억 달러보다 작으면 천 달러 단위로 보고 1000을 곱함"""
    total = sum(h["value"] for h in holdings.values())
    if 0 < total < MIN_13F_TOTAL:
        return {c: {**h, "value": h["value"] * 1000} for c, h in holdings.items()}
    return holdings


def diff_holdings(cur: dict, prev: dict, threshold: float = CHANGE_THRESHOLD) -> list:
    """두 분기 보유 내역 비교 → [{cusip, name, kind, shares, prev_shares, change_pct, value, value_delta}]"""
    out = []
    for cusip in set(cur) | set(prev):
        c, p = cur.get(cusip), prev.get(cusip)
        new_sh, old_sh = (c or {}).get("shares", 0), (p or {}).get("shares", 0)
        if old_sh == 0 and new_sh > 0:
            kind, pct = "new", None
        elif new_sh == 0 and old_sh > 0:
            kind, pct = "exit", -100.0
        else:
            pct = (new_sh - old_sh) / old_sh * 100 if old_sh else 0.0
            kind = "add" if pct >= threshold * 100 else "reduce" if pct <= -threshold * 100 else "hold"
        value = (c or {}).get("value", 0)
        out.append({
            "cusip": cusip, "name": (c or p)["name"], "kind": kind,
            "shares": new_sh, "prev_shares": old_sh,
            "change_pct": round(pct, 1) if pct is not None else None,
            "value": value, "value_delta": value - (p or {}).get("value", 0),
        })
    return out


# ──────────────────────────────── SEC에서 가져오기 ────────────────────────────────

def recent_13f(cik: int, n: int = 2) -> list:
    """최근 13F-HR(원본) 공시 n건: [{accession, filed, report_date}] 최신순"""
    f = _sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json").json()["filings"]["recent"]
    out = []
    for form, acc, filed, rep in zip(f["form"], f["accessionNumber"], f["filingDate"], f["reportDate"]):
        if form == "13F-HR":
            out.append({"accession": acc, "filed": filed, "report_date": rep})
            if len(out) == n:
                break
    return out


def filing_holdings(cik: int, accession: str) -> dict:
    """공시 1건의 보유 내역. 한 번 낸 공시는 바뀌지 않으므로 디스크에 영구 캐시"""
    path = os.path.join(CACHE_DIR, f"{accession}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
    items = _sec_get(base + "index.json").json()["directory"]["item"]
    xmls = [i["name"] for i in items if i["name"].lower().endswith(".xml") and "primary_doc" not in i["name"].lower()]
    if not xmls:
        raise RuntimeError(f"정보표 XML을 찾지 못함: {accession}")
    holdings = parse_info_table(_sec_get(base + xmls[0]).text)
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(holdings, fh, ensure_ascii=False)
    return holdings


# ──────────────────────────────── CUSIP → 티커 (OpenFIGI) ────────────────────────────────

_FIGI_PATH = os.path.join(CACHE_DIR, "figi.json")


def map_tickers(cusips: list) -> dict:
    """CUSIP 목록 → {cusip: ticker 또는 None}. 결과는 디스크에 영구 캐시"""
    cache = {}
    if os.path.exists(_FIGI_PATH):
        try:
            with open(_FIGI_PATH, encoding="utf-8") as fh:
                cache = json.load(fh)
        except (OSError, ValueError):
            cache = {}
    todo = [c for c in dict.fromkeys(cusips) if c not in cache]
    for i in range(0, len(todo), 10):               # 키 없이 요청당 최대 10건
        batch = todo[i:i + 10]
        try:
            r = requests.post("https://api.openfigi.com/v3/mapping",
                              json=[{"idType": "ID_CUSIP", "idValue": c, "exchCode": "US"} for c in batch], timeout=20)
            if r.status_code == 429:                # 분당 한도 초과 → 이번엔 여기까지 (다음 요청 때 이어서)
                break
            for c, res in zip(batch, r.json()):
                data = res.get("data") or []
                cache[c] = data[0].get("ticker") if data else None
        except Exception as e:
            print(f"⚠️ OpenFIGI 실패: {e}")
            break
        time.sleep(2.5)                              # 분당 25회 제한
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(_FIGI_PATH, "w", encoding="utf-8") as fh:
        json.dump(cache, fh)
    return {c: cache.get(c) for c in cusips}


# ──────────────────────────────── 웹 화면용 ────────────────────────────────

KIND_KO = {"new": "신규 매수", "add": "추가 매수", "reduce": "일부 매도", "exit": "전량 매도", "hold": "유지"}


def _summary(inv: dict) -> dict:
    filings = recent_13f(inv["cik"])
    if not filings:
        raise RuntimeError("13F 공시가 없습니다.")
    latest = filings[0]
    cur = normalize_units(filing_holdings(inv["cik"], latest["accession"]))
    prev = normalize_units(filing_holdings(inv["cik"], filings[1]["accession"])) if len(filings) > 1 else {}
    total = sum(h["value"] for h in cur.values()) or 1

    top = sorted(({"cusip": c, **h} for c, h in cur.items()), key=lambda h: h["value"], reverse=True)[:5]
    for h in top:
        h["weight"] = round(h["value"] / total * 100, 1)

    changes = [c for c in diff_holdings(cur, prev) if c["kind"] != "hold"] if prev else []
    changes.sort(key=lambda c: abs(c["value_delta"]), reverse=True)
    changes = changes[:6]
    for c in changes:
        c["kind_ko"] = KIND_KO[c["kind"]]

    acc = latest["accession"]
    return {
        **{k: inv[k] for k in ("key", "name", "firm", "style")},
        "report_date": latest["report_date"], "filed": latest["filed"],
        "prev_report_date": filings[1]["report_date"] if len(filings) > 1 else None,
        "total_value": sum(h["value"] for h in cur.values()), "holding_count": len(cur),
        "top_holdings": top, "changes": changes,
        "url": f"https://www.sec.gov/Archives/edgar/data/{inv['cik']}/{acc.replace('-', '')}/",
    }


def get_famous_investors() -> dict:
    today = dt.date.today()
    investors, excluded = [], []
    for inv in INVESTORS:
        try:
            s = _summary(inv)
        except Exception as e:
            print(f"⚠️ 13F 조회 실패({inv['name']}): {e}")
            excluded.append({"name": inv["name"], "reason": "공시를 불러오지 못했어요"})
            continue
        age = (today - dt.date.fromisoformat(s["report_date"])).days
        if age > MAX_AGE_DAYS:
            excluded.append({"name": inv["name"], "reason": f"최근 공시가 {s['report_date']} 기준이라 오래됐어요"})
            continue
        investors.append(s)

    # 화면에 보이는 종목만 티커로 변환 (상세 화면 연결용)
    cusips = [h["cusip"] for s in investors for h in s["top_holdings"] + s["changes"]]
    tickers = map_tickers(cusips)
    for s in investors:
        for h in s["top_holdings"] + s["changes"]:
            h["ticker"] = tickers.get(h["cusip"])
    investors.sort(key=lambda s: s["report_date"], reverse=True)
    return {"investors": investors, "excluded": excluded}
