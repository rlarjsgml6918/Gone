<p align="center">
  <img src="frontend/public/icon-512.png" alt="Gone 로고" width="120" />
</p>

<h1 align="center">Gone</h1>

<p align="center"><em>내 돈은 이미 갔다. 그래도 차트는 오른다.</em></p>

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-20232a?style=flat-square&logo=react&logoColor=61dafb" alt="React" />
  <img src="https://img.shields.io/badge/Vite-646cff?style=flat-square&logo=vite&logoColor=white" alt="Vite" />
  <img src="https://img.shields.io/badge/Tailwind_v4-06b6d4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind" />
  <img src="https://img.shields.io/badge/PWA-6f63c2?style=flat-square" alt="PWA" />
  <img src="https://img.shields.io/badge/조회_전용-red?style=flat-square" alt="조회 전용" />
</p>

* * *

# Gone

주식 시세, 뉴스, 내 계좌를 한곳에서 보는 **개인용 주식 앱**입니다. 이름 'Gone'은 만든 사람 이름 '건'에서 왔고, 손실 난 날의 자조도 조금 담겼습니다.

국내·미국 주식을 보면서 "왜 올랐는지, 지금 내 종목은 괜찮은지"를 근거와 함께 읽도록 돕는 것이 목적입니다. 사고팔라고 권하거나 오를지 맞히는 예측은 하지 않습니다. 판단과 책임은 늘 본인 몫입니다. 폰 홈 화면에 앱처럼 설치해서 쓸 수 있습니다(PWA).

## 목차

