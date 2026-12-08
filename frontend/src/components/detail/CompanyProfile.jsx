import React, { useEffect, useState } from 'react';
import { fetchStockProfile } from '../../api';

/** 종목 상세 맨 위: '이 회사는 무슨 회사인가요?' 간단 소개 (첫 문장은 늘 보이고, 나머지는 '더 보기') */
export function CompanyProfile({ ticker }) {
  const [state, setState] = useState({ ticker: null, data: null, error: null });
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!ticker) return undefined;
    const ctrl = new AbortController();
    fetchStockProfile(ticker, ctrl.signal)
      .then((data) => setState({ ticker, data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ ticker, data: null, error: e.message }));
    return () => ctrl.abort();
  }, [ticker]);

  const ready = state.ticker === ticker;
  const sentences = ready ? state.data?.sentences ?? [] : [];

  if (ready && sentences.length === 0) return null;   // 소개를 못 찾았으면 자리를 차지하지 않음

  return (
    <section aria-labelledby="cp-title" aria-busy={!ready} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <h3 id="cp-title" className="text-sm font-bold text-slate-500">이 회사는 무슨 회사인가요?</h3>
      {!ready ? (
        <div className="mt-2 space-y-2" aria-hidden="true">
          <div className="h-4 w-11/12 animate-pulse rounded bg-slate-100" />
          <div className="h-4 w-3/4 animate-pulse rounded bg-slate-100" />
        </div>
      ) : (
        <>
          <p className="mt-1.5 text-[15px] font-medium leading-relaxed text-slate-900">{sentences[0]}</p>
          {sentences.length > 1 && (
            <>
              {open && (
                <ul className="mt-1.5 space-y-1 text-sm leading-relaxed text-slate-700">
                  {sentences.slice(1).map((s) => <li key={s}>{s}</li>)}
                </ul>
              )}
              <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open}
                      className="mt-1.5 cursor-pointer text-sm font-semibold text-violet-300 hover:underline">
                {open ? '접기' : '더 보기'}
              </button>
            </>
          )}
          <p className="mt-2 text-[11px] text-slate-500">
            {state.data?.source}{state.data?.language === 'en' && ' · 한국어 소개가 없어 영어 원문을 보여줘요'} 기준의 짧은 소개예요.
          </p>
        </>
      )}
    </section>
  );
}
