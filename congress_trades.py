# congress_trades.py
"""미국 하원의원 주식 거래 공시(PTR) 수집기.

STOCK Act에 따라 하원의원(본인·배우자·자녀)은 주식 거래를 '정기 거래 보고서(PTR)'로
공개해야 합니다. 하원 사무처(House Clerk)의 공개 색인(ZIP/XML)과 각 보고서 PDF를 읽어
거래 내역(종목·매수/매도·거래일·금액 구간)으로 바꿉니다.

색인·PDF 파싱 로직은 day-trader-skill의 trader-pelosi(ptr.py)를 그대로 옮겼습니다.
  Copyright (c) Jake Schincariol — MIT License
  https://github.com/Jakeschincariol/day-trader-skill

※ 공시는 거래 후 최대 45일 늦게 올라오고, 금액은 정확한 값이 아니라 구간입니다.
   공개된 정보일 뿐 내부 정보가 아니며, 매수 추천도 아닙니다.
"""
import datetime as _dt
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

INDEX_URL = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/%d%s.zip"
PTR_URL = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/%d/%s.pdf"
FD_URL = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/%d/%s.pdf"
UA = "geonis-stock-vibe/1.0 (uses day-trader-skill trader-pelosi parser)"
FILING_TYPES = {
    "P": "Periodic Transaction Report", "O": "Annual report", "A": "Amendment",
    "C": "Candidate report", "X": "Extension", "T": "Termination report",
    "W": "Waiver", "D": "Disclosure (new member or candidate)", "H": "New filer report",
}
TXN_TYPES = {"P": "purchase", "S": "sale", "S (partial)": "partial sale", "E": "exchange"}
OWNERS = {"SP": "spouse", "JT": "joint", "DC": "dependent child", "": "self"}
LATE_DAYS = 45

# 화면 표시용 한국어
TXN_KO = {"P": "매수", "S": "매도", "S (partial)": "일부 매도", "E": "교환"}
OWNER_KO = {"SP": "배우자", "JT": "공동", "DC": "자녀", "": "본인"}

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache", "ptr")


class PtrError(Exception):
    pass


# ──────────────────────────────── 색인 (trader-pelosi 원본) ────────────────────────────────

def iso(mdy):
    """'8/21/2026' 또는 '08/21/2026' → '2026-08-21' (두 자리 연도는 20xx)"""
    m = re.match(r"^\s*(\d{1,2})/(\d{1,2})/(\d{2,4})\s*$", mdy or "")
    if not m:
        return None
    month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year < 100:
        year += 2000
    try:
        return _dt.date(year, month, day).isoformat()
    except ValueError:
        return None


def download(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise PtrError("HTTP %s for %s" % (exc.code, url))
    except urllib.error.URLError as exc:
        raise PtrError("could not reach %s: %s" % (url, exc.reason))


def read_index_bytes(data):
    """ZIP(또는 XML 그 자체)에서 색인 XML 바이트를 꺼냄"""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".xml")]
            if not names:
                raise PtrError("no XML inside the ZIP (files: %s)" % ", ".join(z.namelist()))
            return z.read(names[0])
    return data


def parse_index(xml_bytes, year):
    """<YEAR>FD.xml의 모든 공시를 dict로, 최신순"""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise PtrError("index is not valid XML: %s" % exc)
    out = []
    for m in root.iter("Member"):
        f = {c.tag: (c.text or "").strip() for c in m}
        doc = f.get("DocID", "")
        kind = f.get("FilingType", "")
        y = int(f.get("Year") or year)
        url = (PTR_URL if kind == "P" else FD_URL) % (y, doc)
        name = " ".join(x for x in (f.get("Prefix"), f.get("First"), f.get("Last"),
                                    f.get("Suffix")) if x)
        out.append({"doc_id": doc, "type": kind, "type_name": FILING_TYPES.get(kind, kind),
                    "last": f.get("Last", ""), "first": f.get("First", ""), "name": name,
                    "district": f.get("StateDst", ""), "year": y,
                    "filed": iso(f.get("FilingDate", "")), "url": url})
    out.sort(key=lambda r: (r["filed"] or "", r["doc_id"]), reverse=True)
    return out


