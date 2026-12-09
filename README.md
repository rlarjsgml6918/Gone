<p align="center">
  <img src="frontend/public/icon-512.png" alt="Gone 로고" width="112" />
</p>

<h1 align="center">Gone</h1>

<p align="center"><b>주식 시세, 뉴스, 내 계좌를 한곳에서 보는 개인용 주식 앱</b></p>
<p align="center"><em>지나간 건 Gone. 이제는 올라갈 때.</em></p>

<p align="center">
  <a href="#화면">화면</a> ·
  <a href="#빠른-시작">빠른 시작</a> ·
  <a href="#주요-기능">주요 기능</a> ·
  <a href="#바이브-코딩과-ai-활용">AI 활용</a> ·
  <a href="#폰에서-쓰기">폰에서 쓰기</a> ·
  <a href="#자주-묻는-질문">FAQ</a> ·
  <a href="#더-자세한-내용">더 자세한 내용</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-20232a?style=flat-square&logo=react&logoColor=61dafb" alt="React" />
  <img src="https://img.shields.io/badge/Vite-646cff?style=flat-square&logo=vite&logoColor=white" alt="Vite" />
  <img src="https://img.shields.io/badge/Tailwind_v4-06b6d4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind" />
  <img src="https://img.shields.io/badge/PWA-6f63c2?style=flat-square" alt="PWA" />
  <img src="https://img.shields.io/badge/조회_전용-red?style=flat-square" alt="조회 전용" />
  <img src="https://img.shields.io/badge/상태-계속_개발_중-f59e0b?style=flat-square" alt="계속 개발 중" />
</p>

* * *

Gone은 국내·미국 주식을 보면서 **"왜 올랐는지, 지금 내 종목은 괜찮은지"** 를 근거와 함께 읽도록 돕는 앱입니다. 이름은 만든 사람 이름 '건'에서 왔고, "지나간(Gone) 건 보내 주고 이제는 올라갈 때"라는 뜻을 담았습니다. 로고의 끝이 오르는 화살표인 것도 그래서입니다.

사고팔라고 권하거나 오를지 맞히는 예측은 하지 않습니다. 판단과 책임은 늘 본인 몫입니다.

> [!IMPORTANT]
> 이 앱은 **조회 전용**입니다. 주문이나 결제 기능이 없고, AI의 글은 참고용입니다.

