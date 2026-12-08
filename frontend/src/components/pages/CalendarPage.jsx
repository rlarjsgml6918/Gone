import React, { useEffect, useState } from 'react';
import { fetchCalendar } from '../../api';
import { PageHeader } from './PageHeader';

const WEEK = ['일', '월', '화', '수', '목', '금', '토'];
const FLAG = { KR: '🇰🇷', US: '🇺🇸' };
const KIND_CLS = {
  holiday: 'bg-slate-100 text-slate-800 border-slate-300',
  early: 'bg-amber-50 text-amber-900 border-amber-200',
  late: 'bg-amber-50 text-amber-900 border-amber-200',
};
const pad = (n) => String(n).padStart(2, '0');

/** 증시 캘린더: 한국·미국 증시 휴장일, 조기 폐장, 늦은 개장 (경제 지표·실적 발표 일정은 아직 없어요) */
export function CalendarPage() {
  const now = new Date();
  const [ym, setYm] = useState({ year: now.getFullYear(), month: now.getMonth() + 1 });
  const [state, setState] = useState({ key: '', data: null, error: null });
  const key = `${ym.year}-${ym.month}`;

  useEffect(() => {
    const ctrl = new AbortController();
    fetchCalendar(ym, ctrl.signal)
      .then((data) => setState({ key, data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ key, data: null, error: e.message }));
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const move = (delta) => setYm(({ year, month }) => {
    const d = new Date(year, month - 1 + delta, 1);
    return { year: d.getFullYear(), month: d.getMonth() + 1 };
  });

  const first = new Date(ym.year, ym.month - 1, 1).getDay();
  const days = new Date(ym.year, ym.month, 0).getDate();
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const ready = state.key === key && state.data;
  const byDay = {};
  (ready ? state.data.events : []).forEach((e) => { (byDay[Number(e.date.slice(8))] ||= []).push(e); });
  const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  const nav = 'cursor-pointer rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-50';

  return (
    <section aria-labelledby="cal-title">
      <PageHeader title={<span id="cal-title">캘린더</span>} desc="한국·미국 증시가 쉬거나 일찍 닫는 날을 모아 봤어요. 주말은 표시하지 않아요.">
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => move(-1)} aria-label="이전 달" className={nav}>←</button>
          <p className="min-w-28 text-center text-lg font-extrabold tabular-nums text-slate-900" aria-live="polite">{ym.year}년 {ym.month}월</p>
          <button type="button" onClick={() => move(1)} aria-label="다음 달" className={nav}>→</button>
          <button type="button" onClick={() => setYm({ year: now.getFullYear(), month: now.getMonth() + 1 })} className={nav}>오늘</button>
        </div>
      </PageHeader>
      {state.error && <p role="alert" className="mb-3 text-sm text-red-700">{state.error}</p>}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <div className="grid grid-cols-7 border-b border-slate-200 bg-slate-50 text-center text-xs font-semibold text-slate-600">
          {WEEK.map((w, i) => <div key={w} className={`py-2 ${i === 0 ? 'text-red-600' : i === 6 ? 'text-sky-600' : ''}`}>{w}</div>)}
        </div>
        <div className="grid grid-cols-7">
          {cells.map((d, i) => {
            const iso = d ? `${ym.year}-${pad(ym.month)}-${pad(d)}` : null;
            const evs = d ? byDay[d] || [] : [];
            return (
              <div key={i} className={`min-h-20 border-b border-r border-slate-100 p-1.5 ${d ? '' : 'bg-slate-50/60'} ${iso === today ? 'bg-blue-50/60' : ''}`}>
                {d && (
                  <>
                    <p className={`text-xs tabular-nums ${iso === today ? 'inline-flex h-5 w-5 items-center justify-center rounded-full bg-blue-600 font-bold text-white' : i % 7 === 0 ? 'text-red-600' : i % 7 === 6 ? 'text-violet-400' : 'text-slate-700'}`}>{d}</p>
                    <ul className="mt-1 space-y-1">
                      {evs.map((e, k) => (
                        <li key={k} title={`${e.name} · ${e.text}`} className={`truncate rounded border px-1 py-0.5 text-[11px] font-semibold ${KIND_CLS[e.kind]}`}>
                          <span aria-hidden="true">{FLAG[e.market]} </span><span className="sr-only">{e.market === 'KR' ? '한국' : '미국'} </span>{e.name}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <h3 className="mb-2 mt-6 font-bold text-slate-900">이 달의 일정</h3>
      {!ready ? <div className="h-16 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" /> : state.data.events.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 bg-white py-8 text-center text-sm text-slate-600">이 달에는 휴장일이나 조기 폐장이 없어요.</p>
      ) : (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white text-sm">
          {state.data.events.map((e, k) => (
            <li key={k} className="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-4 py-2.5">
              <span className="w-14 font-semibold tabular-nums text-slate-900">{Number(e.date.slice(5, 7))}/{Number(e.date.slice(8))}</span>
              <span aria-hidden="true">{FLAG[e.market]}</span>
              <span className="text-slate-800">{e.market === 'KR' ? '한국' : '미국'} · {e.name}</span>
              <span className={`rounded border px-1.5 text-xs font-bold ${KIND_CLS[e.kind]}`}>{e.text}</span>
            </li>
          ))}
        </ul>
      )}
      {ready && (
        <p className="mt-3 text-xs text-slate-500">
          정규장: 한국 {state.data.sessions.KR} · 미국 {state.data.sessions.US}. 미국 조기 폐장일은 앱에 미리 적어 둔 날짜만 표시해요. 경제 지표·실적 발표 일정은 아직 넣지 않았어요.
        </p>
      )}
    </section>
  );
}
