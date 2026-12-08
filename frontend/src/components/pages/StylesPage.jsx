import React, { useEffect, useState } from 'react';
import { fetchStyles } from '../../api';
import { toggleStyle, useEnabledStyles } from '../../utils/watchlist';
import { PageHeader } from './PageHeader';
import { InvestorGuide } from './InvestorGuide';

function Switch({ checked, onChange, label }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={onChange}
      className={`relative inline-flex h-7 w-12 shrink-0 cursor-pointer items-center rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${checked ? 'bg-blue-600' : 'bg-slate-300'}`}
    >
      <span className={`inline-block h-5 w-5 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-6' : 'translate-x-1'}`} aria-hidden="true" />
    </button>
  );
}

/** 더보기 ▸ 투자 대가 헬퍼: 유명 투자자들의 공개된 원칙을 숫자 기준으로 옮긴 규칙을 켜고 끄는 화면 */
export function StylesPage({ onGoWatchlist }) {
  const [state, setState] = useState({ styles: null, error: null });
  const enabled = useEnabledStyles();
  const [tab, setTab] = useState('guide');

  useEffect(() => {
    const ctrl = new AbortController();
    fetchStyles(ctrl.signal)
      .then((d) => setState({ styles: d.styles, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ styles: null, error: e.message }));
    return () => ctrl.abort();
  }, []);

  return (
    <section aria-labelledby="sty-title" className="max-w-4xl">
      <PageHeader title={<span id="sty-title">투자 대가 헬퍼</span>}
                  desc="세계적으로 유명한 투자자들의 방식을 살펴보고, 마음에 드는 분은 담아 두거나 점검 규칙으로 켜 보세요." />

      <div role="tablist" aria-label="보기 방식" className="mb-1 flex gap-1 rounded-xl bg-slate-100 p-1 sm:w-fit">
        {[['guide', '대가 도감'], ['rules', '점검 규칙 켜고 끄기']].map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                  className={`flex-1 cursor-pointer whitespace-nowrap rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${tab === id ? 'bg-slate-300 text-slate-900' : 'text-slate-600 hover:text-slate-900'}`}>{label}</button>
        ))}
      </div>

      {tab === 'guide' && <InvestorGuide />}
      {tab === 'rules' && <>

      <div role="note" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900">
        <p className="font-bold">이렇게 이해해 주세요</p>
        <ul className="mt-1.5 list-disc space-y-1 pl-5">
          <li>실제 투자자의 말이나 판단이 아니에요. 널리 알려진 투자 원칙의 <b>핵심 아이디어를 숫자로 확인할 수 있는 기준</b>으로 단순화한 연습용 규칙이에요.</li>
          <li>책이나 영상의 내용을 그대로 옮기지 않았고, 사업을 이해하는지·경영진이 믿을 만한지 같은 <b>정성적인 판단은 빠져 있어요.</b></li>
          <li>AI의 의견이 아니라 <b>정해진 규칙으로 계산</b>해요. 기준마다 통과·미달이 그대로 보여요.</li>
          <li>오른다·내린다를 맞히거나 사고팔라고 권하는 게 아니에요. 투자 판단과 책임은 본인에게 있어요.</li>
        </ul>
      </div>

      {state.error && <p role="alert" className="mt-4 text-sm text-slate-600">{state.error}</p>}
      {!state.styles && !state.error && <div className="mt-4 space-y-3" aria-hidden="true">{[0, 1, 2].map((i) => <div key={i} className="h-40 animate-pulse rounded-xl bg-slate-100" />)}</div>}

      <ul className="mt-4 space-y-3">
        {(state.styles ?? []).map((s) => {
          const on = enabled.includes(s.id);
          return (
            <li key={s.id} className={`rounded-xl border p-4 sm:p-5 transition-colors ${on ? 'border-blue-300 bg-blue-50/40' : 'border-slate-200 bg-white'}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="text-lg font-bold text-slate-900">{s.name}</h3>
                  <p className="text-sm font-semibold text-violet-300">{s.tagline}</p>
                </div>
                <Switch checked={on} onChange={() => toggleStyle(s.id)} label={`${s.name} ${on ? '끄기' : '켜기'}`} />
              </div>
              <p className="mt-2 text-sm leading-relaxed text-slate-700">{s.philosophy}</p>
              <details className="mt-2">
                <summary className="cursor-pointer text-sm font-semibold text-slate-700 hover:text-violet-300">이 스타일이 보는 기준 {s.criteria.length}가지</summary>
                <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-sm text-slate-700">{s.criteria.map((c) => <li key={c}>{c}</li>)}</ul>
              </details>
              <p className="mt-2 text-xs text-slate-500">참고한 아이디어: {s.reference}</p>
            </li>
          );
        })}
      </ul>

      <p className="mt-5 text-sm text-slate-700" role="status">
        지금 <b className="text-slate-900">{enabled.length}개</b> 켜져 있어요. 켜 둔 스타일은 <b>내 관심목록</b>의 &lsquo;지금 어떻게 할까?&rsquo;에 반영돼요.
        <button type="button" onClick={onGoWatchlist} className="ml-2 cursor-pointer font-semibold text-violet-300 underline underline-offset-2">내 관심목록 보러 가기</button>
      </p>
      </>}
    </section>
  );
}
