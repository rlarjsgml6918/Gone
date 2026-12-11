import React from 'react';
import { fetchStockSnapshot } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';

const money = (v, cur) => (v == null ? '-' : cur === 'USD' ? `$${v.toLocaleString(undefined, { maximumFractionDigits: 2 })}` : `${Math.round(v).toLocaleString()}원`);

/** 종목 한눈에 보기: 성장·수익성·재무 안전·가격 부담·배당 5개 막대 + 증권사 목표주가 + 다가오는 일정 */
export function StockSnapshot({ ticker }) {
  const { data, loading } = useLivePoll((signal) => (ticker ? fetchStockSnapshot(ticker, signal) : Promise.resolve(null)), 0, [ticker || '']);
  if (!ticker || (!loading && (!data || data.error))) return null;
  if (loading) return <div className="mt-5 h-40 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />;
  const { scores, consensus: c, reports = [], events = [] } = data;
  if (!scores && !c && !events.length) return null;

  return (
    <section aria-labelledby="snap-title" className="mt-5 rounded-xl border border-slate-200 p-4">
      <h3 id="snap-title" className="text-sm font-bold text-slate-900">한눈에 보기</h3>

      {scores && (
        <ul className="mt-3 space-y-2">
          {scores.map((s) => (
            <li key={s.id} className="grid grid-cols-[4.5rem_1fr_3.5rem] items-center gap-2 text-sm">
              <span className="text-slate-700">{s.label}</span>
              <span className="h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                {s.score != null && <span className="block h-full rounded-full bg-violet-500" style={{ width: `${(s.score / 5) * 100}%` }} />}
              </span>
              <span className="text-right tabular-nums text-slate-900">{s.score != null ? `${s.score}/5` : '정보 없음'}</span>
              <span className="col-span-3 -mt-1 text-xs text-slate-500">{s.detail}</span>
            </li>
          ))}
        </ul>
      )}
      {scores && <p className="mt-2 text-[11px] text-slate-500">넓게 쓰는 어림 기준으로 매긴 점수라 업종마다 맞지 않을 수 있어요 (예: 은행은 부채비율이 원래 높아요).</p>}

      {c && (
        <div className="mt-4 border-t border-slate-200 pt-3">
          <h4 className="text-xs font-bold text-slate-600">증권사 의견</h4>
          <p className="mt-1 text-sm text-slate-800">
            목표주가 평균 <b className="tabular-nums">{money(c.target, c.currency)}</b>
            {c.upside_pct != null && <span className="tabular-nums"> (지금보다 {c.upside_pct > 0 ? '+' : ''}{c.upside_pct}%)</span>}
            {c.opinion && <> · 투자의견 <b>{c.opinion}</b></>}
            {c.count ? <span className="text-slate-500"> · 애널리스트 {c.count}명</span> : null}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">증권사 목표가는 자주 틀리고 대체로 낙관적이에요. 방향을 참고하는 정도로만 보세요.{c.as_of ? ` (${c.as_of} 기준)` : ''}</p>
          {reports.length > 0 && (
            <ul className="mt-2 space-y-0.5 text-xs text-slate-600">
              {reports.map((r, i) => <li key={i}><span className="tabular-nums text-slate-500">{r.date}</span> {r.broker} · {r.title}</li>)}
            </ul>
          )}
        </div>
      )}

      {events.length > 0 && (
        <div className="mt-4 border-t border-slate-200 pt-3">
          <h4 className="text-xs font-bold text-slate-600">일정</h4>
          <ul className="mt-1 space-y-0.5 text-sm text-slate-800">
            {events.map((e) => <li key={e.label}>{e.label} <span className="tabular-nums">{e.date}</span></li>)}
          </ul>
        </div>
      )}
    </section>
  );
}
