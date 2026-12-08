import React from 'react';

/** 요약 숫자 띠: 카드 여러 장 대신 한 덩어리로, 칸 사이는 가는 선으로만 나눠요.
 *  items: [{ label, value, sub?, tone? ('text-up-600' 같은 글자 색), subTone?, wide?: true (폰에서 한 줄 전체) }] */
export function StatStrip({ items, label }) {
  const cols = items.length === 3 ? 'md:grid-cols-3' : 'md:grid-cols-4';
  return (
    <dl aria-label={label} className={`grid grid-cols-2 overflow-hidden rounded-xl border border-slate-200 bg-white md:divide-x md:divide-slate-200 ${cols}`}>
      {items.map((it, i) => (
        <div
          key={it.label}
          className={`px-4 py-3.5 ${it.wide ? 'col-span-2 md:col-span-1' : ''} ${i > 0 ? 'border-t border-slate-200 md:border-t-0' : ''} ${i > 0 && !it.wide && i % 2 === 1 ? 'border-r border-slate-200 md:border-r-0' : ''}`}
        >
          <dt className="text-xs text-slate-500">{it.label}</dt>
          <dd className={`mt-0.5 text-xl font-semibold tabular-nums tracking-tight ${it.tone || 'text-slate-900'}`}>{it.value}</dd>
          {it.sub != null && <dd className={`text-xs tabular-nums ${it.subTone || 'text-slate-500'}`}>{it.sub}</dd>}
        </div>
      ))}
    </dl>
  );
}
