import React from 'react';
import { fetchStyleEvaluation } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { useEnabledStyles } from '../../utils/watchlist';
import { StyleRow } from '../StyleAdvice';

/** 종목 상세: 켜 둔 투자 스타일(전문가 방식)로 이 종목을 점검한 결과. 어느 화면에서 종목을 눌러도 똑같이 보여요 */
export function StockStyleCheck({ ticker }) {
  const enabled = useEnabledStyles();
  const active = !!ticker && enabled.length > 0;
  const { data, loading, error } = useLivePoll(
    (signal) => (active ? fetchStyleEvaluation([ticker], enabled, signal) : Promise.resolve(null)),
    0, [ticker, enabled.join(',')],
  );
  if (!ticker) return null;
  const it = data?.items?.[0];

  return (
    <section data-adv aria-labelledby="ssc-title" aria-busy={loading} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <h3 id="ssc-title" className="text-sm font-bold text-slate-500">투자 스타일로 점검해 보면?</h3>
      {enabled.length === 0 ? (
        <p className="mt-1.5 text-sm text-slate-600">켜져 있는 투자 스타일이 없어요. 더보기 → 투자 스타일 헬퍼에서 하나 이상 켜 보세요.</p>
      ) : loading ? (
        <div className="mt-2 h-24 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />
      ) : error ? (
        <p role="alert" className="mt-1.5 text-sm text-slate-600">{error}</p>
      ) : !it ? null : it.error ? (
        <p className="mt-1.5 text-sm text-slate-600">{it.error}</p>
      ) : (
        <>
          <ul className="mt-2 space-y-2">{it.styles.map((s) => <StyleRow key={s.id} s={s} />)}</ul>
          <p className="mt-2 text-xs text-slate-500">
            실제 투자자의 판단이 아니라 공개된 원칙을 숫자 기준으로 옮긴 참고 자료예요. 사고팔라는 권유가 아니에요.
          </p>
        </>
      )}
    </section>
  );
}
