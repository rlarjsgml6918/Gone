import React, { useState } from 'react';
import { fetchPortfolioReview, fetchPortfolioStress, fetchPortfolioSummary } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';

const won = (n) => (n == null ? '—' : `${Math.round(n).toLocaleString('ko-KR')}원`);
const pct = (n, d = 1) => (n == null ? '—' : `${n > 0 ? '+' : ''}${n.toFixed(d)}%`);
// 국내 관례: 이익 빨강, 손실 파랑
const tone = (n) => (n > 0 ? 'text-up-600' : n < 0 ? 'text-down-600' : 'text-slate-700');

const LEVEL = {
  watch: { dot: 'bg-amber-500', tag: '살펴볼 점' },
  info: { dot: 'bg-slate-400', tag: '참고' },
  good: { dot: 'bg-emerald-500', tag: '좋은 점' },
};
const STANCE_CHIP = {
  good: 'bg-emerald-50 text-emerald-700',
  neutral: 'bg-slate-100 text-slate-700',
  warn: 'bg-amber-50 text-amber-800',
  bad: 'bg-red-50 text-red-700',
};
// 비중 막대 전용: 종목이 구분되게 서로 다른 색 (앱 기본 보라 계열과 별개)
const BAR_COLORS = ['bg-red-500', 'bg-orange-500', 'bg-yellow-400', 'bg-green-500', 'bg-sky-500', 'bg-indigo-500', 'bg-pink-500', 'bg-teal-500', 'bg-lime-500', 'bg-amber-700', 'bg-fuchsia-500', 'bg-slate-500'];
const barColor = (i) => BAR_COLORS[i % BAR_COLORS.length];

