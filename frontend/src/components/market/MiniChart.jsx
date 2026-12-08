import React, { useEffect, useState } from 'react';
import { fetchMiniChart } from '../../api';

const cache = new Map();   // 티커 → 캔들. 같은 종목에 다시 마우스를 올리면 바로 보여줌 (2분 유효)
const TTL = 120 * 1000;
const getCached = (ticker) => {
  const hit = cache.get(ticker);
  return hit && Date.now() - hit.at < TTL ? hit.candles : null;
};

const W = 360;
const H = 170;
const VOL_H = 36;
const PAD = { l: 4, r: 44, t: 8, b: 16 };

// 국내 관례: 상승(양봉) 빨강, 하락(음봉) 파랑
const UP = 'var(--up)';
const DOWN = 'var(--down)';

/** 일봉 캔들 + 거래량 (직접 그리는 가벼운 SVG, 차트 라이브러리 없이) */
function Candles({ candles, market }) {
  const n = candles.length;
  const plotW = W - PAD.l - PAD.r;
  const plotH = H - PAD.t - PAD.b - VOL_H;
  const hi = Math.max(...candles.map((c) => c.h));
  const lo = Math.min(...candles.map((c) => c.l));
  const span = hi - lo || 1;
  const vMax = Math.max(...candles.map((c) => c.v), 1);
  const step = plotW / n;
  const bw = Math.max(1, step * 0.62);
  const y = (v) => PAD.t + (1 - (v - lo) / span) * plotH;
  const fmt = (v) => (market === 'US' ? v.toFixed(2) : Math.round(v).toLocaleString('ko-KR'));
  const month = (d) => `${Number(d.slice(4, 6))}월`;
  const ticks = [];
  candles.forEach((c, i) => { if (i === 0 || c.d.slice(4, 6) !== candles[i - 1].d.slice(4, 6)) ticks.push([i, month(c.d)]); });

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`최근 ${n}거래일 일봉 차트. 최고 ${fmt(hi)}, 최저 ${fmt(lo)}`}>
      {[0, 0.5, 1].map((f) => (
        <g key={f}>
          <line x1={PAD.l} x2={W - PAD.r} y1={PAD.t + f * plotH} y2={PAD.t + f * plotH} stroke="var(--chart-grid)" strokeDasharray="2 3" />
          <text x={W - PAD.r + 4} y={PAD.t + f * plotH + 3} fontSize="9" fill="var(--chart-text)">{fmt(hi - f * span)}</text>
        </g>
      ))}
      {candles.map((c, i) => {
        const x = PAD.l + i * step + step / 2;
        const up = c.c >= c.o;
        const col = up ? UP : DOWN;
        return (
          <g key={c.d}>
            <line x1={x} x2={x} y1={y(c.h)} y2={y(c.l)} stroke={col} strokeWidth="1" />
            <rect x={x - bw / 2} y={Math.min(y(c.o), y(c.c))} width={bw} height={Math.max(1, Math.abs(y(c.o) - y(c.c)))} fill={col} />
            <rect x={x - bw / 2} y={H - PAD.b - (c.v / vMax) * VOL_H} width={bw} height={(c.v / vMax) * VOL_H} fill={col} opacity="0.35" />
          </g>
        );
      })}
      {ticks.map(([i, label]) => (
        <text key={i} x={PAD.l + i * step} y={H - 3} fontSize="9" fill="var(--chart-text)">{label}</text>
      ))}
    </svg>
  );
}

/** 순위 표에서 마우스를 올린(또는 키보드로 고른) 종목의 차트 패널 */
export function MiniChartPanel({ stock }) {
  const [state, setState] = useState({ ticker: null, candles: null, error: null });
  const fresh = stock ? getCached(stock.ticker) : null;

  useEffect(() => {
    if (!stock || fresh) return undefined;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {   // 마우스가 스쳐 지나갈 때 요청이 쏟아지지 않게 잠깐 기다림
      fetchMiniChart(stock.ticker, ctrl.signal)
        .then((d) => {
          cache.set(stock.ticker, { at: Date.now(), candles: d.candles });
          setState({ ticker: stock.ticker, candles: d.candles, error: null });
        })
        .catch((e) => e.name !== 'AbortError' && setState({ ticker: stock.ticker, candles: null, error: e.message }));
    }, 150);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [stock, fresh]);

  if (!stock) {
    return <p className="px-4 py-16 text-center text-sm text-slate-500">종목 위에 마우스를 올리면<br />차트가 여기에 나와요.</p>;
  }
  const ready = Boolean(fresh) || state.ticker === stock.ticker;
  const candles = fresh ?? (state.ticker === stock.ticker ? state.candles : null);
  const error = fresh ? null : state.ticker === stock.ticker ? state.error : null;
  const up = (stock.change_rate ?? 0) > 0;
  const down = (stock.change_rate ?? 0) < 0;
  return (
    <div className="p-4" aria-live="polite">
      <p className="truncate text-base font-bold text-slate-900">{stock.name}</p>
      <p className="mt-0.5 text-sm tabular-nums">
        <span className="font-semibold text-slate-900">{stock.price_text}</span>
        <span className={`ml-2 font-semibold ${up ? 'text-up-600' : down ? 'text-down-600' : 'text-slate-600'}`}>
          {stock.change_rate == null ? '' : `${stock.change_rate > 0 ? '+' : ''}${stock.change_rate.toFixed(2)}%`}
        </span>
      </p>
      <p className="mb-2 mt-3 text-xs font-semibold text-slate-500">일봉 · 최근 90거래일</p>
      {!ready && <div className="h-40 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />}
      {ready && candles?.length > 1 && <Candles candles={candles} market={stock.market} />}
      {ready && error && <p role="alert" className="py-10 text-center text-sm text-slate-600">{error}</p>}
      <p className="mt-3 text-xs text-slate-500">눌러서 상세 화면(AI 종합 분석 포함)을 열 수 있어요.</p>
    </div>
  );
}
