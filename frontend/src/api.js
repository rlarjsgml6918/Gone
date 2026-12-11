// 백엔드 주소: 개발 중에는 로컬 서버(127.0.0.1:8000), 빌드해서 서버가 함께 내려줄 때는 지금 접속한 주소(폰에서도 그대로 동작).
// frontend/.env 에 VITE_API_URL=... 로 바꿀 수도 있음
export const API_BASE_URL = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '');

/** 서버가 '로그인이 필요해요(401)'라고 하면 화면 전체에 알려서 로그인 화면을 띄우게 함 */
export const AUTH_REQUIRED_EVENT = 'gsv-auth-required';
export function authGuard(res) {
  if (res.status === 401) {
    window.dispatchEvent(new Event(AUTH_REQUIRED_EVENT));
    throw new Error('로그인이 필요해요.');
  }
  return res;
}

async function getJson(path, params, signal) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== ''));
  const res = authGuard(await fetch(`${API_BASE_URL}${path}?${qs}`, { signal, credentials: 'include' }));
  const text = await res.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(`서버 응답이 올바른 JSON이 아닙니다: ${text.substring(0, 100)}...`);
  }
  if (data.error) throw new Error(data.error);
  return data;
}

/** 홈 화면: 한국·미국 장 상태와 다음 개장·마감 시각 */
export function fetchMarketClock(signal) {
  return getJson('/api/market/clock', {}, signal);
}

/** 홈 화면 맨 위: 코스피·코스닥·나스닥·원/달러 한 줄 카드 */
export function fetchMarketIndices(signal) {
  return getJson('/api/market/indices', {}, signal);
}

/** 홈 화면: AI가 최근 뉴스로 고른 오늘의 추천 종목 (근거 기사 포함) */
export function fetchTodayPicks(styles, signal) {
  return getJson('/api/today-picks', { styles: (styles || []).join(',') }, signal);
}

/** 종목 한눈에 보기: 5개 축 점수 + 증권사 컨센서스 + 다가오는 일정 */
export function fetchStockSnapshot(ticker, signal) {
  return getJson('/api/stock/snapshot', { ticker }, signal);
}

/** 뉴스 유형별 과거 반응 + 사자 vs 팔자 토론 + 켜 둔 투자 대가 관점 */
export function fetchStockInsight(ticker, styles, signal) {
  return getJson('/api/stock/insight', { ticker, styles: styles.join(',') }, signal);
}

/** AI 추천 성적표: 기록된 추천의 5·20거래일 뒤 수익률과 시장 대비 초과 수익 */
export function fetchPickRecord(signal) {
  return getJson('/api/today-picks/record', {}, signal);
}

/** 유명 투자자 13명의 최신 13F 보유 종목과 분기 변화 */
export function fetchFamousInvestors(signal) {
  return getJson('/api/market/investors', {}, signal);
}

/** 미국 하원의원 주식 거래 공시 (최근 30일) */
export function fetchCongressTrades(signal) {
  return getJson('/api/market/congress', {}, signal);
}

/** 메인 대시보드: 환율 6종 + 국내/미국 섹터 히트맵 */
export function fetchMarketOverview(signal) {
  return getJson('/api/market/overview', {}, signal);
}

/** 종목 AI 종합 분석: 급등·급락 이유, 호재 뉴스 성적표, 예상 가격 범위, 차트 신호 성적 */
export function fetchStockAnalysis({ ticker, name }, signal) {
  return getJson('/api/stock/analysis', { ticker, name }, signal);
}

/**
 * 종목 상세 정보
 * include: 'market'(시세·차트·지표) | 'insights'(관련주·뉴스·AI요약) | 'all'
 */
export function fetchStockDetail({ ticker, name, period = '1m', include = 'all' }, signal) {
  return getJson('/api/stock/detail', { ticker, name, period, include }, signal);
}

/** 포털 화면: 시장 뉴스 (호재·악재 표현 표시 포함) */
export function fetchNews(signal) {
  return getJson('/api/news', {}, signal);
}

