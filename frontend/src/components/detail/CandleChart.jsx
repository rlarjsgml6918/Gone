import React, { useEffect, useMemo, useRef, useState } from 'react';
import { niceTicks, priceText, volumeText, xTicks } from '../../utils/liveChart';

const UP = 'var(--up)';     // 양봉(오름): 빨강 — 국내 증권 앱 관례
const DOWN = 'var(--down)';   // 음봉(내림): 파랑
const PRICE_H = 260;
const VOL_H = 64;
const GAP = 10;
const AXIS_H = 22;
const PAD_T = 8;
const PERIOD_LABEL = { '1d': '1일(5분봉)', '5d': '5일(15분봉)', '1m': '1개월', '6m': '6개월', ytd: '연초 이후', '1y': '1년' };

/** 캔들(양봉·음봉)+거래량 차트. 마우스(또는 손가락)를 올리면 그 봉의 시가·고가·저가·종가·거래량을 보여줌.
 *  liveDir: 방금 실시간으로 오르내렸는지('up'|'down') — 마지막 가격 표시가 잠깐 반짝임 */
export function CandleChart({ candles, period, market, liveDir = null, liveKey = 0 }) {
  const wrapRef = useRef(null);
  const [width, setWidth] = useState(640);
  const [hover, setHover] = useState(null);       // 마우스가 올라간 봉의 위치

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(260, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const n = candles?.length || 0;
  const padR = market === 'US' ? 54 : 70;
  const plotW = Math.max(10, width - padR - 4);
  const step = plotW / Math.max(1, n);
  const bw = Math.min(14, Math.max(1.2, step * 0.62));
  const volTop = PAD_T + PRICE_H + GAP;
  const H = volTop + VOL_H + AXIS_H;

  const geo = useMemo(() => {
    if (!n) return null;
    const hi = Math.max(...candles.map((c) => c.h));
    const lo = Math.min(...candles.map((c) => c.l));
    const pad = (hi - lo) * 0.06 || hi * 0.01;
    const top = hi + pad;
    const bottom = lo - pad;
    const vMax = Math.max(...candles.map((c) => c.v), 1);
    return { top, bottom, vMax, ticks: niceTicks(bottom, top, 4), xt: xTicks(candles, period, width < 480 ? 4 : 6) };
  }, [candles, n, period, width]);

  if (!n) {
    return <div className="flex h-72 items-center justify-center rounded-xl bg-slate-50 text-sm text-slate-500">이 기간의 캔들 데이터를 불러올 수 없어요.</div>;
  }

  const y = (v) => PAD_T + (1 - (v - geo.bottom) / (geo.top - geo.bottom)) * PRICE_H;
  const x = (i) => (i + 0.5) * step;
  const last = candles[n - 1];
  const prevClose = n > 1 ? candles[n - 2].c : last.o;
  const lastUp = last.c >= prevClose;
  const first = candles[0];
  const periodChange = first.o ? ((last.c - first.o) / first.o) * 100 : null;
  const summary = `${PERIOD_LABEL[period] || ''} 캔들 차트. ${first.t}부터 ${last.t}까지 시작 ${priceText(first.o, market)}, 마지막 ${priceText(last.c, market)}` +
    `${periodChange == null ? '' : `, ${periodChange >= 0 ? '+' : ''}${periodChange.toFixed(2)}%`}. 최고 ${priceText(Math.max(...candles.map((c) => c.h)), market)}, 최저 ${priceText(Math.min(...candles.map((c) => c.l)), market)}.`;

  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.floor((e.clientX - r.left) / step);
    setHover(i >= 0 && i < n ? i : null);
  };

  const hc = hover != null ? candles[hover] : null;
  const hp = hover != null && hover > 0 ? candles[hover - 1].c : hc?.o;
  const tipLeft = hover != null ? Math.min(Math.max(x(hover) - 80, 4), plotW - 164) : 0;

  return (
    <div ref={wrapRef} className="relative w-full select-none" style={{ touchAction: 'pan-y' }}>
      <svg width={width} height={H} role="img" aria-label={summary} className="block">
        {/* 가격 눈금선과 오른쪽 가격 */}
        {geo.ticks.map((v) => (
          <g key={v}>
            <line x1={0} x2={plotW} y1={y(v)} y2={y(v)} stroke="var(--chart-grid)" strokeDasharray="3 4" />
            <text x={plotW + 6} y={y(v) + 4} fontSize="11" fill="var(--chart-text)">{priceText(v, market)}</text>
          </g>
        ))}

        {/* 캔들: 심지(고가~저가)와 몸통(시가~종가) */}
        {candles.map((c, i) => {
          const up = c.c >= c.o;
          const col = up ? UP : DOWN;
          const yo = y(c.o);
          const yc = y(c.c);
          return (
            <g key={c.t}>
              <line x1={x(i)} x2={x(i)} y1={y(c.h)} y2={y(c.l)} stroke={col} strokeWidth="1" />
              <rect x={x(i) - bw / 2} y={Math.min(yo, yc)} width={bw} height={Math.max(1, Math.abs(yo - yc))} fill={col} />
            </g>
          );
        })}

        {/* 마지막 가격선과 표 (실시간으로 바뀜) */}
        <line x1={0} x2={plotW} y1={y(last.c)} y2={y(last.c)} stroke={lastUp ? UP : DOWN} strokeWidth="1" strokeDasharray="2 3" opacity="0.7" />
        <g key={`${liveKey}-${last.c}`} className={liveDir === 'up' ? 'tick-up' : liveDir === 'down' ? 'tick-down' : ''}>
          <rect x={plotW + 2} y={y(last.c) - 9} width={padR - 2} height={18} rx={3} fill={lastUp ? UP : DOWN} />
          <text x={plotW + 2 + (padR - 2) / 2} y={y(last.c) + 4} fontSize="11" fontWeight="700" fill="#fff" textAnchor="middle">{priceText(last.c, market)}</text>
        </g>

        {/* 거래량 막대 */}
        {candles.map((c, i) => {
          const h = (c.v / geo.vMax) * VOL_H;
          return <rect key={`v-${c.t}`} x={x(i) - bw / 2} y={volTop + VOL_H - h} width={bw} height={h} fill={c.c >= c.o ? UP : DOWN} opacity="0.35" />;
        })}
        <text x={plotW + 6} y={volTop + 10} fontSize="10" fill="var(--chart-axis)">거래량</text>

        {/* 가로축(날짜·시각) */}
        {geo.xt.map((t) => (
          <text key={`${t.i}-${t.label}`} x={Math.min(x(t.i), plotW - 14)} y={H - 6} fontSize="11" fill="var(--chart-text)" textAnchor="middle">{t.label}</text>
        ))}

        {/* 마우스를 올린 봉의 세로선 */}
        {hc && <line x1={x(hover)} x2={x(hover)} y1={PAD_T} y2={volTop + VOL_H} stroke="var(--chart-axis)" strokeWidth="1" />}

        {/* 마우스·터치를 받는 투명한 판 */}
        <rect x={0} y={0} width={plotW} height={volTop + VOL_H} fill="transparent"
              onPointerMove={onMove} onPointerDown={onMove} onPointerLeave={(e) => e.pointerType === 'mouse' && setHover(null)} />
      </svg>

      {hc && (
        <div className="pointer-events-none absolute top-1 z-10 w-40 rounded-lg border border-slate-200 bg-white/95 px-2.5 py-2 text-xs shadow-lg" style={{ left: tipLeft }} role="status">
          <p className="font-bold text-slate-900">{hc.t}</p>
          <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 tabular-nums">
            <dt className="text-slate-500">시가</dt><dd className="text-right">{priceText(hc.o, market)}</dd>
            <dt className="text-slate-500">고가</dt><dd className="text-right text-up-600">{priceText(hc.h, market)}</dd>
            <dt className="text-slate-500">저가</dt><dd className="text-right text-violet-400">{priceText(hc.l, market)}</dd>
            <dt className="text-slate-500">종가</dt><dd className={`text-right font-bold ${hc.c >= hp ? 'text-up-600' : 'text-down-600'}`}>{priceText(hc.c, market)}</dd>
            <dt className="text-slate-500">전봉 대비</dt>
            <dd className={`text-right ${hc.c >= hp ? 'text-up-600' : 'text-down-600'}`}>{hp ? `${hc.c >= hp ? '+' : ''}${(((hc.c - hp) / hp) * 100).toFixed(2)}%` : '—'}</dd>
            <dt className="text-slate-500">거래량</dt><dd className="text-right">{volumeText(hc.v)}</dd>
          </dl>
        </div>
      )}
    </div>
  );
}
