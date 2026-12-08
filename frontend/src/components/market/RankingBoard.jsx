import React, { useRef, useState } from 'react';
import { HotIndustries } from './HotIndustries';
import { InvestorFlow } from './InvestorFlow';
import { LiveRank } from './LiveRank';
import { PriceBandFilter } from '../PriceBandFilter';
import { TodayPicks } from '../TodayPicks';

const TABS = [
  ['live', '실시간 차트'],
  ['hot', '지금 뜨는 산업'],
  ['flow', '외국인·기관 매매 동향'],
  ['ai', 'AI 추천주'],
];

/** 시장 화면의 본문: 실시간 차트 · 지금 뜨는 산업 · 외국인·기관 매매 동향 · AI 추천주 */
export function RankingBoard({ active = true, onSelectStock, priceBand, onPriceBand }) {
  const [tab, setTab] = useState('live');
  const refs = useRef({});

  // 좌우 화살표로 탭 이동 (탭 목록의 표준 키보드 동작)
  const onKey = (e, i) => {
    const next = e.key === 'ArrowRight' ? (i + 1) % TABS.length : e.key === 'ArrowLeft' ? (i - 1 + TABS.length) % TABS.length : null;
    if (next == null) return;
    e.preventDefault();
    setTab(TABS[next][0]);
    refs.current[TABS[next][0]]?.focus();
  };

  return (
    <section aria-label="시장 순위" className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div role="tablist" aria-label="시장 보기" className="mb-4 flex gap-1 overflow-x-auto overflow-y-hidden border-b border-slate-200 [scrollbar-width:none]">
        {TABS.map(([id, label], i) => (
          <button
            key={id}
            ref={(el) => { refs.current[id] = el; }}
            id={`rb-tab-${id}`}
            data-adv={id === 'live' ? undefined : ''}
            role="tab"
            type="button"
            aria-selected={tab === id}
            aria-controls={`rb-panel-${id}`}
            tabIndex={tab === id ? 0 : -1}
            onClick={() => setTab(id)}
            onKeyDown={(e) => onKey(e, i)}
            className={`-mb-px shrink-0 cursor-pointer whitespace-nowrap border-b-2 px-3 py-2.5 text-base sm:px-4 font-bold transition-colors ${
              tab === id ? 'border-slate-900 text-slate-900' : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* 실시간·산업·수급은 보고 있는 탭만 불러오고(요청 낭비 방지), AI 추천은 계산이 오래 걸려 숨기기만 함 */}
      <div role="tabpanel" id="rb-panel-live" aria-labelledby="rb-tab-live" hidden={tab !== 'live'}>
        {active && tab === 'live' && <LiveRank onSelectStock={onSelectStock} />}
      </div>
      <div role="tabpanel" id="rb-panel-hot" aria-labelledby="rb-tab-hot" hidden={tab !== 'hot'}>
        {active && tab === 'hot' && <HotIndustries onSelectStock={onSelectStock} />}
      </div>
      <div role="tabpanel" id="rb-panel-flow" aria-labelledby="rb-tab-flow" hidden={tab !== 'flow'}>
        {active && tab === 'flow' && <InvestorFlow onSelectStock={onSelectStock} />}
      </div>
      <div role="tabpanel" id="rb-panel-ai" aria-labelledby="rb-tab-ai" hidden={tab !== 'ai'} className="space-y-4">
        <PriceBandFilter value={priceBand} onChange={onPriceBand} />
        <TodayPicks onSelectStock={onSelectStock} priceBand={priceBand} />
      </div>
    </section>
  );
}