/** 관심목록·알림용 현재가: tickers는 '005930,NVDA' 형태 */
export function fetchQuotes(tickers, signal) {
  return getJson('/api/quotes', { tickers }, signal);
}

/** 종목 이름·티커 → { ticker, name, market } */
export function resolveStock(q, signal) {
  return getJson('/api/stock/resolve', { q }, signal);
}

export function fetchEducationTopics(signal) {
  return getJson('/api/education/topics', {}, signal);
}

export function fetchLesson(topic, signal) {
  return getJson('/api/education/lesson', { topic }, signal);
}

export function fetchCalendar({ year, month }, signal) {
  return getJson('/api/calendar', { year, month }, signal);
}

/** 시장 탭: 실시간 순위. sort=value|volume|up|down|cap, market=ALL|KR|US */
export function fetchRank({ sort, market, etf }, signal) {
  return getJson('/api/rank', { sort, market, etf: etf ? 'true' : 'false', limit: 50 }, signal);
}

/** 지금 뜨는 업종/테마 (kind=industry|theme) */
export function fetchGroups(kind, signal) {
  return getJson('/api/market/groups', { kind }, signal);
}

/** 외국인·기관 순매수 (직전 거래일 확정) */
export function fetchFlows(signal) {
  return getJson('/api/market/flows', {}, signal);
}

/** 마우스를 올렸을 때 보여 줄 일봉 */
export function fetchMiniChart(ticker, signal) {
  return getJson('/api/chart/mini', { ticker, days: 90 }, signal);
}

/** 주식 카테고리 목록. market: 'KR'(한국) | 'US'(미국) */
export function fetchScreens(market, signal) {
  return getJson('/api/screens', { market }, signal);
}

export function fetchScreen(id, market, signal) {
  return getJson(`/api/screens/${encodeURIComponent(id)}`, { market }, signal);
}

/** 주식 카테고리: 현재 필터(규모·시장·한 주 가격)에 남은 후보 중 AI가 고른 5종목 (한국·미국 따로) */
export function fetchScreenPicks(id, { size, exchange, band, styles, market }, signal) {
  return getJson(`/api/screens/${encodeURIComponent(id)}/picks`, {
    size, exchange, min_price: band?.min, max_price: band?.max, styles: (styles || []).join(','), market,
  }, signal);
}

async function postJson(path, body, signal) {
  const res = authGuard(await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal, credentials: 'include',
  }));
  const text = await res.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(`서버 응답이 올바른 JSON이 아닙니다: ${text.substring(0, 100)}...`);
  }
  if (data.error) throw new Error(data.error);
  if (data.detail) throw new Error('요청 내용을 확인해 주세요.');
  return data;
}

/** 시뮬레이터: 계좌 현황. visit=true면 지난 접속 이후 변화를 받고 지금 상태를 기억해 둠 */
export function fetchSimAccount(visit, signal) {
  return getJson('/api/sim/account', { visit: visit ? 'true' : 'false' }, signal);
}

/** 한국투자증권 내 실계좌 (조회 전용). env: 'real' | 'paper' */
export function fetchKisBalance(env, signal) {
  return getJson('/api/kis/balance', { env }, signal);
}

export function fetchKisStatus(signal) {
  return getJson('/api/kis/status', {}, signal);
}

/** 내가 직접 입력한 보유 종목(예: 토스증권)과 평가손익 */
/** 내 종목 점검: 실계좌 + 직접 입력 종목을 합친 숫자·살펴볼 점·종목별 의견 (AI 없이 계산) */
export function fetchPortfolioReview(signal) {
  return getJson('/api/portfolio/review', {}, signal);
}

/** 리스크 점검: 비중 큰 종목, 시장 -10%일 때 예상 손실(베타), 최근 60일 최저가, 흔들림 큰 종목 */
export function fetchPortfolioStress(signal) {
  return getJson('/api/portfolio/stress', {}, signal);
}

/** 내 종목 점검의 AI 요약 (한도에 걸리면 계산 결과를 정리한 글로 대신 오고 ai:false) */
export function fetchPortfolioSummary(signal) {
  return getJson('/api/portfolio/review/summary', {}, signal);
}

