import React, { useCallback, useEffect, useRef, useState } from 'react';
import { fetchMarketClock } from '../api';

const REFRESH_MS = 60 * 1000;

const kstDate = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', month: 'long', day: 'numeric', weekday: 'short' });
const kstTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
const nyTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short' });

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

function MarketChip({ m, now }) {
  const left = new Date(m.target_at).getTime() - now;
  const s = m.session;
  const isOpen = m.status === 'open';
  const flag = m.market === 'KR' ? '🇰🇷' : '🇺🇸';
  const what = m.target_kind === 'close' ? '마감까지' : '개장까지';
  // 자세한 정규장 시간·주의사항은 마우스를 올리면 보이는 설명으로
  const notes = [
    `${s.is_today ? '오늘 정규장' : `다음 개장 ${s.day_label}`} ${s.open_local}–${s.close_local}${m.market === 'US' ? ` (${s.tz_label})` : ''}`,
    m.market === 'US' ? `한국 시간 ${s.kst_day_label} ${s.open_kst} – 다음 날 ${s.close_kst}` : null,
    s.early_close ? `${s.early_close}: 13:00 조기 폐장` : null,
    s.late_open ? '새해 첫 거래일: 10:00 개장' : null,
    m.live_mismatch ? `실시간 확인 결과(${m.live_status})가 일정과 달라요` : null,
  ].filter(Boolean).join('\n');
  const warn = s.early_close || s.late_open || m.live_mismatch;

  return (
    <li title={notes} role="timer" aria-label={`${m.name} ${m.label}, ${what} ${formatLeft(left)}. ${notes}`}
        className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs">
      <span aria-hidden="true">{flag}</span>
      <span className={`inline-flex items-center gap-1 rounded-full border px-1.5 font-bold ${BADGE[m.status] || BADGE.closed}`}>
        {isOpen && <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 motion-safe:animate-pulse" aria-hidden="true" />}
        {m.label}
      </span>
      <span className="text-slate-500">{what}</span>
      <span className={`font-bold tabular-nums ${isOpen ? 'text-emerald-700' : 'text-slate-800'}`}>{formatLeft(left)}</span>
      {warn && <span className="text-amber-700" aria-hidden="true">⚠</span>}
    </li>
  );
}

/** 홈 화면: 현재 시각 + 한국·미국 장 상태와 카운트다운 */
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

  const nowDate = new Date(now);
  return (
    <section aria-label="현재 시각과 증시 개장 시간" className="flex flex-nowrap items-center gap-x-2 overflow-x-auto whitespace-nowrap sm:flex-wrap sm:gap-y-1 sm:whitespace-normal [scrollbar-width:none]">
      <p className="inline-flex shrink-0 items-baseline gap-1.5 rounded-full bg-slate-900 px-3 py-1 text-xs text-white tabular-nums">
        <span aria-hidden="true">🕐</span>
        <span className="font-bold">{kstTime.format(nowDate)}</span>
        <span className="text-slate-300">{kstDate.format(nowDate)} · 뉴욕 {nyTime.format(nowDate)}</span>
      </p>
      {data?.markets ? (
        <ul className="contents">
          {data.markets.map((m) => <MarketChip key={m.market} m={m} now={now} />)}
        </ul>
      ) : error ? (
        <p role="alert" className="text-xs text-slate-600">장 시간 정보를 불러오지 못했어요.</p>
      ) : (
        <span className="h-6 w-56 rounded-full bg-slate-100 animate-pulse" aria-hidden="true" />
      )}
    </section>
  );
}
