import { createStore } from './store';

/** 화면 테마: 'dark'(기본) | 'light' | 'system'(기기 설정을 따라감). 이 브라우저에만 저장됨.
 *  index.html이 페이지가 그려지기 전에 같은 값을 먼저 적용해서 깜빡이지 않음 */
const theme = createStore('gsv.theme', 'dark');

export const THEMES = [
  { id: 'dark', label: '다크', desc: '어두운 남색 바탕. 눈이 편하고 밤에 보기 좋아요.' },
  { id: 'light', label: '라이트', desc: '밝은 회색 바탕. 낮이나 밝은 곳에서 보기 좋아요.' },
  { id: 'system', label: '기기 설정 따라가기', desc: '폰이나 PC의 다크·라이트 설정을 그대로 따라가요.' },
];

const normalize = (v) => (v === 'light' || v === 'system' ? v : 'dark');
const systemIsLight = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: light)').matches;
const resolve = (id) => (id === 'system' ? (systemIsLight() ? 'light' : 'dark') : id);

export function applyTheme(id) {
  const t = resolve(normalize(id));
  document.documentElement.dataset.theme = t;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', t === 'light' ? '#f2f4f6' : '#0a0d14');
}

/** 앱이 시작될 때 한 번: 저장된 테마를 적용하고, 기기 설정이 바뀌면 '기기 설정 따라가기'일 때만 같이 바꿈 */
export function initTheme() {
  applyTheme(theme.get());
  window.matchMedia?.('(prefers-color-scheme: light)').addEventListener('change', () => {
    if (normalize(theme.get()) === 'system') applyTheme('system');
  });
}

export const useTheme = () => normalize(theme.use());

export function setTheme(id) {
  theme.set(normalize(id));
  applyTheme(id);
}
