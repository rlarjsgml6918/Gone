import { useEffect, useState } from 'react';
import { fetchQuotes } from '../api';
import { scaleInterval, useSettings } from './settings';

const REFRESH_MS = 60 * 1000;

/** 티커 목록의 현재가를 가져오고, 탭이 보일 때 1분마다 갱신 → { quotes: {티커: {price, change_rate, market}}, error, updatedAt } */
export function useQuotes(tickers) {
  const key = [...new Set(tickers)].sort().join(',');
  const { refresh } = useSettings();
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
    const every = scaleInterval(REFRESH_MS, refresh);   // 설정 > 시세 갱신 속도 (끄기면 반복 없음)
    const t = every ? setInterval(() => document.visibilityState === 'visible' && load(), every) : null;
    return () => { ctrl.abort(); if (t) clearInterval(t); };
  }, [key, refresh]);

  return key ? state : { key: '', quotes: {}, error: null, updatedAt: null };
}
