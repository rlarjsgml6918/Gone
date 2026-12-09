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

주식 시세, 뉴스, 내 계좌를 한곳에서 보는 **개인용 주식 앱**이에요. 이름 'Gone'은 만든 사람 이름 '건'에서 왔고, 손실 난 날의 자조도 조금 담겼어요.

국내·미국 주식을 보면서 "왜 올랐는지, 지금 내 종목은 괜찮은지"를 근거와 함께 읽게 돕는 게 목적이에요. 사고팔라고 권하거나 오를지 맞히는 예측은 하지 않아요. 판단과 책임은 늘 본인 몫이에요.

폰 홈 화면에 앱처럼 설치해서 쓸 수 있어요.

## 무엇을 볼 수 있나

- **시세와 순위:** 국내·미국 실시간 순위, 급등락, 종목 검색, 한국·미국 장 시간과 개장·마감 카운트다운
- **종목 상세:** 캔들·거래량 차트, 차트 신호, 기업 정보, 뉴스, AI 요약
- **투자 대가 헬퍼:** 6개 분야 42명의 대가를 도감으로 보고, 버핏·그레이엄 등의 기준으로 내 종목을 점검해요
- **내 종목 점검:** 한국투자증권 계좌와 직접 입력한 보유 종목(토스증권 등)을 합쳐 비중과 점검표, AI 정리를 보여 줘요
- **모의투자 시뮬레이터:** 진짜 돈 없이 가상 계좌로 연습해요
- **AI 주식 헬퍼 챗봇:** 모르는 용어와 종목을 물어봐요
- **그 밖에:** 관심 종목, 알림, 일정, 스크리너, 투자 교육, 다크·라이트 테마

## 안전하게 만들었어요

> 이 앱은 **조회 전용**이에요. 주문이나 결제 기능이 없어요.

- 한국투자증권 연결은 잔고 조회만 해요. 키와 비밀번호는 `.env`에만 두고 저장소에 올리지 않아요.
- 기본은 **Tailscale 전용 접속**이에요. 같은 Tailscale 계정의 기기만 들어올 수 있어요.
- 이 PC가 아닌 기기(폰)에서 접속하려면 비밀번호 로그인이 필요해요.
- AI가 쓴 글은 참고용이에요. 투자 판단의 근거로 쓰지 마세요.

## 구성

| 부분 | 기술 |
| --- | --- |
| 서버 | Python, FastAPI, yfinance, pykrx |
| 화면 | React, Vite, Tailwind CSS v4 |
| AI | Groq API (한도가 차면 자동으로 규칙 기반 정리로 대체) |
| 계좌 | 한국투자증권 Open API (조회 전용) |

서버가 빌드된 화면(`frontend/dist`)을 함께 내려줘서, 한 포트(8000)로 PC와 폰 모두 접속해요.

## 설치

Windows 기준이에요. Python 3.11 이상과 Node.js가 필요해요.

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

`.env`를 열어 `GROQ_API_KEY`에 본인의 키를 넣어요. AI 기능만 이 키가 필요해요. 한국투자증권 연결을 쓰려면 같은 `.env`에 계좌 키를 추가해요.

> 키 값은 절대 커밋하지 마세요. `.env`는 이미 git에서 제외돼 있어요.

## 실행

폰에서 쓰려면 먼저 비밀번호를 정해요.

1. `비밀번호 설정.bat`을 실행해 폰 접속용 비밀번호를 정해요.
2. `폰용 시작.bat`을 실행해요. 화면을 빌드하고 서버를 켠 뒤, Tailscale 주소를 알려 줘요.
3. 폰에 Tailscale 앱을 설치하고 같은 계정으로 로그인한 뒤, 알려 준 주소를 열어요.
4. 사파리 공유 버튼 → "홈 화면에 추가"를 누르면 앱처럼 쓸 수 있어요.

이 PC에서만 볼 때는 `http://localhost:8000`을 열면 돼요. 비밀번호는 필요 없어요.

개발 중에는 서버와 화면을 따로 띄워요.

```powershell
venv\Scripts\python.exe -m uvicorn main:app --port 8000
cd frontend; npm run dev
```

## 파일 모음

| 파일 | 하는 일 |
| --- | --- |
| `비밀번호 설정.bat` | 폰 등 다른 기기에서 접속할 비밀번호를 정해요 |
| `폰용 시작.bat` | 화면을 빌드하고 서버를 켜요 (Tailscale 전용) |
| `폰용 시작(집 와이파이).bat` | 집 와이파이에서도 접속되게 켜요 |
| `방화벽 열기.bat` / `방화벽 닫기.bat` | 8000번 포트를 Tailscale에만 열고 닫아요 |
| `서버 자동시작 켜기.bat` / `끄기.bat` | 윈도우에 로그인하면 서버가 뒤에서 자동으로 켜져요 |
| `서버 끄기.bat` | 실행 중인 서버를 꺼요 |

## 테스트

```powershell
venv\Scripts\python.exe -m unittest discover tests
```

## 자주 묻는 질문

**왜 주문 기능이 없나요?**
진짜 돈이 오가는 기능이라 일부러 뺐어요. 폰이 뚫리거나 비밀번호가 새도 계좌로 주문이 나가지 않게 하려는 거예요. 연습은 모의투자 시뮬레이터에서 해요.

**폰 홈 화면 아이콘이 안 바뀌어요.**
폰은 처음 추가할 때 받은 아이콘을 계속 기억해요. 홈 화면의 아이콘을 지우고, 새로고침한 뒤 다시 추가해 주세요.

**AI 답이 갑자기 단순해졌어요.**
Groq의 하루 사용 한도가 찼을 때예요. 이럴 땐 규칙 기반 정리로 대신 보여 주고, 다음 날 다시 AI가 써요.

**폰에서 접속이 안 돼요.**
`방화벽 열기.bat`을 한 번 실행했는지, PC와 폰 모두 Tailscale이 켜져 있는지, 서버가 떠 있는지 확인해 주세요.

## 라이선스

개인 프로젝트라 라이선스를 따로 정하지 않았어요.
