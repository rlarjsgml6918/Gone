import React from 'react';
import { formatPrice } from '../../utils/format';

export function KeyStats({ stats, market }) {
  const s = stats || {};
  const items = [
    ['시가', formatPrice(s.open, market)],
    ['고가', formatPrice(s.high, market)],
    ['저가', formatPrice(s.low, market)],
    ['전일 종가', formatPrice(s.prev_close, market)],
    ['52주 최고', formatPrice(s.week52_high, market)],
    ['52주 최저', formatPrice(s.week52_low, market)],
    ['시가총액', s.market_cap_text || '—', 'col-span-2'], // 7칸 → 시가총액을 2칸으로 써서 격자를 꽉 채움
  ];
  return (
    <dl className="grid grid-cols-2 sm:grid-cols-4 gap-px bg-slate-200 rounded-xl overflow-hidden border border-slate-200">
      {items.map(([label, value, span = '']) => (
        <div key={label} className={`bg-white px-4 py-3 ${span}`}>
          <dt className="text-xs text-slate-500">{label}</dt>
          <dd className="mt-0.5 font-semibold text-slate-900 tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
