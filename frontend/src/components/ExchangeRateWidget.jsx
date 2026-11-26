import React from 'react';
import { changeTone } from '../utils/format';

const num2 = new Intl.NumberFormat('ko-KR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmt = (v) => (v == null ? '—' : num2.format(v));
const signed = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${num2.format(v)}`);

// 상승 빨강 / 하락 파랑 (국내 관례). 0 부근은 회색
const LINE = { up: 'bg-red-500', down: 'bg-blue-600', flat: 'bg-slate-300', neutral: 'bg-slate-200' };
const TEXT = { up: 'text-red-600', down: 'text-blue-700', flat: 'text-slate-600', neutral: 'text-slate-500' };

export function ExchangeRateWidget({ rates, loading, stale, updatedAt }) {
  const items = rates?.length ? rates : loading ? Array.from({ length: 6 }, (_, i) => ({ key: `s${i}` })) : [];

  return (
    <section aria-labelledby="fx-title" className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 min-w-0">
      <div className="flex items-baseline justify-between gap-3 mb-3">
        <h3 id="fx-title" className="text-lg font-bold text-slate-900">실시간 환율</h3>
        <p className="text-xs text-slate-500 tabular-nums">
          {stale ? <span className="text-amber-700">갱신 지연 중</span> : updatedAt ? `${updatedAt.slice(11, 16)} 기준` : ''}
        </p>
      </div>

      {!loading && items.length === 0 ? (
        <p role="alert" className="py-8 text-center text-sm text-slate-600">환율 정보를 불러오지 못했어요. 잠시 후 새로고침해 주세요.</p>
      ) : (
        <ul className="grid grid-cols-2 sm:grid-cols-3 gap-px overflow-hidden rounded-xl border border-slate-200 bg-slate-200">
          {items.map((r) => {
            const tone = changeTone(r.change_rate);
            const skeleton = r.price === undefined;
            return (
              <li key={r.key} className="relative bg-white py-3 pl-4 pr-3 min-w-0">
                <span className={`absolute left-0 top-3 bottom-3 w-1 rounded-r ${LINE[tone]}`} aria-hidden="true" />
                {skeleton ? (
                  <div className="space-y-2" aria-hidden="true">
                    <div className="h-3 w-16 rounded bg-slate-100 animate-pulse" />
                    <div className="h-6 w-24 rounded bg-slate-100 animate-pulse" />
                    <div className="h-3 w-20 rounded bg-slate-100 animate-pulse" />
                  </div>
                ) : (
                  <>
                    <p className="text-xs font-medium text-slate-600 truncate">
                      {r.name}
                      {r.unit === '100엔' && <span className="ml-1 text-slate-500">(100엔)</span>}
                    </p>
                    <p className="mt-0.5 text-xl font-bold text-slate-900 tabular-nums truncate">{fmt(r.price)}</p>
                    <p className={`text-xs font-semibold tabular-nums ${TEXT[tone]}`}>
                      {r.change == null ? '—' : (
                        <>
                          <span className="sr-only">{tone === 'up' ? '상승 ' : tone === 'down' ? '하락 ' : '보합 '}</span>
                          {signed(r.change)} ({signed(r.change_rate)}%)
                        </>
                      )}
                    </p>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
