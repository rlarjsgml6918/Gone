import React from 'react';

// bullish: 상승 쪽 신호(빨강 계열, 국내 관례) / watch: 반등 여부를 지켜볼 신호(주황 계열)
const TONE = {
  bullish: { cls: 'bg-red-50 text-red-700 border-red-200', mark: '▲' },
  watch: { cls: 'bg-amber-50 text-amber-800 border-amber-200', mark: '◆' },
};

/** 차트 신호 배지 목록. 신호가 없으면 아무것도 그리지 않음 */
export function SignalBadges({ signals, size = 'sm' }) {
  if (!signals?.length) return null;
  const pad = size === 'sm' ? 'px-2 py-0.5 text-[11px]' : 'px-2.5 py-1 text-xs';
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="차트 신호">
      {signals.map((s) => {
        const t = TONE[s.tone] || TONE.watch;
        return (
          <li key={s.key} title={s.desc} className={`inline-flex items-center gap-1 rounded-md border font-semibold ${pad} ${t.cls}`}>
            <span aria-hidden="true" className="text-[9px]">{t.mark}</span>
            {s.label}
          </li>
        );
      })}
    </ul>
  );
}
