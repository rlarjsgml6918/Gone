import React, { useState } from 'react';
import { fetchStyleEvaluation } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { useEnabledStyles } from '../../utils/watchlist';
import { StyleRow } from '../StyleAdvice';

const CHIP = {
  fit: 'border-emerald-300 bg-emerald-50 text-emerald-800',
  partial: 'border-amber-300 bg-amber-50 text-amber-900',
  no: 'border-slate-300 bg-slate-100 text-slate-700',
  lack: 'border-slate-200 bg-white text-slate-500',
};
// '워런 버핏 스타일' → '워런 버핏', '조엘 그린블랫 스타일 (마법공식)' → '조엘 그린블랫'
const shortName = (n) => n.replace(/\s*스타일.*$/, '');

/** 종목 상세 맨 위의 한 줄: 켜 둔 투자 스타일마다 '이름 · 판정' 칩만 보여주고, 누르면 이유(기준별 결과)가 펼쳐져요 */
export function StockStyleCheck({ ticker }) {
  const enabled = useEnabledStyles();
  const active = !!ticker && enabled.length > 0;
  const { data, loading } = useLivePoll(
    (signal) => (active ? fetchStyleEvaluation([ticker], enabled, signal) : Promise.resolve(null)),
    0, [ticker, enabled.join(',')],
  );
  const [openId, setOpenId] = useState(null);
  if (!active) return null;
  const it = data?.items?.[0];
  const styles = it && !it.error ? it.styles : [];
  const opened = styles.find((s) => s.id === openId);

  return (
    <section data-adv aria-label="투자 스타일 점검" aria-busy={loading}>
      {loading ? (
        <div className="h-8 w-2/3 animate-pulse rounded-full bg-slate-100" aria-hidden="true" />
      ) : styles.length > 0 && (
        <>
          <div className="-mx-4 flex items-center gap-2 overflow-x-auto px-4 pb-0.5 [scrollbar-width:none] sm:mx-0 sm:px-0">
            <span className="shrink-0 text-xs text-slate-500">스타일 점검</span>
            {styles.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-expanded={openId === s.id}
                aria-controls="style-reason"
                onClick={() => setOpenId(openId === s.id ? null : s.id)}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold ${CHIP[s.verdict] || CHIP.lack} ${openId === s.id ? 'ring-2 ring-blue-400' : ''}`}
              >
                {shortName(s.name)} · {s.label}
              </button>
            ))}
          </div>
          {opened && (
            <div id="style-reason" className="mt-2">
              <ul><StyleRow s={opened} /></ul>
              <p className="mt-1.5 text-xs text-slate-500">실제 투자자의 판단이 아니라 공개된 원칙을 숫자 기준으로 옮긴 참고 자료예요. 사고팔라는 권유가 아니에요.</p>
            </div>
          )}
        </>
      )}
    </section>
  );
}
