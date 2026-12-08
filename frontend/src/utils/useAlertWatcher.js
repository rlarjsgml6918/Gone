import { useEffect } from 'react';
import { fetchQuotes } from '../api';
import { getAlerts, setAlerts } from './watchlist';
import { useSettings } from './settings';

const CHECK_MS = 60 * 1000;

/** 가격 알림 감시: 앱이 열려 있고 탭이 보일 때 1분마다 현재가를 확인해 조건이 맞으면 알림을 '발생'으로 바꿈.
 *  브라우저 알림 권한이 있으면 바탕화면 알림도 띄움. (브라우저를 닫아 두면 확인하지 못함) */
export function useAlertWatcher() {
  const { alertsOn } = useSettings();   // 설정 > 알림 > 가격 알림 확인
  useEffect(() => {
    if (!alertsOn) return undefined;
    let stopped = false;
    const check = async () => {
      const pending = getAlerts().filter((a) => !a.triggeredAt);
      if (!pending.length || document.visibilityState !== 'visible') return;
      try {
        const { quotes } = await fetchQuotes([...new Set(pending.map((a) => a.ticker))].join(','));
        if (stopped) return;
        const hits = [];
        const next = getAlerts().map((a) => {
          if (a.triggeredAt) return a;
          const p = quotes?.[a.ticker]?.price;
          if (p == null) return a;
          if ((a.dir === 'above' && p >= a.price) || (a.dir === 'below' && p <= a.price)) {
            hits.push({ a, p });
            return { ...a, triggeredAt: Date.now(), triggeredPrice: p, seen: false };
          }
          return a;
        });
        if (hits.length) {
          setAlerts(next);
          if ('Notification' in window && Notification.permission === 'granted') {
            hits.forEach(({ a, p }) => {
              const price = a.market === 'US' ? `$${p.toLocaleString()}` : `${Math.round(p).toLocaleString()}원`;
              new Notification(`${a.name} 알림`, { body: `${a.dir === 'above' ? '이상' : '이하'} 조건에 도달했어요. 현재 ${price}` });
            });
          }
        }
      } catch {
        /* 다음 주기에 다시 확인 */
      }
    };
    check();
    const t = setInterval(check, CHECK_MS);
    const onVisible = () => document.visibilityState === 'visible' && check();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      stopped = true;
      clearInterval(t);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [alertsOn]);
}
