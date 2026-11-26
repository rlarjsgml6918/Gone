import React from 'react';
import { changeTone, formatChange, TONE_BADGE } from '../../utils/format';
import { SkeletonBlock } from './Skeleton';

export function RelatedStocks({ related, loading, onSelect }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4">
      <h3 className="font-bold text-slate-900 mb-3">관련 종목</h3>

      {loading && (
        <div className="space-y-2">
          {[0, 1, 2, 3].map((i) => <SkeletonBlock key={i} className="h-16" />)}
        </div>
      )}

      {!loading && (!related || related.length === 0) && (
        <p className="text-sm text-slate-500 py-6 text-center">관련 종목을 찾지 못했습니다.</p>
      )}

      {!loading && related?.length > 0 && (
        <ul className="space-y-2">
          {related.map((r) => {
            const tone = changeTone(r.change_rate);
            return (
              <li key={r.ticker}>
                <button
                  type="button"
                  onClick={() => onSelect({ ticker: r.ticker, name: r.display_name })}
                  className="w-full text-left rounded-xl border border-slate-100 px-3 py-2.5 hover:bg-slate-50 hover:border-slate-200 transition-colors cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-900 truncate">{r.display_name}</div>
                      <div className="text-xs text-slate-500 truncate">
                        {r.ticker}{r.reason ? ` · ${r.reason}` : ''}
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="text-sm font-semibold text-slate-900 tabular-nums">{r.price_text}</div>
                      <span className={`inline-block mt-0.5 px-2 py-0.5 rounded-md border text-xs font-semibold ${TONE_BADGE[tone]}`}>
                        {formatChange(r.change_rate)}
                      </span>
                    </div>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
