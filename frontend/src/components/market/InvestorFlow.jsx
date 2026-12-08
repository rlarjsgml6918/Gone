import React, { useMemo, useState } from 'react';
import { fetchFlows } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { RateText } from './LiveRank';

const VIEWS = [
  ['foreign-buy', '외국인 순매수', (x) => x.foreign_krw, 'desc', (x) => x.foreign_krw > 0],
  ['foreign-sell', '외국인 순매도', (x) => x.foreign_krw, 'asc', (x) => x.foreign_krw < 0],
  ['organ-buy', '기관 순매수', (x) => x.organ_krw, 'desc', (x) => x.organ_krw > 0],
  ['organ-sell', '기관 순매도', (x) => x.organ_krw, 'asc', (x) => x.organ_krw < 0],
  ['both', '쌍끌이 매수 (3일 연속)', (x) => x.foreign_krw + x.organ_krw, 'desc', (x) => x.both3],
];

const won = (v) => {
  const a = Math.abs(v);
  const s = a >= 1e12 ? `${(a / 1e12).toFixed(1)}조원` : a >= 1e8 ? `${Math.round(a / 1e8).toLocaleString('ko-KR')}억원` : `${Math.round(a / 1e4).toLocaleString('ko-KR')}만원`;
  return `${v < 0 ? '-' : v > 0 ? '+' : ''}${s}`;
};
const tone = (v) => (v > 0 ? 'text-red-600' : v < 0 ? 'text-blue-600' : 'text-slate-600');
const streakText = (n) => (n === 0 ? '—' : n > 0 ? `${n}일 연속 순매수` : `${-n}일 연속 순매도`);
const dateText = (d) => (d ? `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6)}` : '');

/** 외국인·기관 매매 동향: 거래대금 상위 120종목의 직전 거래일 순매수·순매도 금액 */
export function InvestorFlow({ onSelectStock }) {
  const [view, setView] = useState('foreign-buy');
  const { data, loading, error } = useLivePoll((signal) => fetchFlows(signal), 5 * 60000, []);
  const [, label, value, dir, filter] = VIEWS.find((v) => v[0] === view);

  const rows = useMemo(() => {
    const list = (data?.items ?? []).filter(filter).sort((a, b) => (dir === 'desc' ? value(b) - value(a) : value(a) - value(b)));
    return list.slice(0, 30);
  }, [data, filter, value, dir]);

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 pb-3">
        <div role="group" aria-label="수급 보기" className="flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
          {VIEWS.map(([k, l]) => (
            <button key={k} type="button" aria-pressed={view === k} onClick={() => setView(k)}
                    className={`shrink-0 cursor-pointer whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-semibold transition-colors ${view === k ? 'bg-white text-slate-900 shadow-[0_1px_3px_rgba(25,31,40,0.12)]' : 'text-slate-500 hover:text-slate-900'}`}>{l}</button>
          ))}
        </div>
        {data?.date && <p className="ml-auto text-xs text-slate-500">{dateText(data.date)} 확정 · 거래대금 상위 {data.universe}종목 기준</p>}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white" aria-busy={loading}>
        <table className="w-full text-sm sm:min-w-[640px]">
          <caption className="sr-only">{label} 순위</caption>
          <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
            <tr>
              <th scope="col" className="hidden w-14 px-3 py-2.5 text-left font-semibold sm:table-cell">순위</th>
              <th scope="col" className="px-3 py-2.5 text-left font-semibold">종목</th>
              <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold sm:table-cell">현재가</th>
              <th scope="col" className="px-3 py-2.5 text-right font-semibold">등락률</th>
              <th scope="col" className="px-3 py-2.5 text-right font-semibold">외국인</th>
              <th scope="col" className="px-3 py-2.5 text-right font-semibold">기관</th>
              <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold sm:table-cell">연속</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && !rows.length && [...Array(6)].map((_, i) => <tr key={i} aria-hidden="true"><td colSpan={7} className="px-3 py-3"><div className="h-5 animate-pulse rounded bg-slate-100" /></td></tr>)}
            {rows.map((x, i) => (
              <tr key={x.ticker} className="cursor-pointer hover:bg-slate-50" onClick={() => onSelectStock({ ticker: x.ticker, name: x.name })}>
                <td className="hidden px-3 py-2.5 tabular-nums text-slate-600 sm:table-cell">{i + 1}</td>
                <td className="px-3 py-2.5">
                  <button type="button" onClick={(e) => { e.stopPropagation(); onSelectStock({ ticker: x.ticker, name: x.name }); }}
                          className="cursor-pointer text-left font-bold text-slate-900 underline-offset-2 hover:text-blue-700 hover:underline">{x.name}</button>
                </td>
                <td className="hidden px-3 py-2.5 text-right font-semibold tabular-nums text-slate-900 sm:table-cell">{x.price_text}</td>
                <td className="px-3 py-2.5 text-right"><RateText rate={x.change_rate} /></td>
                <td className={`px-3 py-2.5 text-right font-semibold tabular-nums ${tone(x.foreign_krw)}`}>{won(x.foreign_krw)}</td>
                <td className={`px-3 py-2.5 text-right font-semibold tabular-nums ${tone(x.organ_krw)}`}>{won(x.organ_krw)}</td>
                <td className="hidden px-3 py-2.5 text-right text-xs text-slate-600 sm:table-cell">
                  {view.startsWith('organ') ? streakText(x.organ_streak) : streakText(x.foreign_streak)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!loading && !rows.length && <p role="alert" className="py-10 text-center text-sm text-slate-600">{error || data?.error || '조건에 맞는 종목이 없어요.'}</p>}
      </div>
      <p className="mt-2 text-xs text-slate-500">순매수 금액은 순매수 수량 × 그날 종가로 계산한 값이에요. 장중 실시간 수급은 제공하지 않고, 직전 거래일 확정치예요.</p>
    </div>
  );
}
