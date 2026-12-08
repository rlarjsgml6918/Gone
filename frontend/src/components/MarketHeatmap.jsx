import React, { useEffect, useMemo, useRef, useState } from 'react';
import { squarify } from '../utils/treemap';
import { formatChange } from '../utils/format';

// 등락률 → 블록 색 (설정의 상승·하락 색을 따라감: 기본 상승 빨강, 하락 파랑). 흰 글자와 어울리게 어둡게 섞음
const BUCKETS = [
  { max: -2, color: 'color-mix(in srgb, var(--down) 72%, #000)', label: '강한 하락' },     // <= -2%  진한 하락색
  { max: -0.1, color: 'color-mix(in srgb, var(--down) 36%, #0f172a)', label: '약한 하락' },   // -2% ~ -0.1%  어두운 하락색
  { max: 0.1, color: '#334155', label: '보합' },          // 0% 부근  다크 그레이
  { max: 2, color: 'color-mix(in srgb, var(--up) 36%, #0f172a)', label: '약한 상승' },       // +0.1% ~ +2%  어두운 상승색
  { max: Infinity, color: 'color-mix(in srgb, var(--up) 72%, #000)', label: '강한 상승' }, // >= +2%  진한 상승색
];

function bucketOf(rate) {
  if (rate == null || Number.isNaN(rate)) return { color: '#475569', label: '정보 없음' };
  if (rate <= -2) return BUCKETS[0];
  if (rate <= -0.1) return BUCKETS[1];
  if (rate < 0.1) return BUCKETS[2];
  if (rate < 2) return BUCKETS[3];
  return BUCKETS[4];
}

function chipTone(rate) {
  if (rate == null) return 'text-slate-600';
  if (rate >= 0.1) return 'text-up-600';
  if (rate <= -0.1) return 'text-down-700';
  return 'text-slate-600';
}

const nf = new Intl.NumberFormat('ko-KR');
const MIN_SHARE = 1.2; // 비중이 아주 작은 업종도 블록이 보이도록 최소 비중(%) 보정

// 컨테이너 크기를 따라가는 훅 (트리맵은 실제 px 크기로 배치해야 블록이 정사각형에 가까움)
function useSize(ref) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  useEffect(() => {
    if (!ref.current) return undefined;
    const ro = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width: Math.round(width), height: Math.round(height) });
    });
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}

