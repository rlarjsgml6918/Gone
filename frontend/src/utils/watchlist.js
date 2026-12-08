import { createStore } from './store';

// 관심목록: [{ ticker, name, market }]
const watch = createStore('gsv.watchlist', []);
export const useWatchlist = watch.use;
export const getWatchlist = watch.get;

export function toggleWatch(item) {
  const list = watch.get();
  watch.set(list.some((w) => w.ticker === item.ticker)
    ? list.filter((w) => w.ticker !== item.ticker)
    : [...list, { ticker: item.ticker, name: item.name, market: item.market }]);
}
export const addWatch = (item) => {
  if (!watch.get().some((w) => w.ticker === item.ticker)) toggleWatch(item);
};

// 가격 알림: [{ id, ticker, name, market, dir: 'above'|'below', price, createdAt, triggeredAt?, triggeredPrice?, seen? }]
const alerts = createStore('gsv.alerts', []);
export const useAlerts = alerts.use;
export const getAlerts = alerts.get;
export const setAlerts = alerts.set;

export function addAlert({ ticker, name, market, dir, price }) {
  alerts.set([...alerts.get(), { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, ticker, name, market, dir, price, createdAt: Date.now() }]);
}
export const removeAlert = (id) => alerts.set(alerts.get().filter((a) => a.id !== id));
export const markAlertsSeen = () => {
  if (alerts.get().some((a) => a.triggeredAt && !a.seen)) alerts.set(alerts.get().map((a) => (a.triggeredAt ? { ...a, seen: true } : a)));
};

// AI 주식교육: 읽은 주제 id 목록
const edu = createStore('gsv.edu', []);
export const useEduDone = edu.use;
export const markEduDone = (id) => { if (!edu.get().includes(id)) edu.set([...edu.get(), id]); };

// 켜 둔 투자 스타일: ['buffett', ...]  (처음에는 버핏 스타일만 켜 둠)
const styles = createStore('gsv.styles', ['buffett']);
export const useEnabledStyles = styles.use;
export function toggleStyle(id) {
  const cur = styles.get();
  styles.set(cur.includes(id) ? cur.filter((s) => s !== id) : [...cur, id]);
}

// 내가 담아 둔 투자 대가 (도감에서 ★): ['buffett', ...]
const favInvestors = createStore('gsv.investors', []);
export const useFavInvestors = favInvestors.use;
export function toggleFavInvestor(id) {
  const cur = favInvestors.get();
  favInvestors.set(cur.includes(id) ? cur.filter((s) => s !== id) : [...cur, id]);
}

// 최근 본 종목: [{ ticker, name, market }] 최신순 최대 8개 (검색창을 눌렀을 때 보여줌)
const recent = createStore('gsv.recent', []);
export const useRecent = recent.use;
export function addRecent(item) {
  const next = [{ ticker: item.ticker, name: item.name, market: item.market }, ...recent.get().filter((r) => r.ticker !== item.ticker)];
  recent.set(next.slice(0, 8));
}
export const clearRecent = () => recent.set([]);

// AI 주식 헬퍼 챗봇 대화: [{ role: 'user'|'assistant', content, stocks?, ai? }] 최근 20개만 브라우저에 저장
const chat = createStore('gsv.chat', []);
export const useChat = chat.use;
export const getChat = chat.get;
export const setChat = (list) => chat.set(list.slice(-20));
export const clearChat = () => chat.set([]);

// 챗봇이 내 모의투자·관심목록을 참고할지 (기본 꺼짐: 켜면 그 정보가 외부 AI 서비스로 전달됨)
const chatUseMine = createStore('gsv.chat.mine', false);
export const useChatMine = chatUseMine.use;
export const setChatMine = (v) => chatUseMine.set(Boolean(v));

// 설정 > 데이터 관리: 이 브라우저에 저장된 것을 한 번에 지우기
export const clearWatchlist = () => watch.set([]);
export const clearAlerts = () => alerts.set([]);
export const clearEdu = () => edu.set([]);
