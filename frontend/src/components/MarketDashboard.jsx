import React, { useEffect, useState } from 'react';
import { fetchMarketOverview } from '../api';
import { scaleInterval, useSettings } from '../utils/settings';
import { MarketHeatmap } from './MarketHeatmap';
import { ExchangeRateWidget } from './ExchangeRateWidget';

const REFRESH_MS = 2 * 60 * 1000; // 2분마다 갱신 (서버 캐시는 4분, 탭이 보일 때만)

/** 메인 화면 대시보드: 증시 섹터 히트맵 + 실시간 환율 */
export function MarketDashboard() {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const { refresh } = useSettings();

  useEffect(() => {
    let ctrl = new AbortController();
    const load = () => {
      ctrl.abort();
      ctrl = new AbortController();
      fetchMarketOverview(ctrl.signal)
        .then((data) => setState({ data, loading: false, error: null }))
        .catch((e) => {
          if (e.name === 'AbortError') return;
          // 갱신에 실패해도 이전 데이터는 계속 보여줌
          setState((s) => ({ ...s, loading: false, error: '시장 데이터를 불러오지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.' }));
        });
    };
    load();
    const every = scaleInterval(REFRESH_MS, refresh);   // 설정 > 시세 갱신 속도 (끄기면 반복 없음)
    const timer = every ? setInterval(() => document.visibilityState === 'visible' && load(), every) : null;
    const onVisible = () => document.visibilityState === 'visible' && load();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      ctrl.abort();
      if (timer) clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [refresh]);

  const { data, loading, error } = state;
  return (
    <div data-adv className="space-y-4 sm:space-y-6">
    <section aria-label="시장 현황" className="grid gap-4 sm:gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] items-start">
      <MarketHeatmap
        heatmap={data?.market_heatmap}
        loading={loading}
        error={error}
        stale={data?.stale?.domestic || data?.stale?.us}
      />
      <ExchangeRateWidget
        rates={data?.exchange_rates}
        loading={loading}
        stale={data?.stale?.exchange_rates}
        updatedAt={data?.updated_at?.exchange_rates}
      />
    </section>
    </div>
  );
}