export function MarketHeatmap({ heatmap, loading, error, stale }) {
  const [market, setMarket] = useState('domestic');
  const [selected, setSelected] = useState(null); // 선택한 업종 이름 (null = 전체)
  const [tip, setTip] = useState(null); // { sector, x, y }
  const boxRef = useRef(null);
  const { width, height } = useSize(boxRef);

  const data = heatmap?.[market];
  const sectors = useMemo(() => data?.sectors ?? [], [data]);

  const rects = useMemo(() => {
    if (!sectors.length || !width || !height) return [];
    const items = sectors
      .map((s) => ({ ...s, value: Math.max(s.weight ?? 0, MIN_SHARE) }))
      .sort((a, b) => b.value - a.value);
    return squarify(items, width, height);
  }, [sectors, width, height]);

  const switchMarket = (m) => {
    setMarket(m);
    setSelected(null);
    setTip(null);
  };

  const showTip = (sector, el) => {
    const box = boxRef.current.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    setTip({ sector, x: r.left - box.left + r.width / 2, y: r.top - box.top + r.height / 2 });
  };

  return (
    <section aria-labelledby="heatmap-title" className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 min-w-0">
      {/* 제목 + 국내/미국 전환 */}
      <div className="flex items-center justify-between gap-3 mb-3">
        <div className="min-w-0">
          <h3 id="heatmap-title" className="text-lg font-bold text-slate-900">증시 현황</h3>
          <p className="text-xs text-slate-500">
            업종별 등락률 · 블록 크기는 시가총액 비중
            {stale && <span className="ml-1 text-amber-700">(갱신 지연 중)</span>}
          </p>
        </div>
        <div className="shrink-0 inline-flex rounded-lg bg-slate-100 p-1" role="group" aria-label="시장 선택">
          {[['domestic', '국내'], ['us', '미국']].map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={market === value}
              onClick={() => switchMarket(value)}
              className={`px-3 py-1 rounded-md text-sm font-semibold transition-colors cursor-pointer ${
                market === value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* 업종 칩 */}
      <div className="flex gap-1.5 overflow-x-auto pb-1.5 -mx-1 px-1 mb-2 [scrollbar-width:thin]" role="group" aria-label="업종 선택">
        <button
          type="button"
          aria-pressed={selected === null}
          onClick={() => setSelected(null)}
          className={`shrink-0 rounded-full border px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
            selected === null ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-200 text-slate-700 hover:bg-slate-50'
          }`}
        >
          전체
        </button>
        {sectors.map((s) => (
          <button
            key={s.name}
            type="button"
            aria-pressed={selected === s.name}
            onClick={() => setSelected(selected === s.name ? null : s.name)}
            className={`shrink-0 rounded-full border px-3 py-1 text-xs font-semibold whitespace-nowrap transition-colors cursor-pointer ${
              selected === s.name ? 'border-slate-900 bg-slate-50' : 'border-slate-200 hover:bg-slate-50'
            }`}
          >
            <span className="text-slate-800">{s.name}</span>{' '}
            <span className={`tabular-nums ${chipTone(s.change_rate)}`}>{formatChange(s.change_rate)}</span>
          </button>
        ))}
      </div>

      {/* 트리맵 */}
      <div
        ref={boxRef}
        className="relative h-72 sm:h-80 rounded-xl overflow-hidden bg-slate-800"
        onMouseLeave={() => setTip(null)}
      >
        {loading && !data && <div className="absolute inset-0 animate-pulse bg-slate-200" aria-hidden="true" />}
        {!loading && !data && (
          <div role="alert" className="absolute inset-0 flex items-center justify-center bg-slate-50 text-sm text-slate-600 px-4 text-center">
            {error || '증시 현황을 불러오지 못했어요. 잠시 후 새로고침해 주세요.'}
          </div>
        )}
        {rects.map((r) => {
          const b = bucketOf(r.change_rate);
          const dim = selected && selected !== r.name;
          const roomy = r.w > 84 && r.h > 46;
          const tiny = r.w < 44 || r.h < 28;
          return (
            <button
              key={r.name}
              type="button"
              aria-label={`${r.name} ${formatChange(r.change_rate)}, 비중 ${r.weight ?? '—'}%`}
              aria-pressed={selected === r.name}
              onClick={() => setSelected(selected === r.name ? null : r.name)}
              onMouseEnter={(e) => showTip(r, e.currentTarget)}
              onFocus={(e) => showTip(r, e.currentTarget)}
              onBlur={() => setTip(null)}
              style={{ left: r.x, top: r.y, width: r.w, height: r.h, backgroundColor: b.color }}
              className={`absolute border border-slate-900/60 text-white text-left p-2 overflow-hidden cursor-pointer transition-opacity focus-visible:outline-2 focus-visible:outline-offset-[-3px] focus-visible:outline-white ${
                dim ? 'opacity-55' : 'opacity-100 hover:brightness-110'
              }`}
            >
              {!tiny && (
                <span className="flex h-full flex-col items-center justify-center text-center leading-tight">
                  {/* 업종명은 띄어쓰기 없는 긴 단어가 많아 블록 안에서는 글자 단위 줄바꿈 허용 */}
                  <span className={`font-semibold ${roomy ? 'text-sm' : 'text-[11px]'} line-clamp-2 break-all`}>{r.name}</span>
                  <span className={`tabular-nums font-bold ${roomy ? 'text-base' : 'text-[11px]'}`}>{formatChange(r.change_rate)}</span>
                </span>
              )}
            </button>
          );
        })}

        {tip && (
          <div
            role="tooltip"
            className="pointer-events-none absolute z-10 w-52 -translate-x-1/2 -translate-y-full rounded-lg bg-white px-3 py-2 text-xs text-slate-700 shadow-xl ring-1 ring-slate-200"
            style={{
              left: Math.min(Math.max(tip.x, 108), width - 108),
              top: Math.max(tip.y, 96),
            }}
          >
            <div className="font-bold text-slate-900 text-sm">{tip.sector.name}</div>
            <div className={`font-bold tabular-nums ${chipTone(tip.sector.change_rate)}`}>{formatChange(tip.sector.change_rate)}</div>
            <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 tabular-nums">
              <dt className="text-slate-500">비중</dt><dd>{tip.sector.weight != null ? `${tip.sector.weight}%` : '—'}</dd>
              <dt className="text-slate-500">시가총액</dt><dd>{tip.sector.market_cap_text || '—'}</dd>
              <dt className="text-slate-500">상승·보합·하락</dt>
              <dd>
                <span className="text-up-600">{tip.sector.advancing}</span> ·{' '}
                <span className="text-slate-600">{tip.sector.unchanged}</span> ·{' '}
                <span className="text-violet-300">{tip.sector.declining}</span>
              </dd>
            </dl>
            {tip.sector.tickers && <div className="mt-1 text-slate-500" translate="no">{tip.sector.tickers.join(' · ')}</div>}
          </div>
        )}
      </div>

      {/* 범례 + 종목 수 */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
        <div className="flex items-center gap-2 text-[11px] text-slate-500 tabular-nums" aria-label="색상 범례: 왼쪽 -5% 하락(파랑)부터 오른쪽 +5% 상승(빨강)까지">
          <span>-5%</span>
          <span
            className="h-2.5 w-36 sm:w-48 rounded-full"
            style={{ background: `linear-gradient(90deg, ${BUCKETS[0].color}, ${BUCKETS[1].color} 35%, ${BUCKETS[2].color} 50%, ${BUCKETS[3].color} 65%, ${BUCKETS[4].color})` }}
            aria-hidden="true"
          />
          <span>+5%</span>
        </div>
        {data && (
          <p className="text-xs text-slate-600 tabular-nums">
            <span className="text-down-700 font-semibold">하락 {nf.format(data.declining)}</span>
            <span className="mx-1.5 text-slate-300" aria-hidden="true">|</span>
            <span className="font-semibold">보합 {nf.format(data.unchanged)}</span>
            <span className="mx-1.5 text-slate-300" aria-hidden="true">|</span>
            <span className="text-up-600 font-semibold">상승 {nf.format(data.advancing)}</span>
            <span className="ml-1.5 text-slate-500">종목 · {data.count_scope}</span>
          </p>
        )}
      </div>
    </section>
  );
}