function WeightBar({ positions }) {
  const rows = positions.filter((p) => p.weight != null);
  if (!rows.length) return null;
  return (
    <div>
      <div className="flex h-4 overflow-hidden rounded-full bg-slate-100" role="img"
           aria-label={`종목 비중: ${rows.map((p) => `${p.name} ${p.weight.toFixed(0)}%`).join(', ')}`}>
        {rows.map((p, i) => (
          <div key={p.ticker} className={`${barColor(i)} border-r border-white last:border-r-0`} style={{ width: `${p.weight}%` }} />
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
        {rows.map((p, i) => (
          <li key={p.ticker} className="inline-flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-sm ${barColor(i)}`} aria-hidden="true" />
            {p.name} <span className="tabular-nums">{p.weight.toFixed(0)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function StockRow({ p, onSelectStock }) {
  const [open, setOpen] = useState(false);
  const hasMore = (p.reasons?.length || 0) + (p.notes?.length || 0) > 0;
  return (
    <li className="py-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <button type="button" onClick={() => onSelectStock({ ticker: p.ticker, name: p.name })}
                  className="cursor-pointer truncate text-left text-sm font-bold text-slate-900 hover:text-violet-300 hover:underline">{p.name}</button>
          <p className="mt-0.5 text-xs tabular-nums text-slate-500">
            비중 {p.weight == null ? '—' : `${p.weight.toFixed(0)}%`} · {won(p.value_krw)}
          </p>
        </div>
        <div className="shrink-0 text-right">
          <p className={`text-sm font-semibold tabular-nums ${tone(p.pnl_rate)}`}>{pct(p.pnl_rate)}</p>
          {p.label && <span className={`mt-1 inline-block rounded-full px-2 py-0.5 text-[11px] font-bold ${STANCE_CHIP[p.tone] || STANCE_CHIP.neutral}`}>{p.label}</span>}
        </div>
      </div>
      {hasMore && (
        <>
          <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}
                  className="mt-1.5 cursor-pointer text-xs font-semibold text-slate-500 hover:text-slate-900">
            {open ? '근거 접기' : '왜 이렇게 봤나요?'}
          </button>
          {open && (
            <ul className="mt-1.5 space-y-1 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
              {p.reasons.map((r) => <li key={r}>· {r}</li>)}
              {p.notes.map((n) => <li key={n} className="font-semibold text-slate-900">· {n}</li>)}
            </ul>
          )}
        </>
      )}
    </li>
  );
}

function AiSummary() {
  const [state, setState] = useState({ status: 'idle' });
  const ask = () => {
    setState({ status: 'loading' });
    fetchPortfolioSummary()
      .then((d) => setState({ status: 'done', ...d }))
      .catch((e) => setState({ status: 'error', message: e.message }));
  };
  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-bold text-slate-900">한눈에 정리</p>
        <button type="button" onClick={ask} disabled={state.status === 'loading'}
                className="cursor-pointer rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-blue-700 disabled:cursor-wait disabled:opacity-60">
          {state.status === 'loading' ? '정리하는 중…' : state.status === 'idle' ? 'AI에게 물어보기' : '다시 물어보기'}
        </button>
      </div>
      {state.status === 'idle' && <p className="mt-2 text-xs text-slate-500">위 숫자들을 AI가 쉬운 말로 정리해 줘요. 누르기 전에는 AI를 쓰지 않아요.</p>}
      {state.status === 'error' && <p role="alert" className="mt-2 text-sm text-red-700">{state.message}</p>}
      {state.status === 'done' && (
        <div className="mt-2" role="status">
          <p className="text-sm leading-relaxed text-slate-800">{state.summary}</p>
          <p className="mt-2 text-xs text-slate-500">{state.ai ? 'AI가 위 계산 결과를 바탕으로 정리했어요.' : state.note || 'AI 없이 계산 결과만 정리했어요.'}</p>
        </div>
      )}
    </div>
  );
}

/** 리스크팀 점검: 비중 쏠림, 시장이 10% 빠지면 내 계좌는?, 종목별 최근 60일 최저가, 흔들림 큰 종목. 누를 때만 계산 (주가 기록을 받아야 해서 느림) */
function StressTest() {
  const [state, setState] = useState({ status: 'idle' });
  const run = () => {
    setState({ status: 'loading' });
    fetchPortfolioStress()
      .then((d) => setState({ status: 'done', d }))
      .catch((e) => setState({ status: 'error', message: e.message }));
  };
  const d = state.d;
  return (
    <div className="mt-4 rounded-xl border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-bold text-slate-900">리스크 점검</p>
        <button type="button" onClick={run} disabled={state.status === 'loading'}
                className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60">
          {state.status === 'loading' ? '계산하는 중…' : state.status === 'idle' ? '점검하기' : '다시 계산'}
        </button>
      </div>
      {state.status === 'idle' && <p className="mt-2 text-xs text-slate-500">시장이 10% 빠지면 내 계좌가 얼마나 빠질지, 쏠림과 흔들림이 큰 종목을 계산해요.</p>}
      {state.status === 'error' && <p role="alert" className="mt-2 text-sm text-red-700">{state.message}</p>}
      {state.status === 'done' && !d.empty && (
        <div className="mt-3 space-y-3" role="status">
          <p className="text-sm text-slate-800">
            시장이 <b>{d.market_drop}%</b> 빠지면 내 종목은 과거 움직임(베타)으로 볼 때 약{' '}
            <b className="tabular-nums text-down-600">{d.est_drop_pct != null ? `${d.est_drop_pct}%` : '-'}</b>
            {d.est_drop_krw != null && <span className="tabular-nums"> ({won(d.est_drop_krw)})</span>} 빠질 수 있어요.
            {d.covered_weight < 100 && <span className="text-xs text-slate-500"> (주가 기록이 있는 {d.covered_weight}% 기준)</span>}
          </p>
          {d.heavy.length > 0 && (
            <p className="text-sm text-slate-800">한 종목 비중이 15%를 넘어요: {d.heavy.map((h) => `${h.name} ${h.weight}%`).join(', ')}</p>
          )}
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <caption className="sr-only">종목별 리스크 지표</caption>
              <thead className="text-slate-500">
                <tr><th scope="col" className="py-1 pr-2 font-semibold">종목</th><th scope="col" className="px-2 text-right font-semibold">베타</th>
                  <th scope="col" className="px-2 text-right font-semibold">연간 흔들림</th><th scope="col" className="pl-2 text-right font-semibold">최근 60일 최저가까지</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums text-slate-800">
                {d.rows.map((r) => (
                  <tr key={r.ticker}>
                    <th scope="row" className="py-1.5 pr-2 font-medium">{r.name}{r.cash_candidate && <span className="ml-1 rounded bg-amber-100 px-1 text-[10px] font-bold text-amber-900">현금화 후보</span>}</th>
                    <td className="px-2 text-right">{r.beta ?? '-'}</td>
                    <td className="px-2 text-right">{r.vol != null ? `${r.vol}%` : '-'}</td>
                    <td className="pl-2 text-right">{r.low60_pct != null ? `${r.low60_pct}%` : '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] leading-relaxed text-slate-500">베타 1.5는 시장이 1% 움직일 때 평균 1.5% 움직였다는 뜻이에요. 최근 60일 최저가는 손절 기준을 정할 때 참고할 가격대예요.
            '현금화 후보'는 흔들림이 크거나(연 45% 이상) 점검 의견이 주의 이상인 종목이에요. 과거 움직임으로 계산한 추정이고, 주문이나 지시가 아니에요.</p>
        </div>
      )}
    </div>
  );
}

/** 내 종목 점검: 실계좌 + 직접 입력 종목을 합쳐서 비중·손익·살펴볼 점을 보여줘요. 사라·팔라는 말은 하지 않는 참고용이에요 */
export function PortfolioReview({ onSelectStock }) {
  const [open, setOpen] = useState(false);
  const { data: d, error } = useLivePoll((signal) => fetchPortfolioReview(signal), 0, []);

  if (error) return <p role="alert" className="mt-6 text-sm text-slate-600">내 종목 점검을 불러오지 못했어요.</p>;
  if (!d) return <div className="mt-6 h-40 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />;
  if (d.empty) return null;

  const f = d.facts;
  return (
    <section aria-labelledby="review-title" className="mt-6 rounded-xl border border-slate-200 bg-white p-4 sm:p-5">
      <h3 id="review-title" className="text-base font-bold text-slate-900">내 종목 점검</h3>
      <p className="mt-0.5 text-xs text-slate-500">실계좌와 직접 입력한 종목을 합쳐서 봤어요 · {d.generated_at} 기준 · 참고용이에요</p>

      <div className="mt-3"><WeightBar positions={d.positions} /></div>

      <div className="mt-3 flex items-center justify-between gap-3">
        <p className="text-sm tabular-nums text-slate-700">{f.count}개 · {won(f.total_value)} · <span className={`font-semibold ${tone(f.pnl)}`}>{pct(f.pnl_rate)}</span></p>
        <button type="button" aria-expanded={open} aria-controls="review-detail" onClick={() => setOpen((v) => !v)}
                className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
          {open ? '접기' : '자세히 보기'}
        </button>
      </div>

      {open && (
        <div id="review-detail">
        {d.checkpoints.length > 0 && (
          <ul className="mt-4 space-y-3">
            {d.checkpoints.map((c) => {
              const lv = LEVEL[c.level] || LEVEL.info;
              return (
                <li key={c.id} className="flex gap-2.5">
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${lv.dot}`} aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900"><span className="sr-only">{lv.tag}: </span>{c.title}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{c.detail}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        <ul className="mt-5 divide-y divide-slate-100 border-t border-slate-100">
          {d.positions.map((p) => <StockRow key={p.ticker} p={p} onSelectStock={onSelectStock} />)}
        </ul>
        </div>
      )}

      {open && (
        <>
          <StressTest />
          <AiSummary />
          <p className="mt-3 text-xs text-slate-500">숫자는 모두 컴퓨터가 계산했고 AI는 정리만 해요. 사고팔라는 조언이나 가격 예측이 아니고, 투자 판단과 책임은 본인에게 있어요.</p>
        </>
      )}
    </section>
  );
}