def load_index(year):
    return parse_index(read_index_bytes(download(INDEX_URL % (year, "FD"))), year)


# ──────────────────────────────── PTR 본문 파싱 (trader-pelosi 원본) ────────────────────────────────

TXN = re.compile(
    r"^\s*(?:(?P<owner>SP|JT|DC)\s+)?(?P<asset>.*?)\s+(?P<type>S \(partial\)|P|S|E)\s+"
    r"(?P<date>\d{2}/\d{2}/\d{4})\s+(?P<notified>\d{2}/\d{2}/\d{4})\s+(?P<amount>\S.*?)\s*$")
LABELS = [
    ("status", re.compile(r"^\s*F(?:ILING)?\s+S(?:TATUS)?\s*:\s*(.*)$", re.I)),
    ("description", re.compile(r"^\s*D(?:ESCRIPTION)?\s*:\s*(.*)$", re.I)),
    ("account", re.compile(r"^\s*S(?:UBHOLDING)?\s+O(?:F)?\s*:\s*(.*)$", re.I)),
    ("location", re.compile(r"^\s*L(?:OCATION)?\s*:\s*(.*)$", re.I)),
]
# 페이지마다 반복되는 표 머리글(행 중간에 끼기도 함)은 행을 끝내지 않고 건너뜀
PAGE_HEADER = re.compile(r"^\s*(ID\s+Owner\s+Asset|Type\s+Date\b|Type$|Date$|Gains >$|\$200\?$)",
                         re.I)
END = re.compile(r"^\s*(\* For the complete|I CERTIFY|Digitally Signed|Filing ID #)", re.I)
AMOUNT = re.compile(r"\$([\d,]+)")
OPTION = re.compile(r"([\d,]+)\s+(call|put)\s+options?\b.*?strike price of \$([\d,.]+)"
                    r".*?expiration date of (\d{1,2}/\d{1,2}/\d{2,4})", re.I | re.S)
SHARES = re.compile(r"(?:purchased|sold|bought)\s+([\d,]+)\s+shares", re.I)


def _amount(text):
    nums = [int(x.replace(",", "")) for x in AMOUNT.findall(text or "")]
    low = nums[0] if nums else None
    high = nums[1] if len(nums) > 1 else None
    return low, high


def _finish(row, filed):
    asset = " ".join(row.pop("_asset").split())
    tick = re.findall(r"\(([A-Z][A-Z0-9.\-/]{0,9})\)", asset)
    code = re.findall(r"\[([A-Z]{2})\]", asset)
    row["ticker"] = tick[-1] if tick else None
    row["asset_type"] = code[-1] if code else None
    name = re.sub(r"\s*\[[A-Z]{2}\]", "", asset)
    if tick:
        name = re.sub(r"\s*\(%s\)" % re.escape(tick[-1]), "", name)
    row["asset"] = name.strip(" -")
    row["amount"] = " ".join(row["amount"].split())
    row["amount_low"], row["amount_high"] = _amount(row["amount"])
    row["description"] = " ".join(row.get("description", "").split()) or None
    opt = OPTION.search(row["description"] or "")
    if opt:
        row["option"] = {"contracts": int(opt.group(1).replace(",", "")),
                         "kind": opt.group(2).lower(),
                         "strike": float(opt.group(3).replace(",", "")),
                         "expires": iso(opt.group(4)),
                         "exercised": bool(re.match(r"\s*exercised\b", row["description"], re.I))}
    sh = SHARES.search(row["description"] or "")
    if sh:
        row["shares"] = int(sh.group(1).replace(",", ""))
    if filed and row["date"]:
        days = (_dt.date.fromisoformat(filed) - _dt.date.fromisoformat(row["date"])).days
        row["days_to_disclose"] = days
        row["late"] = days > LATE_DAYS
    return row