1. [주요 기능](#주요-기능)
2. [안전 원칙](#안전-원칙)
3. [동작 구조](#동작-구조)
4. [기술 스택](#기술-스택)
5. [프로젝트 구조](#프로젝트-구조)
6. [설치](#설치)
7. [환경변수](#환경변수)
8. [실행](#실행)
9. [실행 파일 모음](#실행-파일-모음)
10. [API](#api)
11. [접속 보안](#접속-보안)
12. [테스트](#테스트)
13. [개발 메모](#개발-메모)
14. [자주 묻는 질문](#자주-묻는-질문)
15. [라이선스](#라이선스)

## 주요 기능

**시세와 시장**

- 국내·미국 실시간 순위, 급등락, 종목 검색(자동완성)
- 한국·미국 장 시간과 개장·마감 카운트다운, 조기 마감일 표시
- 지금 뜨는 산업, 외국인·기관 수급, 미국 의원 거래, 환율, 시장 히트맵
- 주식 카테고리(스크리너): 조건으로 국내 종목을 걸러 보기

**종목 상세**

- 캔들·거래량 차트와 차트 신호
- 기업 소개("이 회사는 무슨 회사인가요?"), 뉴스, AI 요약
- 관심 종목 별표와 알림

**투자 대가 헬퍼**

- 6개 분야 42명의 투자 대가 도감. 이름과 한 줄 소개를 보고, 눌러서 대표 아이디어·읽을 책을 확인
- 버핏·그레이엄·린치·오닐·그린블랫 등의 공개된 원칙을 점검 규칙으로 만들어 내 종목에 적용(켜고 끄기 가능)

**내 종목 점검**

- 한국투자증권 계좌(조회)와 직접 입력한 보유 종목(토스증권 등)을 합쳐 평가손익과 비중을 계산
- 점검표(쏠림, 현금 비중 등)와 AI 정리. AI 한도가 차면 규칙 기반 정리로 자동 대체
- 처음엔 비중 막대만 보이고, "자세히 보기"를 누르면 상세가 펼쳐짐

**모의투자 시뮬레이터**

- 가상 계좌(200만원)로 사고팔며 연습. 진짜 돈은 움직이지 않음
- 거래 내역을 바탕으로 한 조언

**AI 주식 헬퍼 챗봇**

- 모르는 용어와 종목을 물어보는 대화창. 폰에서 키보드가 올라와도 화면이 맞게 줄어듦

**그 밖에**

- 투자 교육 강의, 증시 일정, 다크·라이트 테마와 색상 선택, 쉬운 화면/자세한 화면 전환

## 안전 원칙

> 이 앱은 **조회 전용**입니다. 주문이나 결제 기능이 없습니다.

- 한국투자증권 연결은 잔고 조회만 합니다. 키와 비밀번호는 `.env`에만 두고 저장소에 올리지 않습니다.
- 기본은 **Tailscale 전용 접속**입니다. 같은 Tailscale 계정의 기기만 들어올 수 있습니다.
- 이 PC가 아닌 기기(폰)에서 접속하려면 비밀번호 로그인이 필요합니다.
- AI가 쓴 글은 참고용입니다. 투자 판단의 근거로 쓰지 마세요.
- AI 조언이나 점검 결과가 자동으로 주문으로 이어지지 않습니다.

## 동작 구조

```text
  폰 / 브라우저
       |  (Tailscale 주소, 포트 8000)
       v
  +-----------------------------+
  | FastAPI 서버 (main.py)       |
  |  - 접속 보안 미들웨어        |   비밀번호 로그인, 접속 차단·잠금
  |  - /api/*  (조회·계산·AI)    |
  |  - 빌드된 화면(frontend/dist)|   React 화면을 같은 서버가 내려줌
  +--+-----------+-----------+--+
     |           |           |
     v           v           v
  yfinance    한국투자증권    Groq API
  pykrx       Open API       (AI 요약·챗봇)
  (시세·종목)  (잔고 조회만)
```

- 서버가 빌드된 화면을 함께 내려줘서 한 포트(8000)로 PC와 폰이 모두 접속합니다.
- 외부 조회 결과는 짧은 시간 캐시해 같은 요청이 몰려도 부담을 줄입니다.
- AI(Groq) 하루 한도가 차면 규칙 기반 정리로 대신 보여 줍니다.

## 기술 스택

| 부분 | 기술 |
| --- | --- |
| 서버 | Python, FastAPI, uvicorn, aiohttp |
| 시세·종목 | yfinance, pykrx, BeautifulSoup |
| 화면 | React, Vite, Tailwind CSS v4, lucide-react |
| AI | Groq API (기본 모델 `openai/gpt-oss-120b`, `GROQ_MODEL`로 변경) |
| 계좌 | 한국투자증권 Open API (조회 전용) |
| 테스트 | unittest, httpx |

## 프로젝트 구조

```text
.
├── main.py                  # FastAPI 앱, API 라우트, 화면 서빙
├── security.py              # 접속 보안(비밀번호 로그인, Tailscale 전용, 잠금)
├── set_password.py          # 폰 접속용 비밀번호 설정
├── kis_client.py            # 한국투자증권 조회 전용 클라이언트
├── stock_price.py           # 시세 조회
├── stock_analysis.py        # 종목 분석
├── stock_search.py          # 종목 검색(자동완성)
├── company_profile.py       # 기업 소개
├── chart_signals.py         # 차트 신호
├── market_rank.py           # 실시간 순위, 산업, 수급
├── market_clock.py          # 한국·미국 장 시간
├── congress_trades.py       # 미국 의원 거래
├── screener.py              # 주식 카테고리(스크리너)
├── news_ai_vibe.py          # 뉴스·AI 호출(Groq)
├── investor_profiles.py     # 투자 대가 도감(6분야 42명)
├── famous_investors.py      # 유명 투자자 정보
├── style_helpers.py         # 투자 스타일 점검 규칙
├── portfolio_review.py      # 내 종목 점검(합산, 점검표, AI 정리)
├── manual_holdings.py       # 직접 입력한 보유 종목
├── simulator.py             # 모의투자 시뮬레이터
├── chat_helper.py           # AI 챗봇 계산 부분
├── portal.py                # 교육 강의, 증시 일정
├── requirements.txt
├── tests/                   # 단위·API 테스트
├── data/                    # 내 보유 종목 등 개인 데이터 (git 제외)
├── frontend/
│   ├── public/              # 아이콘, manifest(PWA)
│   └── src/
│       ├── App.jsx
│       ├── api.js           # 서버 API 호출
│       ├── components/      # 화면 조각
│       │   ├── detail/      # 종목 상세(차트 등)
│       │   ├── market/      # 시장 화면
│       │   └── pages/       # 탭별 페이지
│       └── utils/           # 저장소(store), 관심 종목, 훅
└── *.bat / *.ps1            # 실행·방화벽·자동시작 도구
```

## 설치

Windows 기준입니다. Python 3.11 이상과 Node.js가 필요합니다.

```powershell
git clone https://github.com/rlarjsgml6918/Gun_stock.git
cd Gun_stock
python -m venv venv
venv\Scripts\pip install -r requirements.txt
cd frontend
npm install
cd ..
copy .env.example .env
```

`.env`를 열어 `GROQ_API_KEY`에 본인의 키를 넣습니다. 한국투자증권 연결을 쓰려면 같은 파일에 계좌 키를 추가합니다.

> 키 값은 절대 커밋하지 마세요. `.env`는 이미 git에서 제외돼 있습니다.

## 환경변수

모두 `.env`에 둡니다. 비밀번호 관련 값은 `비밀번호 설정.bat`이 알아서 채웁니다.

| 이름 | 필수 | 설명 |
| --- | --- | --- |
| `GROQ_API_KEY` | AI 기능 | Groq API 키. 없으면 AI 요약과 챗봇이 동작하지 않습니다 |
| `GROQ_MODEL` | 선택 | 사용할 모델. 기본 `openai/gpt-oss-120b` |
| `KIS_APP_KEY`, `KIS_APP_SECRET` | 계좌 연동 | 한국투자증권 실계좌 앱 키 (조회 전용) |
| `KIS_ACCOUNT_NO`, `KIS_ACCOUNT_PROD` | 계좌 연동 | 계좌번호 앞 8자리와 뒤 2자리 (뒤 2자리 기본 `01`) |
| `KIS_PAPER_*` | 선택 | 모의투자 계좌용 같은 항목 |
| `APP_PASSWORD_HASH` | 폰 접속 | 다른 기기 접속용 비밀번호의 해시 |
| `APP_SESSION_SECRET` | 폰 접속 | 로그인 세션 서명용 비밀값 |
| `APP_ALLOW_LAN` | 선택 | 집 와이파이 같은 내부망 접속 허용 여부 (`폰용 시작(집 와이파이).bat`이 설정) |
| `SEC_USER_AGENT` | 선택 | SEC 조회에 쓸 사용자 에이전트 문자열 |

## 실행

폰에서 쓰려면 먼저 비밀번호를 정합니다.

1. `비밀번호 설정.bat`을 실행해 폰 접속용 비밀번호를 정합니다.
2. `폰용 시작.bat`을 실행합니다. 화면을 빌드하고 서버를 켠 뒤, Tailscale 주소를 알려 줍니다.
3. 폰에 Tailscale 앱을 설치하고 같은 계정으로 로그인한 뒤, 알려 준 주소를 엽니다.
4. 사파리 공유 버튼 → "홈 화면에 추가"를 누르면 앱처럼 쓸 수 있습니다.

이 PC에서만 볼 때는 `http://localhost:8000`을 열면 됩니다. 비밀번호는 필요 없습니다.

개발 중에는 서버와 화면을 따로 띄웁니다.

```powershell
venv\Scripts\python.exe -m uvicorn main:app --port 8000
cd frontend; npm run dev
```

화면을 고친 뒤 서버로 확인하려면 빌드가 필요합니다. 서버는 `frontend/dist`만 내려주기 때문입니다.

```powershell
cd frontend; npm run build
```

## 실행 파일 모음

| 파일 | 하는 일 |
| --- | --- |
| `비밀번호 설정.bat` | 폰 등 다른 기기에서 접속할 비밀번호를 정합니다 |
| `폰용 시작.bat` | 화면을 빌드하고 서버를 켭니다 (Tailscale 전용) |
| `폰용 시작(집 와이파이).bat` | 집 와이파이에서도 접속되게 켭니다 |
| `방화벽 열기.bat` / `방화벽 닫기.bat` | 8000번 포트를 Tailscale에만 열고 닫습니다 |
| `방화벽 열기(집 와이파이 포함).bat` | 집 내부망까지 포트를 엽니다 (집에서만 사용) |
| `서버 자동시작 켜기.bat` / `끄기.bat` | 윈도우에 로그인하면 서버가 창 없이 자동으로 켜집니다 |
| `서버 백그라운드 실행.ps1` | 자동시작이 호출하는 실행 스크립트 |
| `서버 끄기.bat` | 실행 중인 서버를 끕니다 |

## API

모든 경로는 `/api` 아래에 있습니다. 서버를 켠 뒤 `http://localhost:8000/docs`에서 자동 문서도 볼 수 있습니다.

| 분류 | 경로 | 설명 |
| --- | --- | --- |
| 인증 | `POST /auth/login`, `POST /auth/logout`, `GET /auth/status` | 폰 접속용 로그인 |
| 시세 | `GET /quote/live`, `GET /quotes`, `GET /rank` | 실시간 시세와 순위 |
| 검색 | `GET /search`, `GET /stock/resolve` | 종목 검색과 종목 찾기 |
| 종목 | `GET /stock/detail`, `GET /stock/analysis`, `GET /stock/profile` | 종목 상세, 분석, 기업 소개 |
| 차트 | `GET /chart/candles`, `GET /chart/mini` | 캔들 차트, 미니 차트 |
| 시장 | `GET /market/overview`, `/market/clock`, `/market/flows`, `/market/groups`, `/market/investors`, `/market/congress` | 시장 요약, 장 시간, 수급, 산업, 의원 거래 |
| 뉴스·AI | `GET /news`, `GET /analyze`, `GET /today-picks`, `POST /chat` | 뉴스, AI 분석, 오늘의 종목, 챗봇 |
| 카테고리 | `GET /screens`, `/screens/{id}`, `/screens/{id}/picks` | 조건별 종목 걸러 보기 |
| 투자 대가 | `GET /investors/profiles`, `GET /styles`, `GET /styles/evaluate` | 도감, 점검 규칙, 종목 평가 |
| 내 계좌 | `GET /kis/status`, `GET /kis/balance` | 한국투자증권 잔고 (조회) |
| 직접 입력 | `GET`·`POST /manual/holdings`, `DELETE /manual/holdings/{ticker}` | 직접 입력한 보유 종목 |
| 내 종목 점검 | `GET /portfolio/review`, `GET /portfolio/review/summary` | 합산 점검표와 AI 정리 |
| 모의투자 | `GET /sim/account`, `POST /sim/order`, `POST /sim/reset`, `GET /sim/advice`, `/sim/advice/summary` | 가상 계좌와 연습 주문 |
| 교육·일정 | `GET /education/topics`, `/education/lesson`, `GET /calendar` | 투자 교육과 증시 일정 |

## 접속 보안

폰이나 다른 기기에서 들어올 때를 위한 장치입니다.

- **Tailscale 전용이 기본:** Tailscale 대역(`100.64.0.0/10`)에서만 접속을 받습니다. 집 와이파이까지 열려면 따로 `폰용 시작(집 와이파이).bat`을 써야 합니다.
- **비밀번호 로그인:** 이 PC(localhost)가 아닌 기기는 로그인해야 합니다. 비밀번호는 해시로만 `.env`에 저장됩니다.
- **접속 차단·잠금:** 틀린 비밀번호가 반복되면 잠깁니다.
- **이 PC에서 온 요청도 확인:** 주소가 `localhost`류이고 출처(Origin)가 `localhost`인 요청만 받습니다. 악성 사이트가 이 PC의 앱을 몰래 부르거나(DNS 리바인딩, 몰래 요청) 데이터를 읽어 가는 것을 막습니다.
- **입력 크기 제한:** 챗봇 질문·대화 기록·관심 종목 개수에 상한이 있어, 터무니없이 큰 요청으로 AI 사용량을 쓰지 못합니다.
- **보안 헤더:** `X-Frame-Options`, CSP, `nosniff` 등을 응답에 붙이고, 계좌·보유 종목 응답은 캐시하지 않습니다.
- **즉시 반영:** `.env`의 비밀번호를 바꾸면 서버를 껐다 켜지 않아도 적용됩니다.
- **방화벽:** `방화벽 열기.bat`은 8000번 포트를 Tailscale 대역에만 엽니다.

## 테스트

서버 실행에 필요 없는 `httpx`만 테스트에 추가로 쓰입니다.

```powershell
venv\Scripts\python.exe -m unittest discover tests
```

화면은 린트와 빌드로 확인합니다.

```powershell
cd frontend
npm run lint
npm run build
```

## 개발 메모

- **캐시 키:** 서버 캐시 키 이름은 서로 다른 함수에서 겹치면 안 됩니다. `tests/test_cache_keys.py`가 이를 검사합니다.
- **내 종목 점검:** 한국투자증권에 보유 종목이 없을 때는 예수금을 점검하지 않습니다. 토스증권만 쓰는 경우 예수금 0원이 경고로 잡히지 않게 하기 위해서입니다.
- **폰 화면:** iOS 사파리는 글자 크기 16px 미만 입력창에서 확대되므로 입력창은 16px을 유지합니다.
- **PWA 아이콘:** 아이콘 주소에 `?v=` 값을 붙여 둡니다. 아이콘을 바꿀 때 이 값을 올리고, 폰에서는 홈 화면 아이콘을 지우고 다시 추가해야 바뀝니다.

## 자주 묻는 질문

**왜 주문 기능이 없나요?**
진짜 돈이 오가는 기능이라 일부러 뺐습니다. 폰이 뚫리거나 비밀번호가 새도 계좌로 주문이 나가지 않게 하려는 것입니다. 연습은 모의투자 시뮬레이터에서 합니다.

**폰 홈 화면 아이콘이 안 바뀌어요.**
폰은 처음 추가할 때 받은 아이콘을 계속 기억합니다. 홈 화면의 아이콘을 지우고, 새로고침한 뒤 다시 추가해 주세요.

**AI 답이 갑자기 단순해졌어요.**
Groq의 하루 사용 한도가 찼을 때입니다. 이럴 땐 규칙 기반 정리로 대신 보여 주고, 다음 날 다시 AI가 씁니다.

**폰에서 접속이 안 돼요.**
`방화벽 열기.bat`을 한 번 실행했는지, PC와 폰 모두 Tailscale이 켜져 있는지, 서버가 떠 있는지 확인해 주세요. `비밀번호 설정.bat`을 아직 안 했다면 폰은 막혀 있습니다.

**화면을 고쳤는데 서버에서 안 바뀌어요.**
서버는 `frontend/dist`(빌드 결과)를 내려줍니다. `npm run build`를 다시 실행해 주세요.

**한국투자증권 키는 어디에 넣나요?**
`.env`에만 넣습니다. 앱은 잔고 조회만 하며, 주문 권한이 필요한 기능은 없습니다.

## 라이선스

개인 프로젝트라 라이선스를 따로 정하지 않았습니다.
