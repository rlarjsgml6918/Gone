import React, { useCallback, useEffect, useRef, useState } from 'react';
import { TriangleAlert } from 'lucide-react';
import { fetchMarketClock } from '../api';

const REFRESH_MS = 60 * 1000;

// 남은 시간 → '2시간 13분 05초' / '1일 10시간 20분'
function formatLeft(ms) {
  if (ms <= 0) return '곧';
  const total = Math.floor(ms / 1000);
  const d = Math.floor(total / 86400);
  const h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (d > 0) return `${d}일 ${h}시간 ${m}분`;
  if (h > 0) return `${h}시간 ${String(m).padStart(2, '0')}분 ${String(s).padStart(2, '0')}초`;
  return `${m}분 ${String(s).padStart(2, '0')}초`;
}

// 장 상태 배지 색 (가격 등락 색과 헷갈리지 않게 장중=초록, 개장 전=주황, 마감·휴장=회색)
const BADGE = {
  open: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  pre: 'bg-amber-50 text-amber-800 border-amber-200',
  closed: 'bg-slate-100 text-slate-700 border-slate-200',
  weekend: 'bg-slate-100 text-slate-700 border-slate-200',
  holiday: 'bg-slate-100 text-slate-700 border-slate-200',
};

function MarketCard({ m, now }) {
  const left = new Date(m.target_at).getTime() - now;
  const s = m.session;
  const isOpen = m.status === 'open';
  const country = m.market === 'KR' ? '한국' : '미국';
  const what = m.target_kind === 'close' ? '마감까지' : '개장까지';
  const hours = `${s.is_today ? '오늘' : s.day_label} ${s.open_local}–${s.close_local}`;
  const kstHours = m.market === 'US' ? `한국시간 ${s.open_kst} – ${s.close_kst}` : null;
  const notes = [
    s.early_close ? `${s.early_close}: 13:00 조기 폐장` : null,
    s.late_open ? '새해 첫 거래일: 10:00 개장' : null,
    m.live_mismatch ? `실시간 확인 결과(${m.live_status})가 일정과 달라요` : null,
  ].filter(Boolean);

  return (
    <li role="timer" aria-label={`${country} 증시 ${m.label}, ${what} ${formatLeft(left)}. 정규장 ${hours}${kstHours ? `, ${kstHours}` : ''}. ${notes.join('. ')}`}
        className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2.5 sm:min-w-[10.5rem]">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-bold text-slate-900">{country}</span>
        <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-bold ${BADGE[m.status] || BADGE.closed}`}>
          {isOpen && <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 motion-safe:animate-pulse" aria-hidden="true" />}
          {m.label}
        </span>
      </div>
      <p className="mt-1.5 text-[11px] text-slate-500">{what}</p>
      <p className={`text-base font-bold leading-tight tabular-nums sm:text-lg ${isOpen ? 'text-emerald-700' : 'text-slate-900'}`}>{formatLeft(left)}</p>
      <p className="mt-1.5 text-[11px] leading-snug text-slate-500">
        {hours}
        {kstHours && <span className="block">{kstHours}</span>}
        {notes.map((n) => (
          <span key={n} className="mt-0.5 flex items-center gap-1 text-amber-700"><TriangleAlert size={11} aria-hidden="true" className="shrink-0" />{n}</span>
        ))}
      </p>
    </li>
  );
}

/** 한국·미국 증시 상태와 개장·마감 카운트다운 (현재 시각은 보여주지 않음) */
export function MarketClock() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [now, setNow] = useState(() => Date.now());
  const offset = useRef(0); // 서버 시각 − 내 PC 시각 (PC 시계가 틀려도 카운트다운이 정확하도록)

  const load = useCallback((signal) => {
    fetchMarketClock(signal)
      .then((d) => {
        offset.current = new Date(d.server_now).getTime() - Date.now();
        setNow(Date.now() + offset.current);
        setData(d);
        setError(null);
      })
      .catch((e) => e.name !== 'AbortError' && setError(e.message));
  }, []);

  // 처음 + 1분마다 장 상태 갱신 (탭이 보일 때만)
  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    const t = setInterval(() => document.visibilityState === 'visible' && load(), REFRESH_MS);
    return () => { ctrl.abort(); clearInterval(t); };
  }, [load]);

  // 매초 시계
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() + offset.current), 1000);
    return () => clearInterval(t);
  }, []);

  // 카운트다운이 0이 되면(개장·마감 순간) 2초 뒤 상태를 다시 받아옴
  const crossed = data?.markets?.some((m) => new Date(m.target_at).getTime() <= now) ?? false;
  useEffect(() => {
    if (!crossed) return undefined;
    const t = setTimeout(() => load(), 2000);
    return () => clearTimeout(t);
  }, [crossed, load]);

  return (
    <section aria-label="한국·미국 증시 개장 시간">
      {data?.markets ? (
        <ul className="grid grid-cols-2 gap-2">
          {data.markets.map((m) => <MarketCard key={m.market} m={m} now={now} />)}
        </ul>
      ) : error ? (
        <p role="alert" className="text-xs text-slate-600">장 시간 정보를 불러오지 못했어요.</p>
      ) : (
        <div className="grid grid-cols-2 gap-2" aria-hidden="true">
          <div className="h-[6.5rem] animate-pulse rounded-xl bg-slate-100" /><div className="h-[6.5rem] animate-pulse rounded-xl bg-slate-100" />
        </div>
      )}
    </section>
  );
}
