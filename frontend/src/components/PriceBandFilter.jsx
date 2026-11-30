import React, { useState } from 'react';
import { PRICE_BANDS } from '../utils/priceBand';

const manwon = (v) => (v == null ? '' : `${v / 10000}`);

/** 추천 종목 가격대(1주 가격) 선택 */
export function PriceBandFilter({ value, onChange }) {
  const [custom, setCustom] = useState({ open: value?.key === 'custom', min: manwon(value?.min), max: manwon(value?.max) });

  const applyCustom = (e) => {
    e.preventDefault();
    const min = custom.min === '' ? null : Math.round(Number(custom.min) * 10000);
    const max = custom.max === '' ? null : Math.round(Number(custom.max) * 10000);
    if ((min != null && Number.isNaN(min)) || (max != null && Number.isNaN(max))) return;
    const [lo, hi] = min != null && max != null && min > max ? [max, min] : [min, max];
    onChange({ key: 'custom', label: `${lo == null ? '' : `${lo / 10000}만원`}~${hi == null ? '' : `${hi / 10000}만원`}`, min: lo, max: hi });
  };

  const chip = (active) =>
    `shrink-0 rounded-full border px-3 py-1 text-sm font-semibold transition-colors cursor-pointer ${
      active ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
    }`;

  return (
    <div className="max-w-2xl mx-auto -mt-6 mb-8">
      <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="추천 종목 가격대 (1주 가격)">
        <span className="mr-1 text-xs font-semibold text-slate-500">💰 가격대</span>
        {PRICE_BANDS.map((b) => (
          <button key={b.key} type="button" aria-pressed={value?.key === b.key}
                  onClick={() => { setCustom((c) => ({ ...c, open: false })); onChange(b); }} className={chip(value?.key === b.key)}>
            {b.label}
          </button>
        ))}
        <button type="button" aria-pressed={value?.key === 'custom'} aria-expanded={custom.open}
                onClick={() => setCustom((c) => ({ ...c, open: !c.open }))} className={chip(value?.key === 'custom')}>
          {value?.key === 'custom' ? value.label : '직접 입력'}
        </button>
      </div>

      {custom.open && (
        <form onSubmit={applyCustom} className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <label className="flex items-center gap-1">
            <span className="sr-only">최소 가격(만원)</span>
            <input type="number" inputMode="decimal" min="0" step="any" value={custom.min} placeholder="최소"
                   onChange={(e) => setCustom((c) => ({ ...c, min: e.target.value }))}
                   className="w-24 rounded-lg border border-slate-300 px-2 py-1 tabular-nums" />
            <span className="text-slate-600">만원</span>
          </label>
          <span aria-hidden="true">~</span>
          <label className="flex items-center gap-1">
            <span className="sr-only">최대 가격(만원)</span>
            <input type="number" inputMode="decimal" min="0" step="any" value={custom.max} placeholder="최대"
                   onChange={(e) => setCustom((c) => ({ ...c, max: e.target.value }))}
                   className="w-24 rounded-lg border border-slate-300 px-2 py-1 tabular-nums" />
            <span className="text-slate-600">만원</span>
          </label>
          <button type="submit" className="rounded-lg bg-blue-600 px-3 py-1 font-semibold text-white hover:bg-blue-700 cursor-pointer">적용</button>
          <span className="text-xs text-slate-500">한쪽만 비워 두면 '이상'·'이하'로 적용돼요</span>
        </form>
      )}
      <p className="mt-1.5 text-[11px] text-slate-500">1주 가격 기준이에요. 미국 주식은 원·달러 환율로 바꿔서 비교해요.</p>
    </div>
  );
}