def parse_ptr_text(text, filed=None):
    """`pdftotext -layout` 결과 텍스트 → {"name", "status", "district", "doc_id", "filed", "rows": [...]}"""
    head = {"name": None, "status": None, "district": None, "doc_id": None, "filed": filed}
    rows, cur, mode = [], None, None
    amount_open = False
    for raw in text.splitlines():
        line = raw.rstrip()
        s = line.strip()
        m = re.match(r"^Name:\s+(.*)$", s)
        if m and not head["name"]:
            head["name"] = m.group(1).strip()
            continue
        m = re.match(r"^Status:\s+(.*)$", s)
        if m and not head["status"]:
            head["status"] = m.group(1).strip()
            continue
        m = re.match(r"^State/District:\s*(\S+)", s)
        if m:
            head["district"] = m.group(1)
            continue
        m = re.search(r"Filing ID #(\d+)", s)
        if m:
            head["doc_id"] = m.group(1)
            continue
        m = re.match(r"^Digitally Signed:.*?,\s*(\d{2}/\d{2}/\d{4})", s)
        if m:
            head["filed"] = head["filed"] or iso(m.group(1))
            continue
        t = TXN.match(line)
        if t and iso(t.group("date")):
            if cur:
                rows.append(cur)
            owner = t.group("owner") or ""
            cur = {"owner": owner, "owner_name": OWNERS.get(owner, owner),
                   "_asset": t.group("asset"), "type": t.group("type"),
                   "type_name": TXN_TYPES.get(t.group("type"), t.group("type")),
                   "date": iso(t.group("date")), "notified": iso(t.group("notified")),
                   "amount": t.group("amount"), "status": None, "account": None}
            amount_open = cur["amount"].endswith("-")
            mode = "asset"
            continue
        if cur is None:
            continue
        if not s:
            if mode in ("description", "asset"):
                mode = "labels" if mode == "description" or "[" in cur["_asset"] else mode
            continue
        if PAGE_HEADER.match(s):
            continue
        if END.match(s):
            mode = "labels"
            continue
        label = next(((k, rx.match(line)) for k, rx in LABELS if rx.match(line)), None)
        if label:
            key, lm = label
            value = lm.group(1).strip()
            if key == "description":
                cur["description"] = value
                mode = "description"
            elif key in ("status", "account"):
                cur[key] = value
                mode = "labels"
            else:
                mode = "labels"
            continue
        if mode == "asset":
            parts = re.split(r"\s{2,}", s)
            if amount_open and re.fullmatch(r"\$[\d,]+", parts[-1]):
                cur["amount"] += " " + parts.pop()
                amount_open = False
            if parts and parts[0]:
                cur["_asset"] += " " + " ".join(parts)
        elif mode == "description":
            cur["description"] = cur.get("description", "") + " " + s
    if cur:
        rows.append(cur)
    head["rows"] = [_finish(r, head["filed"]) for r in rows]
    return head


# ──────────────────────────────── PDF → 텍스트 ────────────────────────────────

def find_pdftotext():
    """pdftotext 실행 파일: 환경변수 PDFTOTEXT_PATH → PATH → Git for Windows 기본 위치"""
    candidates = [os.getenv("PDFTOTEXT_PATH"), shutil.which("pdftotext"),
                  r"C:\Program Files\Git\mingw64\bin\pdftotext.exe",
                  r"C:\Program Files (x86)\Git\mingw64\bin\pdftotext.exe"]
    return next((c for c in candidates if c and os.path.exists(c)), None)


def pdf_bytes_to_text(data: bytes):
    exe = find_pdftotext()
    if not exe:
        return None
    fd, path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        out = subprocess.run([exe, "-layout", path, "-"], capture_output=True, timeout=60)
        return out.stdout.decode("utf-8", "replace") if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


# ──────────────────────────────── 웹 대시보드용 ────────────────────────────────