> [!NOTE]
> **계속 개발 중인 프로젝트입니다.** 직접 쓰면서 불편한 점을 고치고 기능을 하나씩 더하고 있어요. 화면과 기능은 앞으로 바뀔 수 있습니다. 최근 바뀐 내용은 [최근 업데이트](#최근-업데이트)에 있습니다.

## 화면

<p align="center">
  <img src="docs/screenshots/market-home.png" alt="시장 홈: 지수 카드, 장 시간, 실시간 순위" width="100%" />
</p>

<table>
  <tr>
    <td width="68%"><img src="docs/screenshots/stock-detail.png" alt="종목 상세: 회사 소개, 스타일 점검, 캔들 차트, 관련 종목" /></td>
    <td width="32%" rowspan="2"><img src="docs/screenshots/mobile-market.png" alt="폰 화면: 시장 홈" /></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/investor-guide.png" alt="투자 대가 헬퍼: 6개 분야 도감" /></td>
  </tr>
</table>

<p align="center"><sub>시장 홈 · 종목 상세 · 투자 대가 헬퍼 · 폰 화면 (2026년 12월, 다크 테마)</sub></p>

### 종목을 누르면 보이는 판단 도구

종목 상세의 **AI 종합 분석**은 기사와 주가를 맞대어 "이 뉴스를 믿어도 되나"를 숫자로 보여 줍니다. 판정은 AI가 아니라 계산으로 정해요.

| 호재 뉴스 성적표 | 예상 가격 범위 · 차트 신호 성적표 |
| --- | --- |
| <img src="docs/screenshots/ai-news-scorecard.png" alt="'오를 거다' 기사 뒤 20거래일 동안 실제로 오른 비율과, 기사는 좋았지만 떨어진 사례" /> | <img src="docs/screenshots/ai-price-range.png" alt="최근 변동성으로 본 20거래일 뒤 가격 범위와, 차트 신호가 떴을 때의 과거 성적" /> |
| '오를 거다' 기사 뒤 실제로 올랐는지, 아무 날이나 샀을 때와 비교해요 | 최근 출렁임으로 본 가격 범위와, 이 종목에서 신호가 떴을 때의 과거 성적이에요 |

이 밖에 최근 1년 급등·급락 날의 이유, 지금 뉴스의 호재·악재 표현, 뉴스 핵심 요약, 관련 종목도 함께 보여 줍니다.

<details>
<summary><b>화면 더 보기 (7장)</b></summary>

<br />

| 지금 뜨는 산업 | 외국인·기관 매매 동향 |
| --- | --- |
| <img src="docs/screenshots/hot-industries.png" alt="오늘 가장 많이 오른 국내 업종과 대표 종목" /> | <img src="docs/screenshots/investor-flows.png" alt="외국인·기관 순매수 상위 종목과 연속 매수 일수" /> |
| **증시 현황 히트맵 · 실시간 환율** | **주식 카테고리 (스크리너)** |
| <img src="docs/screenshots/market-dashboard.png" alt="업종별 히트맵과 환율 6종" /> | <img src="docs/screenshots/screener.png" alt="조건별 종목 고르기와 버핏 스타일 점검 결과" /> |
| **점검 규칙 켜고 끄기** | **라이트 테마** |
| <img src="docs/screenshots/style-rules.png" alt="15명의 투자 대가 규칙을 켜고 끄는 화면" /> | <img src="docs/screenshots/light-theme.png" alt="라이트 테마의 시장 홈" /> |

<p align="center">
  <b>AI 주식 헬퍼 (챗봇)</b><br />
  <img src="docs/screenshots/chatbot.png" alt="AI 주식 헬퍼 대화창 첫 화면" width="320" />
</p>

</details>

## 이런 분께 맞아요

- 증권사 앱 여러 개를 오가지 않고, 한 화면에서 내 종목과 시장을 보고 싶은 분
- 토스증권 같은 곳에 있는 종목까지 **직접 입력**해서 합쳐 보고 싶은 분
- 버핏·린치 같은 대가들의 기준으로 내 종목을 점검해 보고 싶은 분
- 진짜 돈 없이 **모의투자**로 연습하고 싶은 분
- 내 데이터를 남의 서버에 맡기지 않고 **내 PC에서 직접** 돌리고 싶은 분

## 빠른 시작

Windows 기준입니다. Python 3.11 이상과 Node.js가 필요합니다.

```powershell
git clone https://github.com/rlarjsgml6918/Gun_stock.git
cd Gun_stock
python -m venv venv
venv\Scripts\pip install -r requirements.txt
cd frontend; npm install; npm run build; cd ..
copy .env.example .env
venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

브라우저에서 **http://localhost:8000** 을 열면 끝입니다. 이 PC에서는 로그인이 필요 없습니다.

> [!NOTE]
> AI 요약과 챗봇을 쓰려면 `.env`의 `GROQ_API_KEY`에 본인의 키를 넣어 주세요. 키가 없어도 시세와 차트, 점검표 같은 계산 기능은 그대로 동작합니다.

> [!WARNING]
> 키 값은 절대 커밋하지 마세요. `.env`는 이미 git에서 제외돼 있습니다.

## 주요 기능

| | 기능 | 설명 |
| --- | --- | --- |
| 📈 | **시세와 시장** | 코스피·코스닥·나스닥·환율 한 줄 카드, 국내·미국 실시간 순위(미국 종목도 한글 이름), 종목 검색, 장 시간과 개장·마감 카운트다운 |
| 🔎 | **종목 상세** | 캔들·거래량 차트, 차트 신호, 기업 소개, 뉴스, AI 요약 |
| 🧭 | **투자 대가 헬퍼** | 6개 분야 42명의 투자 대가 도감, 그중 15명(버핏·그레이엄·멍거 등)의 기준을 켜서 내 종목 점검 |
| 🧾 | **내 종목 점검** | 증권사 계좌와 직접 입력한 종목을 합쳐 비중·점검표·AI 정리를 보여 줌 |
| 🎮 | **모의투자** | 가상 계좌(200만원)로 사고팔며 연습. 진짜 돈은 움직이지 않음 |
| 💬 | **AI 주식 헬퍼** | 모르는 용어와 종목을 물어보는 챗봇 |
| 🗓️ | **그 밖에** | 관심 종목, 알림, 증시 일정, 스크리너, 투자 교육, 다크·라이트 테마 |

<details>
<summary><b>기능을 더 자세히 보기</b></summary>

**시세와 시장**
- 지금 뜨는 산업, 외국인·기관 수급, 미국 의원 거래, 환율, 시장 히트맵
- 주식 카테고리(스크리너): 조건으로 국내 종목을 걸러 보기

**내 종목 점검**
- 한국투자증권 계좌(조회)와 직접 입력한 보유 종목(토스증권 등)의 평가손익과 비중 합산
- 점검표(쏠림, 현금 비중 등)와 AI 정리. AI 한도가 차면 규칙 기반 정리로 자동 대체
- 처음엔 비중 막대만 보이고, "자세히 보기"를 누르면 상세가 펼쳐짐

**투자 대가 헬퍼**
- 이름과 한 줄 소개를 보고, 눌러서 대표 아이디어·읽을 책을 확인
- 점검 규칙은 켜고 끌 수 있고, 규칙은 공개된 투자 원칙을 따름

**모의투자**
- 거래 내역을 바탕으로 한 조언 제공

**폰 화면**
- 홈 화면에 앱처럼 설치(PWA), 키보드가 올라와도 챗봇 화면이 맞게 줄어듦, 쉬운 화면/자세한 화면 전환

</details>

## 폰에서 쓰기

폰에서 쓰려면 **Tailscale**(같은 계정으로 연결되는 개인 통로)이 필요합니다. 공개 인터넷에는 열지 않습니다.

1. PC에서 `비밀번호 설정.bat`을 실행해 폰 접속용 비밀번호를 정합니다.
2. `방화벽 열기.bat`을 한 번 실행합니다. 8000번 포트를 Tailscale에만 엽니다.
3. `폰용 시작.bat`을 실행합니다. 화면을 빌드하고 서버를 켠 뒤 접속 주소를 알려 줍니다.
4. 폰에 Tailscale 앱을 설치하고 같은 계정으로 로그인한 뒤, 알려 준 주소를 엽니다.
5. 사파리 공유 버튼 → **홈 화면에 추가**를 누르면 앱처럼 쓸 수 있습니다.

PC를 켤 때마다 서버가 자동으로 켜지게 하려면 `서버 자동시작 켜기.bat`을 쓰세요.

## 안전하게 만들었어요

- **조회 전용:** 한국투자증권 연결은 잔고 조회만 합니다. 주문 기능이 없어서 폰이 뚫려도 계좌로 주문이 나가지 않습니다.
- **키는 `.env`에만:** 키와 비밀번호는 저장소에 올리지 않습니다.
- **Tailscale 전용이 기본:** 같은 Tailscale 계정의 기기만 들어올 수 있습니다.
- **비밀번호 로그인:** 이 PC가 아닌 기기는 로그인해야 하고, 틀리면 15분간 잠깁니다.
- **자동 주문 없음:** AI 조언이나 점검 결과가 주문으로 이어지지 않습니다.

접속 보안의 자세한 규칙은 [더 자세한 내용](#더-자세한-내용)에 있습니다.

## 바이브 코딩과 AI 활용

이 앱은 코드를 한 줄씩 직접 쓰기보다, **AI 코딩 도구에 한국어로 원하는 걸 말하고 결과를 확인하며 고쳐 가는 방식(바이브 코딩)** 으로 만들었습니다. AI를 실제 프로젝트에 어떻게 쓰는지 연습하는 것이 이 프로젝트의 또 다른 목적입니다.

### 사용한 AI

| 쓰임 | 도구 | 맡은 일 |
| --- | --- | --- |
| 개발 | **Claude Code** (Anthropic) | 기능 설계와 구현, 테스트 작성, 버그 수정, 보안 점검, 커밋 메시지·README 작성 |
| 개발 | **OpenAI Codex** | 일부 작업의 구현과 검토 |
| 앱 안의 AI | **Groq API** (`openai/gpt-oss-120b`) | 뉴스 요약, 오늘의 종목, 종목 AI 요약, 챗봇, 내 종목 점검 정리 |
| 문서 조회 | **Context7** | FastAPI·React·Tailwind 같은 라이브러리의 최신 문서 확인 |

Claude Code에는 디자인 점검(impeccable), 한국어 문구의 AI 티 줄이기(humanize-korean), 최소 변경 원칙(ponytail) 같은 스킬을 붙여 썼습니다.

### 이렇게 일했어요

1. **한국어로 짧게 요청:** "점검표 너무 커, 처음엔 비중 막대만 보여 줘"처럼 원하는 결과를 말합니다.
2. **AI가 코드를 읽고 고침:** 관련 파일과 호출하는 곳을 먼저 찾은 뒤 필요한 만큼만 바꿉니다.
3. **테스트로 확인:** 계산 로직에는 단위 테스트를 붙이고(현재 240개 이상), 매번 전체 테스트를 돌립니다.
4. **화면으로 확인:** 브라우저로 직접 열어 PC·폰 크기(393px)에서 글자 잘림, 확대, 스크롤을 봅니다.
5. **요청할 때만 커밋:** 필요한 파일만 골라 커밋하고, 키가 들어간 파일은 절대 올리지 않습니다.

### 해 보면서 배운 점

- **AI에게도 기준이 필요해요.** "토스증권 화면처럼, AI 티 나지 않게"처럼 레퍼런스를 주면 결과가 훨씬 나아집니다.
- **AI가 만든 숫자는 검증해야 해요.** AI 요약은 실제 시세·재무 자료만 근거로 쓰게 하고, 자료에 없는 말은 하지 않도록 지시했습니다. 한도가 차면 규칙 기반 정리로 대신합니다.
- **보안은 따로 점검해야 해요.** 초기 커밋에 API 키가 코드에 들어간 적이 있어, 키를 폐기하고 새로 발급한 뒤 `.env`로만 관리하게 바꿨습니다. 이후 접속 보안(Tailscale·비밀번호·출처 확인)을 따로 점검해 보강했습니다.
- **작게 나눠야 덜 망가져요.** 큰 기능도 "데이터 → 화면 → 테스트 → 확인" 단위로 나누면 되돌리기 쉽습니다.
- **돈이 오가는 기능은 일부러 뺐어요.** 주문 기능은 만들 수 있지만, 사고 위험 때문에 조회와 모의투자까지만 두었습니다.

## 최근 업데이트

계속 개발 중이라 기능이 자주 늘어나요. 최근에 바뀐 것들입니다 (2026년 12월).

- 시장 홈 맨 위에 코스피·코스닥·나스닥·원/달러 한 줄 카드
- 순위 표를 열면 지난번 값을 먼저 보여 줘서 빈 화면 없이 시작, 미국 종목도 한글 이름으로
- 켤 수 있는 투자 대가 점검 규칙을 5명에서 15명으로 확대
- 이 PC로 오는 요청도 출처를 확인하는 보안 보강, 챗봇 입력 크기 제한
- 앱 이름 Gone과 새 로고, 폰 홈 화면 아이콘
- 투자 대가 도감(6분야 42명), 내 종목 점검(증권사 계좌 + 직접 입력 합산)

전체 변경 기록은 [커밋 목록](https://github.com/rlarjsgml6918/Gun_stock/commits/main)에서 볼 수 있어요.

## 자주 묻는 질문

**왜 주문 기능이 없나요?**
진짜 돈이 오가는 기능이라 일부러 뺐습니다. 연습은 모의투자에서 합니다.

**AI 답이 갑자기 단순해졌어요.**
Groq의 하루 사용 한도가 찼을 때입니다. 이럴 땐 규칙 기반 정리로 대신 보여 주고, 다음 날 다시 AI가 씁니다.

**폰에서 접속이 안 돼요.**
`방화벽 열기.bat`을 실행했는지, PC와 폰 모두 Tailscale이 켜져 있는지, 서버가 떠 있는지 확인해 주세요. `비밀번호 설정.bat`을 아직 안 했다면 폰은 막혀 있습니다.

**폰 홈 화면 아이콘이 안 바뀌어요.**
폰은 처음 추가할 때 받은 아이콘을 계속 기억합니다. 홈 화면의 아이콘을 지우고 새로고침한 뒤 다시 추가해 주세요.

**화면을 고쳤는데 서버에서 안 바뀌어요.**
서버는 `frontend/dist`(빌드 결과)를 내려줍니다. `cd frontend; npm run build`를 다시 실행해 주세요.

**한국투자증권 키는 어디에 넣나요?**
`.env`에만 넣습니다. 앱은 잔고 조회만 하며, 주문 권한이 필요한 기능은 없습니다.

## 더 자세한 내용

아래는 개발하거나 설정을 바꿀 때 보는 내용입니다. 눌러서 펼쳐 보세요.

<details>
<summary><b>동작 구조</b></summary>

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

</details>

<details>
<summary><b>기술 스택</b></summary>

| 부분 | 기술 |
| --- | --- |
| 서버 | Python, FastAPI, uvicorn, aiohttp |
| 시세·종목 | yfinance, pykrx, BeautifulSoup |
| 화면 | React, Vite, Tailwind CSS v4, lucide-react |
| AI | Groq API (기본 모델 `openai/gpt-oss-120b`, `GROQ_MODEL`로 변경) |
| 계좌 | 한국투자증권 Open API (조회 전용) |
| 테스트 | unittest, httpx |

</details>

<details>
<summary><b>환경변수</b></summary>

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

</details>

<details>
<summary><b>실행 파일 모음</b></summary>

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

개발 중에는 서버와 화면을 따로 띄울 수 있습니다.

```powershell
venv\Scripts\python.exe -m uvicorn main:app --port 8000
cd frontend; npm run dev
```

</details>

<details>
<summary><b>프로젝트 구조</b></summary>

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
│       ├── components/      # 화면 조각 (detail/, market/, pages/)
│       └── utils/           # 저장소(store), 관심 종목, 훅
└── *.bat / *.ps1            # 실행·방화벽·자동시작 도구
```

</details>

<details>
<summary><b>API</b></summary>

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

</details>

<details>
<summary><b>접속 보안의 자세한 규칙</b></summary>

- **Tailscale 전용이 기본:** Tailscale 대역(`100.64.0.0/10`)에서만 접속을 받습니다. 집 와이파이까지 열려면 `폰용 시작(집 와이파이).bat`을 따로 써야 합니다.
- **비밀번호 로그인:** 이 PC(localhost)가 아닌 기기는 로그인해야 합니다. 비밀번호는 해시로만 `.env`에 저장됩니다.
- **접속 차단·잠금:** 틀린 비밀번호가 5번 반복되면 15분간 잠깁니다.
- **이 PC에서 온 요청도 확인:** 주소가 `localhost`류이고 출처(Origin)가 `localhost`인 요청만 받습니다. 악성 사이트가 이 PC의 앱을 몰래 부르거나(DNS 리바인딩) 데이터를 읽어 가는 것을 막습니다.
- **입력 크기 제한:** 챗봇 질문·대화 기록·관심 종목 개수에 상한이 있어, 터무니없이 큰 요청으로 AI 사용량을 쓰지 못합니다.
- **보안 헤더:** `X-Frame-Options`, CSP, `nosniff` 등을 응답에 붙이고, 계좌·보유 종목 응답은 캐시하지 않습니다.
- **즉시 반영:** `.env`의 비밀번호를 바꾸면 서버를 껐다 켜지 않아도 적용됩니다.
- **방화벽:** `방화벽 열기.bat`은 8000번 포트를 Tailscale 대역에만 엽니다.

</details>

<details>
<summary><b>테스트와 개발 메모</b></summary>

```powershell
venv\Scripts\python.exe -m unittest discover tests
cd frontend; npm run lint; npm run build
```

- **캐시 키:** 서버 캐시 키 이름은 서로 다른 함수에서 겹치면 안 됩니다. `tests/test_cache_keys.py`가 이를 검사합니다.
- **내 종목 점검:** 한국투자증권에 보유 종목이 없을 때는 예수금을 점검하지 않습니다. 토스증권만 쓰는 경우 예수금 0원이 경고로 잡히지 않게 하기 위해서입니다.
- **폰 화면:** iOS 사파리는 글자 크기 16px 미만 입력창에서 확대되므로 입력창은 16px을 유지합니다.
- **PWA 아이콘:** 아이콘 주소에 `?v=` 값을 붙여 둡니다. 아이콘을 바꿀 때 이 값을 올리고, 폰에서는 홈 화면 아이콘을 지우고 다시 추가해야 바뀝니다.

</details>

## 라이선스

개인 프로젝트라 라이선스를 따로 정하지 않았습니다.