export function fetchManualHoldings(signal) {
  return getJson('/api/manual/holdings', {}, signal);
}

/** 한 종목 추가·수정 (같은 종목이면 덮어씀). avgPrice: 국내 원, 미국 달러 */
export function saveManualHolding({ ticker, name, qty, avgPrice }) {
  return postJson('/api/manual/holdings', { ticker, name, qty, avg_price: avgPrice });
}

export async function deleteManualHolding(ticker) {
  const res = authGuard(await fetch(`${API_BASE_URL}/api/manual/holdings/${encodeURIComponent(ticker)}`, { method: 'DELETE', credentials: 'include' }));
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.error || data.detail) throw new Error(data.error || '삭제하지 못했어요.');
  return data;
}

/** 시뮬레이터: 시장가 주문 (side: buy | sell) */
export function placeSimOrder({ ticker, side, qty, name }) {
  return postJson('/api/sim/order', { ticker, side, qty, name });
}

export function resetSimAccount() {
  return postJson('/api/sim/reset', {});
}

/** 시뮬레이터: 보유 종목 점검 (뉴스 + 가격 흐름) */
export function fetchSimAdvice(signal) {
  return getJson('/api/sim/advice', {}, signal);
}

/** 시뮬레이터: 보유 종목 뉴스의 AI 요약 (느릴 수 있어 점검 의견과 따로 받음) */
export function fetchSimAdviceSummary(signal) {
  return getJson('/api/sim/advice/summary', {}, signal);
}

/** 종목 상세: '이 회사는 무슨 회사인가요?' 소개 (한국어 문장 목록) */
export function fetchStockProfile(ticker, signal) {
  return getJson('/api/stock/profile', { ticker }, signal);
}

/** 투자 스타일 헬퍼 소개 목록 */
export function fetchStyles(signal) {
  return getJson('/api/styles', {}, signal);
}

/** 투자 대가 도감: { categories: [{id,name,desc}], investors: [...] } */
export function fetchInvestorProfiles(signal) {
  return getJson('/api/investors/profiles', {}, signal);
}

/** 관심 종목을 켜 둔 투자 스타일 기준으로 점검 */
export function fetchStyleEvaluation(tickers, styles, signal) {
  return getJson('/api/styles/evaluate', { tickers: tickers.join(','), styles: styles.join(',') }, signal);
}

/** 검색창 자동완성: 글자를 치면 국내·미국 종목 후보 [{ ticker, name, market, exchange, kind }] */
export function fetchSearch(q, signal) {
  return getJson('/api/search', { q }, signal);
}

/** AI 주식 헬퍼 챗봇: 질문 한 개와 이전 대화를 보내면 답을 받음 → { reply, ai, stocks: [{ticker, name, market}], note } */
export function sendChat({ message, history, useMyData, watchlist }, signal) {
  return postJson('/api/chat', { message, history, use_my_data: useMyData, watchlist }, signal);
}

/** 상세 화면 캔들(양봉·음봉)+거래량 차트: period = 1d|5d(분봉) · 1m|6m|ytd|1y(일봉) → { candles: [{t,o,h,l,c,v}], interval } */
export function fetchCandles(ticker, period, signal) {
  return getJson('/api/chart/candles', { ticker, period }, signal);
}

/** 지금 가격과 전일 대비 등락률 (서버 3초 캐시) */
export function fetchLiveQuote(ticker, signal) {
  return getJson('/api/quote/live', { ticker }, signal);
}

/** 접속 보안: 이 PC에서 직접 쓰면 로그인이 필요 없고(required=false), 폰 등에서는 비밀번호 로그인이 필요 */
export async function fetchAuthStatus(signal) {
  const res = await fetch(`${API_BASE_URL}/api/auth/status`, { signal, credentials: 'include' });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || '서버에 연결하지 못했어요.'), { code: data.code });
  return data;
}

export async function loginWithPassword(password) {
  const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ password }), credentials: 'include',
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || '로그인하지 못했어요.'), { code: data.code });
  return data;
}

export async function logout() {
  await fetch(`${API_BASE_URL}/api/auth/logout`, { method: 'POST', credentials: 'include' });
}
