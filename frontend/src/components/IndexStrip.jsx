import React from 'react';
import { fetchMarketIndices } from '../api';
import { useLivePoll } from '../utils/useLivePoll';

const REFRESH_MS = 60 * 1000;

const fmt = (key, v) => (key === 'USD' ? v.toLocaleString('ko-KR', { maximumFractionDigits: 1 }) : v.toLocaleString('ko-KR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

function IndexCard({ it }) {
  const has = it.price != null;
  const up = it.change_rate > 0;
  const down = it.change_rate < 0;
  const color = up ? 'text-up-600' : down ? 'text-down-600' : 'text-slate-600';
  const sign = up ? '+' : '';
  return (
    <li className="min-w-0 rounded-lg border border-slate-200 bg-white px-3 py-2">
      <p className="text-xs text-slate-500">{it.name}</p>
      {has ? (
        <p className="flex flex-wrap items-baseline gap-x-1.5 tabular-nums">
          <span className="text-base font-bold text-slate-900">{fmt(it.key, it.price)}</span>
          <span className={`whitespace-nowrap text-xs font-semibold ${color}`}>{sign}{it.change_rate.toFixed(2)}%</span>
        </p>
      ) : (
        <p className="text-sm text-slate-500">불러오지 못했어요</p>
      )}
    </li>
  );
}

/** 시장 홈 맨 위 한 줄 카드: 코스피 · 코스닥 · 나스닥 · 원/달러 */
export function IndexStrip() {
  const { data } = useLivePoll(fetchMarketIndices, REFRESH_MS, []);
  const items = data?.items;
  return (
    <section aria-label="주요 지수와 환율">
      {items ? (
        <ul className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
          {items.map((it) => <IndexCard key={it.key} it={it} />)}
        </ul>
      ) : (
        <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4" aria-hidden="true">
          {[0, 1, 2, 3].map((i) => <div key={i} className="h-[3.25rem] animate-pulse rounded-lg bg-slate-100" />)}
        </div>
      )}
    </section>
  );
}