def _read_filing(filing: dict) -> dict:
    """보고서 1건의 거래 내역. 한 번 공시된 보고서는 바뀌지 않으므로 디스크에 영구 캐시"""
    path = os.path.join(CACHE_DIR, f"{filing['doc_id']}.json")
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    text = pdf_bytes_to_text(download(filing["url"]))
    if text is None:
        # pdftotext가 없으면 거래 내역 없이 공시 목록만 (캐시하지 않음 → 설치 후 다시 읽음)
        return {"doc_id": filing["doc_id"], "filed": filing["filed"], "parser": None, "rows": []}
    parsed = {"doc_id": filing["doc_id"], "filed": filing["filed"], "parser": "pdftotext",
              "rows": parse_ptr_text(text, filed=filing["filed"])["rows"]}
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(parsed, fh, ensure_ascii=False)
    return parsed


def get_congress_trades(days: int = 30, max_filings: int = 15) -> dict:
    """최근 `days`일 동안 공시된 하원 PTR 중 최신 `max_filings`건의 거래를 모아 반환"""
    today = _dt.date.today()
    rows = load_index(today.year)
    if today.month == 1:   # 연초에는 작년 말 공시도 함께
        try:
            rows += load_index(today.year - 1)
        except PtrError:
            pass
    since = (today - _dt.timedelta(days=days)).isoformat()
    filings = [r for r in rows if r["type"] == "P" and (r["filed"] or "") >= since]
    filings.sort(key=lambda r: (r["filed"] or "", r["doc_id"]), reverse=True)
    recent = filings[:max_filings]

    with ThreadPoolExecutor(max_workers=6) as pool:
        parsed = list(pool.map(_safe_read, recent))

    out_filings, by_ticker, total_trades = [], {}, 0
    for filing, p in zip(recent, parsed):
        member = filing["name"].replace("Hon. ", "")
        trades = []
        for row in p["rows"]:
            if not row.get("ticker"):
                continue   # 국채·펀드 등 티커 없는 자산은 제외
            trades.append({
                "ticker": row["ticker"], "asset": row["asset"], "asset_type": row.get("asset_type"),
                "type": row["type"], "type_ko": TXN_KO.get(row["type"], row["type"]),
                "date": row["date"], "amount": row["amount"],
                "amount_low": row["amount_low"], "amount_high": row["amount_high"],
                "owner_ko": OWNER_KO.get(row["owner"], row["owner"]),
                "days_to_disclose": row.get("days_to_disclose"), "late": row.get("late", False),
                "option": row.get("option"),
            })
            t = by_ticker.setdefault(row["ticker"], {"ticker": row["ticker"], "asset": row["asset"],
                                                     "buys": 0, "sells": 0, "members": set()})
            if row["type"] == "P":
                t["buys"] += 1
            elif row["type"].startswith("S"):
                t["sells"] += 1
            t["members"].add(member)
        trades.sort(key=lambda t: t["date"] or "", reverse=True)
        total_trades += len(trades)
        # 한 의원이 수십 건을 공시하기도 해서, 보고서(의원)별로 묶어 반환 → 화면에서 몇 건만 보여줌
        out_filings.append({"member": member, "district": filing["district"], "filed": filing["filed"],
                            "doc_id": filing["doc_id"], "url": filing["url"],
                            "parsed": p["parser"] is not None, "trades": trades})

    top = sorted(by_ticker.values(), key=lambda t: (len(t["members"]), t["buys"] + t["sells"]), reverse=True)[:6]
    for t in top:
        t["member_count"] = len(t["members"])
        t["members"] = sorted(t["members"])
    return {
        "since": since, "days": days,
        "filings": out_filings,              # 최신 공시순, 각 보고서 안의 거래는 최신 거래일순
        "total_filings": len(filings),       # 기간 내 전체 공시 수 (위 목록은 최신 max_filings건)
        "total_trades": total_trades,
        "top_tickers": top,
        "parser_available": find_pdftotext() is not None,
    }


def _safe_read(filing):
    try:
        return _read_filing(filing)
    except Exception as e:
        print(f"⚠️ PTR 읽기 실패({filing['doc_id']}): {e}")
        return {"doc_id": filing["doc_id"], "filed": filing["filed"], "parser": None, "rows": []}
