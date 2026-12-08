import { useSyncExternalStore } from 'react';

// Tailwind의 sm(640px) 미만을 '폰 화면'으로 봄. 화면 크기가 바뀌면(가로 돌리기 등) 바로 따라감
const QUERY = '(max-width: 639px)';

const subscribe = (cb) => {
  const mq = window.matchMedia(QUERY);
  mq.addEventListener('change', cb);
  return () => mq.removeEventListener('change', cb);
};

export function useIsMobile() {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => false);
}
