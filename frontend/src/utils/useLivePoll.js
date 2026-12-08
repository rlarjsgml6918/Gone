import { useEffect, useRef, useState } from 'react';
import { scaleInterval, useSettings } from './settings';

/**
 * 일정 간격으로 fetcher를 다시 불러오는 훅 (탭이 보일 때만).
 * 키(deps)가 바뀌면 이전 요청을 취소하고 처음부터 다시 시작.
 * 갱신에 실패해도 이전 데이터는 그대로 두고 error만 알림.
 * keepPrevious: 키가 바뀌어 새로 불러오는 동안에도 이전 데이터를 계속 보여줌 (loading은 true)
 */
export function useLivePoll(fetcher, baseIntervalMs, deps, keepPrevious = false) {
  const { refresh } = useSettings();
  const intervalMs = scaleInterval(baseIntervalMs, refresh);   // 설정 > 시세 갱신 속도에 맞춰 늘리거나 끔
  const key = JSON.stringify(deps);
  const [state, setState] = useState({ key: null, data: null, error: null, at: null });
  const fetchRef = useRef(fetcher);

  useEffect(() => { fetchRef.current = fetcher; });   // 매 렌더 후 최신 fetcher로 교체

  useEffect(() => {
    let ctrl = new AbortController();
    let alive = true;
    const load = () => {
      ctrl.abort();
      ctrl = new AbortController();
      fetchRef.current(ctrl.signal)
        .then((data) => alive && setState({ key, data, error: null, at: Date.now() }))
        .catch((e) => e.name !== 'AbortError' && alive && setState((s) => ({ ...s, key, error: e.message })));
    };
    load();
    const t = intervalMs ? setInterval(() => document.visibilityState === 'visible' && load(), intervalMs) : null;
    const onVisible = () => document.visibilityState === 'visible' && intervalMs && load();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      alive = false;
      ctrl.abort();
      if (t) clearInterval(t);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [key, intervalMs]);

  // 다른 조건(deps)으로 받은 이전 데이터는 보여주지 않음
  const fresh = state.key === key;
  return { data: fresh || keepPrevious ? state.data : null, loading: !fresh, error: fresh ? state.error : null, at: fresh ? state.at : null };
}
