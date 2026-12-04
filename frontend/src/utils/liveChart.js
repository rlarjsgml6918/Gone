// 상세 차트의 '실시간' 계산: 지금 가격을 오늘 봉(또는 라인의 마지막 점)에 반영하고, 가로축 눈금과 숫자 표시를 만듦

const TZ = { KR: 'Asia/Seoul', US: 'America/New_York' };
const MAX_JUMP = 0.35;   // 마지막 값과 35% 넘게 다른 시세는 이상값으로 보고 무시

/** 그 시장의 오늘 날짜 'YYYY-MM-DD' */
export function todayIn(market, now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TZ[market] || TZ.KR }).format(now);
}

function usable(live, lastPrice) {
  return live && Number.isFinite(live.price) && live.price > 0 && lastPrice > 0 && Math.abs(live.price / lastPrice - 1) <= MAX_JUMP;
}

/** 실시간 가격을 마지막 캔들에 반영 (마지막 봉이 오늘 것일 때만. 종가를 지금 가격으로, 고가·저가는 넓혀 줌) */
export function applyLiveToCandles(candles, live, market, now = new Date()) {
  if (!candles?.length) return candles;
  const last = candles[candles.length - 1];
  if (last.t.slice(0, 10) !== todayIn(market, now) || !usable(live, last.c)) return candles;
  const next = candles.slice();
  next[next.length - 1] = { ...last, c: live.price, h: Math.max(last.h, live.price), l: Math.min(last.l, live.price) };
  return next;
}

/** 라인 차트(series: [{time, price}])의 마지막 점에 실시간 가격을 반영 (오늘 것일 때만) */
export function applyLiveToSeries(series, live, market, now = new Date()) {
  if (!series?.length) return series;
  const last = series[series.length - 1];
  if (String(last.time).slice(0, 10) !== todayIn(market, now) || !usable(live, last.price)) return series;
  const next = series.slice();
  next[next.length - 1] = { ...last, price: live.price };
  return next;
}

/** 가격 글자: 국내는 원 단위 정수, 미국은 소수 2자리 */
export function priceText(v, market) {
  if (v == null || Number.isNaN(v)) return '—';
  return market === 'US' ? v.toFixed(2) : Math.round(v).toLocaleString('ko-KR');
}

/** 거래량 글자: 1.2억 / 345만 / 8,200 */
export function volumeText(v) {
  if (!v) return '—';
  if (v >= 1e8) return `${(v / 1e8).toFixed(1)}억`;
  if (v >= 1e4) return `${Math.round(v / 1e4).toLocaleString('ko-KR')}만`;
  return Math.round(v).toLocaleString('ko-KR');
}

/** 가격 축의 깔끔한 눈금(1·2·2.5·5 단위)들 */
export function niceTicks(lo, hi, count = 4) {
  const rough = (hi - lo) / count || 1;
  const mag = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= rough) || mag * 10;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toFixed(8)));
  return out;
}

/** 가로축 눈금: 분봉 1일은 시각, 5일은 날짜가 바뀌는 봉, 일봉은 달이 바뀌는 봉(짧은 기간은 일정 간격의 날짜) → [{ i: 봉 위치, label }] */
export function xTicks(candles, period, maxTicks = 6) {
  const n = candles?.length || 0;
  if (!n) return [];
  const out = [];
  const monthDay = (t) => `${Number(t.slice(5, 7))}/${Number(t.slice(8, 10))}`;
  if (period === '1d') {
    const every = Math.max(1, Math.round(n / maxTicks));
    for (let i = 0; i < n; i += every) out.push({ i, label: candles[i].t.slice(11, 16) });
  } else if (period === '5d') {
    candles.forEach((c, i) => { if (i === 0 || c.t.slice(0, 10) !== candles[i - 1].t.slice(0, 10)) out.push({ i, label: monthDay(c.t) }); });
  } else if (period === '1m') {
    const every = Math.max(1, Math.round(n / maxTicks));
    for (let i = 0; i < n; i += every) out.push({ i, label: monthDay(candles[i].t) });
  } else {
    candles.forEach((c, i) => { if (i === 0 || c.t.slice(5, 7) !== candles[i - 1].t.slice(5, 7)) out.push({ i, label: `${Number(c.t.slice(5, 7))}월` }); });
  }
  // 너무 붙은 눈금은 솎아냄
  const minGap = Math.max(1, Math.floor(n / (maxTicks + 1)));
  return out.filter((t, k) => k === 0 || t.i - out[k - 1].i >= minGap || period === '5d').slice(0, maxTicks + 2);
}
