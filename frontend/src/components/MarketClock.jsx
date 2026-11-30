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

function MarketCard({ m, now }) {
  const left = new Date(m.target_at).getTime() - now;
  const s = m.session;
  const isOpen = m.status === 'open';
  const openAt = new Date(s.open_at).getTime();
  const closeAt = new Date(s.close_at).getTime();
  const progress = isOpen ? Math.min(100, Math.max(0, ((now - openAt) / (closeAt - openAt)) * 100)) : null;

  return (
    <li className="rounded-xl border border-slate-200 bg-white p-4 min-w-0">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-bold text-slate-900">
            <span aria-hidden="true">{m.market === 'KR' ? '🇰🇷 ' : '🇺🇸 '}</span>{m.name}
          </p>
          <p className="text-xs text-slate-500">{m.sub}</p>
        </div>
        <span className={`shrink-0 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-bold ${BADGE[m.status] || BADGE.closed}`}>
          {isOpen && <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 motion-safe:animate-pulse" aria-hidden="true" />}
          {m.label}
        </span>
      </div>

      {/* role=timer: 화면 낭독기가 매초 읽지 않도록(aria-live off가 기본) */}
      <div className="mt-3" role="timer" aria-label={`${m.name} ${m.target_kind === 'close' ? '장 마감' : '장 시작'}까지 ${formatLeft(left)}`}>
        <p className="text-xs text-slate-500">{m.target_kind === 'close' ? '장 마감까지' : '장 시작까지'}</p>
        <p className={`text-2xl font-extrabold tabular-nums ${isOpen ? 'text-emerald-700' : 'text-slate-900'}`}>{formatLeft(left)}</p>
      </div>

      {isOpen && (
        <div className="mt-2">
          <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden" aria-hidden="true">
            <div className="h-full rounded-full bg-emerald-500" style={{ width: `${progress}%` }} />
          </div>
          <p className="mt-0.5 text-[11px] text-slate-500 tabular-nums">오늘 장 {Math.floor(progress)}% 진행</p>
        </div>
      )}

      <dl className="mt-3 space-y-0.5 text-xs text-slate-600 tabular-nums">
        <div className="flex flex-wrap gap-x-1.5">
          <dt className="text-slate-500">{s.is_today ? '오늘 정규장' : `다음 개장 ${s.day_label}`}</dt>
          <dd className="font-semibold text-slate-800">{s.open_local}–{s.close_local}</dd>
          {m.market === 'US' && <dd className="text-slate-500">({s.tz_label})</dd>}
        </div>
        {m.market === 'US' && (
          <div className="flex flex-wrap gap-x-1.5">
            <dt className="text-slate-500">한국 시간</dt>
            <dd className="font-semibold text-slate-800">{s.kst_day_label} {s.open_kst} – 다음 날 {s.close_kst}</dd>
          </div>
        )}
      </dl>
      <ul className="mt-1 space-y-0.5 text-xs">
        {m.market === 'US' && <li className="text-slate-500">프리마켓 04:00~ · 애프터마켓 ~20:00 (뉴욕 시간)</li>}
        {s.early_close && <li className="font-semibold text-amber-700">⚠ {s.early_close}: 13:00 조기 폐장</li>}
        {s.late_open && <li className="font-semibold text-amber-700">⚠ 새해 첫 거래일: 10:00 개장</li>}
        {m.live_mismatch && (
          <li className="font-semibold text-amber-700">
            ⚠ 실시간 확인 결과({m.live_status})가 일정과 달라요. 임시 휴장이거나 데이터가 늦을 수 있어요.
          </li>
        )}
      </ul>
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
    <section aria-label="증시 개장 시간" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {/* 현재 시각 */}
      <div className="rounded-xl bg-slate-900 p-4 text-white min-w-0 sm:col-span-2 lg:col-span-1">
        <p className="text-xs text-slate-300">지금 (한국 시간)</p>
        <p className="mt-1 text-3xl font-extrabold tabular-nums tracking-tight">{kstTime.format(nowDate)}</p>
        <p className="text-sm text-slate-300">{kstDate.format(nowDate)}</p>
        <p className="mt-2 text-xs text-slate-300 tabular-nums">뉴욕 {nyTime.format(nowDate)}</p>
      </div>

      {data?.markets ? (
        <ul className="contents">
          {data.markets.map((m) => <MarketCard key={m.market} m={m} now={now} />)}
        </ul>
      ) : error ? (
        <p role="alert" className="sm:col-span-2 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600">
          장 시간 정보를 불러오지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.
        </p>
      ) : (
        [0, 1].map((i) => <div key={i} className="h-40 rounded-xl bg-slate-100 animate-pulse" aria-hidden="true" />)
      )}
    </section>
  );
}
