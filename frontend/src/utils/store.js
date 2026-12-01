import { useSyncExternalStore } from 'react';

/** localStorage에 저장되는 작은 공유 저장소. 같은 키를 쓰는 모든 화면이 바로 같이 바뀌고, 다른 탭과도 동기화됨 */
export function createStore(key, initial) {
  const listeners = new Set();
  let raw = null;
  let cache = initial;
  let loaded = false;

  const read = () => {
    let r = null;
    try { r = localStorage.getItem(key); } catch { /* 저장소를 못 쓰는 환경(사생활 보호 모드 등) */ }
    if (loaded && r === raw) return cache;
    loaded = true;
    raw = r;
    try { cache = r ? JSON.parse(r) : initial; } catch { cache = initial; }
    return cache;
  };
  const emit = () => listeners.forEach((l) => l());
  const set = (value) => {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* 저장 실패 시 이번 세션 값으로만 유지 */ }
    raw = null; loaded = false; cache = value; loaded = true;
    try { raw = localStorage.getItem(key); } catch { raw = null; }
    emit();
  };
  const subscribe = (listener) => {
    listeners.add(listener);
    const onStorage = (e) => e.key === key && listener();
    window.addEventListener('storage', onStorage);
    return () => { listeners.delete(listener); window.removeEventListener('storage', onStorage); };
  };
  return { get: read, set, use: () => useSyncExternalStore(subscribe, read) };
}
