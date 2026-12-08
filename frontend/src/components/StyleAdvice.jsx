import React from 'react';
import { fetchStyleEvaluation } from '../api';
import { formatChange, formatPrice, changeTone, HOLDING_LABEL, TONE_TEXT } from '../utils/format';
import { useLivePoll } from '../utils/useLivePoll';
import { useEnabledStyles } from '../utils/watchlist';

const VERDICT_CLS = {
  fit: 'border-emerald-300 bg-emerald-50 text-emerald-800',
  partial: 'border-amber-300 bg-amber-50 text-amber-900',
  no: 'border-slate-300 bg-slate-100 text-slate-700',
  lack: 'border-slate-200 bg-white text-slate-500',
};
const MARK = { true: ['✓', 'text-emerald-600', '통과'], false: ['✗', 'text-red-600', '미달'], null: ['·', 'text-slate-400', '정보 없음'] };

// 이미 가진 종목을 볼 때는 '사볼까?'가 아니라 '이 스타일로 보면 좋은 종목인가?'로 표현함
const HOLDING_ACTION = {
  fit: '이 스타일의 기준을 대부분 채웠어요. 이 스타일로 보면 좋은 종목이에요.',
  partial: '일부 기준이 아쉬워요. 이 스타일로 보면 보통이에요. 아쉬운 기준이 좋아지는지 지켜보세요.',
  no: '이 스타일로 보면 좋지 않은 종목이에요. 기준에서 많이 벗어나 있어요.',
  lack: '필요한 재무 정보가 부족해서 이 스타일로는 판단하지 않았어요.',
};

export function StyleRow({ s, holding = false }) {
  return (
    <li className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="text-sm font-bold text-slate-900">{s.name}</span>
        <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${VERDICT_CLS[s.verdict]}`}>{holding ? HOLDING_LABEL[s.verdict] : s.label}</span>
        <span className="text-xs tabular-nums text-slate-500">기준 {s.counted}개 중 {s.passed}개 통과</span>
      </div>
      <p className="mt-1.5 text-sm leading-relaxed text-slate-800">{holding ? HOLDING_ACTION[s.verdict] : s.action}</p>
      <details className="mt-1.5">
        <summary className="cursor-pointer text-xs font-semibold text-slate-600 hover:text-violet-300">기준별 결과 보기</summary>
        <ul className="mt-1 space-y-0.5 text-sm">
          {s.checks.map((c) => {
            const [icon, cls, word] = MARK[String(c.ok)];
            return (
              <li key={c.id} className="flex items-baseline gap-2">
                <span className={`w-4 shrink-0 text-center font-bold ${cls}`} aria-hidden="true">{icon}</span>
                <span className="sr-only">{word}: </span>
                <span className="min-w-0 flex-1 text-slate-700">{c.label}</span>
                <span className="shrink-0 tabular-nums text-xs text-slate-500">지금 {c.value}</span>
              </li>
            );
          })}
        </ul>
      </details>
    </li>
  );
}

/** 내 관심목록 아래: 켜 둔 투자 스타일 기준으로 관심 종목마다 '지금 어떻게 할까?'를 보여줌 */
export function StyleAdvice({ list, onSelectStock, onGoStyles }) {
  const enabled = useEnabledStyles();
  const tickers = list.map((w) => w.ticker);
  const key = `${tickers.join(',')}|${enabled.join(',')}`;
  const { data, loading, error } = useLivePoll(
    (signal) => (tickers.length && enabled.length ? fetchStyleEvaluation(tickers, enabled, signal) : Promise.resolve(null)),
    0, [key], true,
  );
  const byTicker = Object.fromEntries((data?.items ?? []).map((it) => [it.ticker, it]));

  return (
    <section data-adv aria-labelledby="sa-title" className="mt-8">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="sa-title" className="text-lg font-bold text-slate-900">지금 어떻게 할까? <span className="text-sm font-normal text-slate-500">투자 스타일별 점검</span></h3>
        <button type="button" onClick={onGoStyles} className="cursor-pointer text-sm font-semibold text-violet-300 underline underline-offset-2">스타일 켜고 끄기</button>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        켜 둔 스타일의 기준에 관심 종목이 얼마나 맞는지 숫자로 점검한 참고 자료예요. 실제 투자자의 판단이 아니고, 사고팔라는 권유도 아니에요.
      </p>

      {enabled.length === 0 && (
        <p className="mt-3 rounded-xl border border-dashed border-slate-300 bg-white px-4 py-8 text-center text-sm text-slate-600">
          켜져 있는 투자 스타일이 없어요. <button type="button" onClick={onGoStyles} className="cursor-pointer font-semibold text-violet-300 underline">투자 스타일 헬퍼</button>에서 하나 이상 켜 보세요.
        </p>
      )}
      {enabled.length > 0 && error && !loading && <p role="alert" className="mt-3 text-sm text-slate-600">{error}</p>}
      {enabled.length > 0 && loading && !data && <div className="mt-3 space-y-3" aria-hidden="true">{[0, 1].map((i) => <div key={i} className="h-40 animate-pulse rounded-xl bg-slate-100" />)}</div>}

      {enabled.length > 0 && data && (
        <ul className="mt-3 space-y-3" aria-busy={loading}>
          {list.map((w) => {
            const it = byTicker[w.ticker];
            if (!it) return null;
            if (it.error) {
              return <li key={w.ticker} className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600"><b className="text-slate-900">{w.name}</b> — {it.error}</li>;
            }
            const fit = it.styles.filter((s) => s.verdict === 'fit').length;
            const m = it.metrics;
            return (
              <li key={w.ticker} className="rounded-xl border border-slate-200 bg-slate-50/50 p-4">
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                  <button type="button" onClick={() => onSelectStock({ ticker: w.ticker, name: w.name })}
                          className="cursor-pointer text-base font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline">{w.name}</button>
                  <span className="text-sm font-semibold tabular-nums text-slate-800">{formatPrice(m.price, w.market)}</span>
                  <span className={`text-xs font-semibold tabular-nums ${TONE_TEXT[changeTone(m.change_rate)]}`}>{formatChange(m.change_rate)}</span>
                  <span className="text-xs text-slate-500 tabular-nums">
                    PER {m.per == null ? '—' : m.per.toFixed(1)} · PBR {m.pbr == null ? '—' : m.pbr.toFixed(2)} · ROE {m.roe == null ? '—' : `${m.roe.toFixed(1)}%`}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-700">
                  켜 둔 {it.styles.length}개 스타일 중 <b className={fit ? 'text-emerald-700' : 'text-slate-900'}>{fit}개</b>가 &lsquo;후보로 살펴볼 만해요&rsquo;로 봤어요.
                </p>
                <ul className="mt-2 space-y-2">{it.styles.map((s) => <StyleRow key={s.id} s={s} />)}</ul>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
