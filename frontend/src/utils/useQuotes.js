import { useEffect, useState } from 'react';
import { fetchQuotes } from '../api';

const REFRESH_MS = 60 * 1000;

/** 티커 목록의 현재가를 가져오고, 탭이 보일 때 1분마다 갱신 → { quotes: {티커: {price, change_rate, market}}, error, updatedAt } */
export function useQuotes(tickers) {
  const key = [...new Set(tickers)].sort().join(',');
  const [state, setState] = useState({ key: '', quotes: {}, error: null, updatedAt: null });

  useEffect(() => {
    if (!key) return undefined;
    let ctrl = new AbortController();
    const load = () => {
      ctrl.abort();
      ctrl = new AbortController();
      fetchQuotes(key, ctrl.signal)
        .then((d) => setState({ key, quotes: d.quotes || {}, error: null, updatedAt: Date.now() }))
        .catch((e) => e.name !== 'AbortError' && setState((s) => ({ ...s, key, error: '시세를 불러오지 못했어요.' })));
    };
    load();
    const t = setInterval(() => document.visibilityState === 'visible' && load(), REFRESH_MS);
    return () => { ctrl.abort(); clearInterval(t); };
  }, [key]);

  return key ? state : { key: '', quotes: {}, error: null, updatedAt: null };
}
