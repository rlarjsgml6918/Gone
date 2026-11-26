import React, { useEffect, useState } from 'react';
import { fetchMarketOverview } from '../api';
import { MarketHeatmap } from './MarketHeatmap';
import { ExchangeRateWidget } from './ExchangeRateWidget';
import { CongressTradesWidget } from './CongressTradesWidget';

const REFRESH_MS = 2 * 60 * 1000; // 2분마다 갱신 (서버 캐시는 4분, 탭이 보일 때만)

/** 메인 화면 대시보드: 증시 섹터 히트맵 + 실시간 환율 */
export function MarketDashboard({ onSelectStock }) {
  const [state, setState] = useState({ data: null, loading: true, error: null });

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
    const timer = setInterval(() => document.visibilityState === 'visible' && load(), REFRESH_MS);
    const onVisible = () => document.visibilityState === 'visible' && load();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      ctrl.abort();
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, []);

  const { data, loading, error } = state;
  return (
    <div className="space-y-4 sm:space-y-6">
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
    {/* 의원 거래는 별도 API라 위 위젯 로딩을 늦추지 않음. 티커를 누르면 종목 상세가 열림 */}
    <CongressTradesWidget onSelectStock={onSelectStock} />
    </div>
  );
}
