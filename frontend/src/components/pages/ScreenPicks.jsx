import React, { useEffect, useState } from 'react';
import { fetchScreenPicks } from '../../api';
import { StarButton } from '../StarButton';
import { StyleBadges, StyleGateNote } from '../StyleGate';
import { useEnabledStyles } from '../../utils/watchlist';
import { RateText } from '../market/LiveRank';
import { EX_LABEL, priceText } from '../../utils/priceBand';

const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`);

function Metric({ label, value }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-slate-500">{label}</dt>
      <dd className="truncate text-sm font-semibold tabular-nums text-slate-900">{value}</dd>
    </div>
  );
}

function PickCard({ pick, rank, market, onSelectStock }) {
  const us = market === 'US';
  return (
    <li className="flex min-w-0 flex-col rounded-xl border border-slate-200 bg-white p-3.5">
      <div className="flex items-start gap-2">
        <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-600 text-[11px] font-bold text-white" aria-hidden="true">{rank}</span>
        <div className="min-w-0 flex-1">
          <button type="button" onClick={() => onSelectStock({ ticker: pick.ticker, name: pick.name })}
                  className="block max-w-full cursor-pointer truncate text-left text-base font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline">
            {pick.name}
          </button>
          <p className="text-xs tabular-nums text-slate-500">
            <span translate="no">{pick.ticker}</span> · {EX_LABEL[pick.exchange] ?? pick.exchange} · 시총 {pick.cap_text}
          </p>
        </div>
        <StarButton item={{ ticker: pick.ticker, name: pick.name, market }} className="-mr-1 -mt-1" />
      </div>

      <p className="mt-2 text-sm tabular-nums">
        <span className="font-bold text-slate-900">{priceText(pick)}</span>
        <RateText rate={pick.change_rate} className="ml-2 text-xs" />
      </p>

      {/* 미국은 표에 ROE·성장률이 없어서 받을 수 있는 숫자로 보여줌 */}
      <dl className="mt-2 grid grid-cols-4 gap-x-2 rounded-lg bg-slate-50 px-2.5 py-2">
        <Metric label="PER" value={pick.per == null ? '—' : `${pick.per.toFixed(1)}배`} />
        {us ? <>
          <Metric label="PBR" value={pick.pbr == null ? '—' : `${pick.pbr.toFixed(2)}배`} />
          <Metric label="배당수익률" value={pick.div_yield == null ? '—' : `${pick.div_yield.toFixed(1)}%`} />
          <Metric label="내년 예상 EPS" value={pct(pick.eps_growth)} />
        </> : <>
          <Metric label="ROE" value={pick.roe == null ? '—' : `${pick.roe.toFixed(1)}%`} />
          <Metric label="매출 성장" value={pct(pick.rev_growth)} />
          <Metric label="순이익 성장" value={pct(pick.ni_growth)} />
        </>}
      </dl>

      <StyleBadges results={pick.style_results} />
      <p className="mt-2 text-sm leading-relaxed text-slate-800">{pick.reason}</p>
      {pick.risk && <p className="mt-1.5 rounded-md bg-amber-50 px-2 py-1 text-xs leading-relaxed text-amber-900"><b>조심할 점 </b>{pick.risk}</p>}
      {pick.flags?.length > 0 && (
        <ul className="mt-1.5 space-y-0.5 text-[11px] leading-snug text-slate-500" aria-label="자동 점검 결과">
          {pick.flags.map((f) => <li key={f}>{f}</li>)}
        </ul>
      )}
    </li>
  );
}

/** 주식 카테고리 위쪽: 지금 보고 있는 조건(규모·한 주 가격·시장)의 상위 후보 중 AI가 고른 5종목 */
export function ScreenPicks({ id, market = 'KR', size, exchange, band, onSelectStock }) {
  const [tries, setTry] = useState(0);   // '다시 시도'를 누를 때마다 올려서 다시 불러옴
  const enabled = useEnabledStyles();
  const key = `${market}|${id}|${size}|${exchange}|${band?.min ?? ''}|${band?.max ?? ''}|${enabled.join(',')}|${tries}`;
  const [state, setState] = useState({ key: null, data: null, error: null });

  useEffect(() => {
    const ctrl = new AbortController();
    // 필터를 연달아 바꿀 때 AI를 매번 부르지 않도록 잠깐 기다림
    const timer = setTimeout(() => {
      fetchScreenPicks(id, { size, exchange, band, styles: enabled, market }, ctrl.signal)
        .then((data) => setState({ key, data, error: null }))
        .catch((e) => e.name !== 'AbortError' && setState({ key, data: null, error: e.message }));
    }, 500);
    return () => { clearTimeout(timer); ctrl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const ready = state.key === key;
  const picks = ready ? state.data?.picks ?? [] : [];

  // 후보가 너무 적으면(서버가 고르지 않음) 자리를 차지하지 않고 감춤
  if (ready && !state.error && picks.length === 0 && !state.data?.style_gate) return null;

  return (
    <section aria-labelledby="sp-title" aria-busy={!ready} className="mt-4 rounded-xl border border-blue-200 bg-blue-50/40 p-3 sm:p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h4 id="sp-title" className="font-bold text-slate-900">{state.data?.style_gate?.passed === 0 ? '전문가 스타일 합격 종목' : state.data?.ai === false ? '조건을 채운 5종목' : 'AI가 고른 5종목'}</h4>
        <p className="text-xs text-slate-500">
          {state.data?.style_gate ? '켜 둔 투자 스타일을 모두 통과한 종목 중에서' : `지금 보는 조건의 상위 후보 ${state.data?.candidates ?? 30}개 중에서 숫자 균형이 좋은 종목을 골랐어요`}
          {state.data?.style_gate && state.data?.ai === false ? ' 숫자 순으로 보여줘요' : ''}
        </p>
      </div>

      {!ready && (
        <div role="status" className="mt-3">
          <p className="text-sm text-slate-600">AI가 후보를 살펴보는 중이에요… 처음에는 20초 정도 걸릴 수 있어요.</p>
          <div className="mt-2 grid gap-3 md:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
            {[0, 1, 2].map((i) => <div key={i} className="h-44 animate-pulse rounded-xl bg-white/70" />)}
          </div>
        </div>
      )}
      {ready && !state.error && state.data?.style_gate && <StyleGateNote gate={state.data.style_gate} emptyLabel="이 카테고리" />}
      {ready && state.error && (
        <div role="alert" className="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">
          <p>{state.error}</p>
          <button type="button" onClick={() => setTry((n) => n + 1)}
                  className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1 font-semibold text-slate-800 hover:bg-slate-50">다시 시도</button>
        </div>
      )}
      {ready && picks.length > 0 && (
        <ul className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {picks.map((p, i) => <PickCard key={p.ticker} pick={p} rank={i + 1} market={market} onSelectStock={onSelectStock} />)}
        </ul>
      )}
      {ready && state.data?.ai_note && <p className="mt-2 text-xs font-semibold text-amber-800">{state.data.ai_note}</p>}
      <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
        AI는 표의 숫자만 보고 골랐고(AI를 못 쓰면 숫자 순으로 보여줘요), 뉴스나 업종은 보지 않았어요. 오를 종목을 맞히는 게 아니라 조건 안에서 숫자가 고르게 좋은 종목을 추리는 거예요.
        &lsquo;자동 점검&rsquo;은 AI가 아니라 숫자로 계산한 주의 표시예요. 투자 판단과 책임은 본인에게 있어요.
      </p>
    </section>
  );
}
