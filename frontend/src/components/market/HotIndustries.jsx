import React, { useState } from 'react';
import { fetchGroups } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { RateText } from './LiveRank';

const KINDS = [['industry', '업종'], ['theme', '테마']];

/** 지금 뜨는 산업: 오늘 가장 많이 오른 국내 업종·테마와 그 안의 대표 종목 (1분마다 갱신) */
export function HotIndustries({ onSelectStock }) {
  const [kind, setKind] = useState('industry');
  const { data, loading, error, at } = useLivePoll((signal) => fetchGroups(kind, signal), 60000, [kind]);
  const items = data?.items ?? [];
  const max = Math.max(...items.map((g) => Math.abs(g.change_rate)), 1);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 pb-3">
        <div role="group" aria-label="구분" className="flex gap-1 rounded-lg bg-slate-100 p-1">
          {KINDS.map(([k, l]) => (
            <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}
                    className={`shrink-0 cursor-pointer whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-semibold transition-colors ${kind === k ? 'bg-white text-slate-900 shadow-[0_1px_3px_rgba(25,31,40,0.12)]' : 'text-slate-500 hover:text-slate-900'}`}>{l}</button>
          ))}
        </div>
        <p className="text-sm text-slate-600">오늘 가장 많이 오른 국내 {kind === 'industry' ? '업종' : '테마'} TOP 20</p>
        <p className="ml-auto text-xs text-slate-500 tabular-nums" role="status">{error ? '갱신 지연 중' : at ? `${new Date(at).toLocaleTimeString('ko-KR', { hourCycle: 'h23' })} 기준 · 1분마다 갱신` : '불러오는 중…'}</p>
      </div>

      <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white" aria-busy={loading}>
        {loading && !items.length && [...Array(6)].map((_, i) => <li key={i} className="px-4 py-4" aria-hidden="true"><div className="h-6 animate-pulse rounded bg-slate-100" /></li>)}
        {items.map((g, i) => (
          <li key={g.no} className="grid items-center gap-x-4 gap-y-1.5 px-4 py-3 sm:grid-cols-[2rem_minmax(0,14rem)_minmax(0,1fr)_minmax(0,18rem)]">
            <span className="hidden text-sm tabular-nums text-slate-500 sm:block">{i + 1}</span>
            <div className="min-w-0">
              <p className="truncate font-bold text-slate-900">{g.name}</p>
              <p className="text-xs tabular-nums text-slate-500">
                <span className="text-red-600">▲ {g.rise ?? 0}</span> · <span className="text-blue-600">▼ {g.fall ?? 0}</span> · 총 {g.count}종목
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                <div className={`h-full rounded-full ${g.change_rate >= 0 ? 'bg-red-500' : 'bg-blue-500'}`} style={{ width: `${Math.max(4, (Math.abs(g.change_rate) / max) * 100)}%` }} />
              </div>
              <RateText rate={g.change_rate} className="w-16 text-right text-sm" />
            </div>
            <ul className="flex flex-wrap gap-1.5" aria-label={`${g.name} 대표 종목`}>
              {g.leaders.map((l) => (
                <li key={l.ticker}>
                  <button type="button" onClick={() => onSelectStock({ ticker: l.ticker, name: l.name })}
                          className="cursor-pointer rounded-full border border-slate-200 px-2.5 py-0.5 text-xs font-semibold text-slate-800 hover:border-blue-300 hover:bg-blue-50">
                    {l.name} <RateText rate={l.change_rate} className="text-[11px]" />
                  </button>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      {!loading && !items.length && <p role="alert" className="py-10 text-center text-sm text-slate-600">{error || data?.error || '데이터가 없어요.'}</p>}
      <p className="mt-2 text-xs text-slate-500">네이버 증권의 업종·테마 등락률이에요. 해외 산업은 아직 지원하지 않아요.</p>
    </div>
  );
}
