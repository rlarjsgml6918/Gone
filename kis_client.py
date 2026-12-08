"""한국투자증권(KIS) 오픈API — 조회 전용 클라이언트.

- 잔고조회(주식잔고조회, TTTC8434R / 모의 VTTC8434R)만 한다. 주문·정정·취소는 일부러 만들지 않았다.
- 키는 .env에서만 읽는다: KIS_APP_KEY, KIS_APP_SECRET, KIS_ACCOUNT_NO, KIS_ACCOUNT_PROD (모의는 KIS_PAPER_*).
- 접근토큰은 하루 단위라 data/ 폴더(git 제외)에 저장해서 재사용한다. 키·시크릿·토큰은 로그나 응답에 절대 내보내지 않는다.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

BASES = {"real": "https://openapi.koreainvestment.com:9443", "paper": "https://openapivts.koreainvestment.com:29443"}
BALANCE_PATH = "/uapi/domestic-stock/v1/trading/inquire-balance"
BALANCE_TR_ID = {"real": "TTTC8434R", "paper": "VTTC8434R"}
TOKEN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
KST = timezone(timedelta(hours=9))
TIMEOUT = 10
MAX_PAGES = 5


class KisError(Exception):
    """사용자에게 그대로 보여줘도 되는 메시지만 담는다 (키·토큰 값 금지)"""


def _clean(v) -> str:
    return (v or "").strip().strip('"').strip("'")


def load_config(env: str) -> dict | None:
    """env: 'real' | 'paper'. 필요한 값이 하나라도 비면 None"""
    pre = "KIS_" if env == "real" else "KIS_PAPER_"
    cfg = {
        "key": _clean(os.getenv(pre + "APP_KEY")),
        "secret": _clean(os.getenv(pre + "APP_SECRET")),
        "account": _clean(os.getenv(pre + "ACCOUNT_NO")),
        "prod": _clean(os.getenv("KIS_ACCOUNT_PROD")) or "01",   # 계좌 뒤 2자리는 둘이 같아도 되므로 하나만 둠
    }
    return cfg if cfg["key"] and cfg["secret"] and cfg["account"] else None


def configured() -> dict:
    return {"real": load_config("real") is not None, "paper": load_config("paper") is not None}


def mask_account(account: str) -> str:
    return "*" * max(len(account) - 2, 0) + account[-2:] if account else ""


# ───────────────────────────── 토큰 ─────────────────────────────

def _token_path(env: str) -> str:
    return os.path.join(TOKEN_DIR, f"kis_token_{env}.json")


def token_valid(saved: dict | None, now: datetime | None = None, margin_min: int = 10) -> bool:
    """저장된 토큰이 아직 쓸 만한가 (만료 10분 전부터는 새로 받음)"""
    try:
        exp = datetime.strptime(saved["expires"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
        return bool(saved.get("token")) and exp - timedelta(minutes=margin_min) > (now or datetime.now(KST))
    except (KeyError, TypeError, ValueError):
        return False


def _read_saved(env: str) -> dict | None:
    try:
        with open(_token_path(env), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def get_token(env: str, cfg: dict) -> str:
    saved = _read_saved(env)
    if saved and saved.get("key_tail") == cfg["key"][-6:] and token_valid(saved):
        return saved["token"]
    try:
        r = requests.post(BASES[env] + "/oauth2/tokenP", json={"grant_type": "client_credentials", "appkey": cfg["key"], "appsecret": cfg["secret"]},
                          timeout=TIMEOUT)
        body = r.json()
    except (requests.RequestException, ValueError):
        raise KisError("한국투자증권 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.")
    token = body.get("access_token")
    if not token:
        code = body.get("error_code") or ""
        raise KisError(f"토큰 발급에 실패했어요({code}). 앱키·앱시크릿이 맞는지, 실전/모의 종류가 맞는지 확인해 주세요."
                       if code else "토큰 발급에 실패했어요. 앱키·앱시크릿을 확인해 주세요.")
    os.makedirs(TOKEN_DIR, exist_ok=True)
    with open(_token_path(env), "w", encoding="utf-8") as f:
        json.dump({"token": token, "expires": body.get("access_token_token_expired", ""), "key_tail": cfg["key"][-6:]}, f)
    return token


# ───────────────────────────── 잔고 ─────────────────────────────

def _num(v, default=None):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def parse_balance(output1: list, output2: list) -> dict:
    """KIS 응답 → 우리 앱 형식. 수량 0인 종목은 뺀다.
    output1 각 줄: pdno 종목코드, prdt_name, hldg_qty 보유수량, pchs_avg_pric 매입평균가, prpr 현재가, evlu_amt 평가금액, evlu_pfls_amt 평가손익, evlu_pfls_rt 수익률
    output2 첫 줄: dnca_tot_amt 예수금, scts_evlu_amt 주식평가금액, tot_evlu_amt 총평가금액, evlu_pfls_smtl_amt 평가손익합계, pchs_amt_smtl_amt 매입금액합계"""
    positions = []
    for row in output1 or []:
        qty = _num(row.get("hldg_qty"), 0)
        if not qty:
            continue
        positions.append({
            "ticker": str(row.get("pdno", "")).strip(), "name": str(row.get("prdt_name", "")).strip(), "qty": int(qty),
            "avg_price": _num(row.get("pchs_avg_pric")), "price": _num(row.get("prpr")),
            "value": _num(row.get("evlu_amt")), "pnl": _num(row.get("evlu_pfls_amt")), "pnl_rate": _num(row.get("evlu_pfls_rt")),
        })
    s = (output2 or [{}])[0] or {}
    cost = _num(s.get("pchs_amt_smtl_amt"))
    pnl = _num(s.get("evlu_pfls_smtl_amt"))
    return {
        "positions": positions,
        "summary": {
            "cash": _num(s.get("dnca_tot_amt")), "stock_value": _num(s.get("scts_evlu_amt")), "total": _num(s.get("tot_evlu_amt")),
            "cost": cost, "pnl": pnl, "pnl_rate": round(pnl / cost * 100, 2) if cost and pnl is not None else None,
        },
    }


def fetch_balance(env: str) -> dict:
    cfg = load_config(env)
    if cfg is None:
        raise KisError("키가 설정되지 않았어요. .env의 KIS_ 항목을 확인해 주세요.")
    token = get_token(env, cfg)
    headers = {"content-type": "application/json; charset=utf-8", "authorization": f"Bearer {token}", "appkey": cfg["key"],
               "appsecret": cfg["secret"], "tr_id": BALANCE_TR_ID[env], "custtype": "P"}
    params = {"CANO": cfg["account"], "ACNT_PRDT_CD": cfg["prod"], "AFHR_FLPR_YN": "N", "OFL_YN": "", "INQR_DVSN": "02", "UNPR_DVSN": "01",
              "FUND_STTL_ICLD_YN": "N", "FNCG_AMT_AUTO_RDPT_YN": "N", "PRCS_DVSN": "00", "CTX_AREA_FK100": "", "CTX_AREA_NK100": ""}
    out1, out2, tr_cont = [], [], ""
    for _ in range(MAX_PAGES):
        headers["tr_cont"] = tr_cont
        try:
            r = requests.get(BASES[env] + BALANCE_PATH, headers=headers, params=params, timeout=TIMEOUT)
            body = r.json()
        except (requests.RequestException, ValueError):
            raise KisError("한국투자증권 서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.")
        if body.get("rt_cd") != "0":
            raise KisError(f"잔고를 조회하지 못했어요: {body.get('msg1') or '알 수 없는 오류'} ({body.get('msg_cd') or '-'})")
        out1 += body.get("output1") or []
        out2 = body.get("output2") or out2
        if r.headers.get("tr_cont") not in ("M", "F"):
            break
        params["CTX_AREA_FK100"], params["CTX_AREA_NK100"] = body.get("ctx_area_fk100", ""), body.get("ctx_area_nk100", "")
        tr_cont = "N"
        time.sleep(0.6)       # 모의 서버는 초당 호출 수가 적어서 여유를 둠
    data = parse_balance(out1, out2)
    data.update({"env": env, "account": mask_account(cfg["account"]), "fetched_at": datetime.now(KST).isoformat(timespec="seconds")})
    return data
