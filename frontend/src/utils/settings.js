import { useMemo } from 'react';
import { createStore } from './store';

/** 화면·동작 설정. 이 브라우저에만 저장됨 (테마는 theme.js가 따로 다룸) */
export const DEFAULTS = {
  color: 'kr',          // 상승·하락 색: kr 국내식(상승 빨강) | us 해외식(상승 초록) | cb 색약 보조(상승 주황)
  font: 'normal',       // 글자 크기: normal | large | xlarge
  simple: false,        // 간편 화면: 큰 글씨 + 메뉴·정보를 줄임
  refresh: 'x1',        // 시세 갱신 속도: x1 기본 | x2 보통 | x4 느리게 | off 화면을 열 때만
  startView: 'market',  // 앱을 열었을 때 처음 화면
  alertsOn: true,       // 가격 알림 확인
  alertPct: 5,          // 알림 가격을 정할 때 현재가에서 얼마나 떨어진 값으로 채울지(%)
  chatSave: true,       // AI 헬퍼 대화를 이 브라우저에 저장
};

export const COLOR_MODES = [
  { id: 'kr', label: '국내식', desc: '오르면 빨강, 내리면 파랑. 국내 증권 앱과 같아요.' },
  { id: 'us', label: '해외식', desc: '오르면 초록, 내리면 빨강. 미국 앱과 같아요.' },
  { id: 'cb', label: '색약 보조', desc: '오르면 주황, 내리면 파랑. 빨강과 초록이 헷갈릴 때 좋아요.' },
];
export const FONT_SIZES = [
  { id: 'normal', label: '보통' },
  { id: 'large', label: '크게' },
  { id: 'xlarge', label: '아주 크게' },
];
export const REFRESH_MODES = [
  { id: 'x1', label: '빠르게', desc: '기본. 순위는 5초마다 갱신해요.', mult: 1 },
  { id: 'x2', label: '보통', desc: '두 배 느리게 (순위 10초). 데이터를 덜 써요.', mult: 2 },
  { id: 'x4', label: '느리게', desc: '네 배 느리게 (순위 20초). 배터리를 아껴요.', mult: 4 },
  { id: 'off', label: '끄기', desc: '화면을 열 때와 다시 들어올 때만 불러와요.', mult: 0 },
];
export const START_VIEWS = [
  { id: 'market', label: '시장' },
  { id: 'watchlist', label: '내 관심목록' },
  { id: 'kis', label: '내 실계좌' },
  { id: 'news', label: '뉴스' },
];
export const ALERT_PCTS = [3, 5, 10];

const store = createStore('gsv.settings', {});
const merge = (raw) => ({ ...DEFAULTS, ...(raw && typeof raw === 'object' ? raw : {}) });

export const getSettings = () => merge(store.get());
export function useSettings() {
  const raw = store.use();
  return useMemo(() => merge(raw), [raw]);
}

/** html에 화면용 값(data-*)을 달아 CSS가 색·글자·간편 화면을 바꾸게 함 */
export function applySettings(s = getSettings()) {
  const el = document.documentElement;
  el.dataset.color = ['kr', 'us', 'cb'].includes(s.color) ? s.color : 'kr';
  el.dataset.font = ['normal', 'large', 'xlarge'].includes(s.font) ? s.font : 'normal';
  el.dataset.simple = s.simple ? 'on' : 'off';
}

export function setSetting(key, value) {
  if (!(key in DEFAULTS)) return;
  store.set({ ...(store.get() || {}), [key]: value });
  applySettings();
}

/** 갱신 속도 설정에 맞춰 시간 간격(ms)을 늘림. 0이면 반복 갱신 없음 */
export function scaleInterval(ms, refresh = getSettings().refresh) {
  if (!ms) return 0;
  const mult = REFRESH_MODES.find((r) => r.id === refresh)?.mult ?? 1;
  return mult === 0 ? 0 : ms * mult;
}

export function resetSettings() {
  store.set({});
  applySettings();
}
