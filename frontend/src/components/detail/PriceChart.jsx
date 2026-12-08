import React, { useMemo } from 'react';
import {
  Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { formatPrice, formatChange, changeTone, TONE_COLOR } from '../../utils/format';

const PERIOD_LABEL = { '1d': '1일', '5d': '5일', '1m': '1개월', '6m': '6개월', ytd: '연초 이후', '1y': '1년' };

// x축 눈금 표시 형식
function tickLabel(time, period) {
  if (!time) return '';
  const [date, clock] = time.split(' ');
  const [y, m, d] = date.split('-');
  if (period === '1d') return clock;
  if (period === '5d' || period === '1m') return `${Number(m)}/${Number(d)}`;
  return `${y.slice(2)}.${m}`;
}

function ChartTooltip({ active, payload, market, baseline }) {
  if (!active || !payload?.length) return null;
  const { time, price } = payload[0].payload;
  const diff = baseline ? ((price - baseline) / baseline) * 100 : null;
  const tone = changeTone(diff);
  return (
    <div className="rounded-lg bg-white/95 shadow-lg border border-slate-200 px-3 py-2 text-sm">
      <div className="font-bold text-slate-900">{formatPrice(price, market)}</div>
      {diff != null && (
        <div className="text-xs font-semibold" style={{ color: TONE_COLOR[tone] }}>
          {formatChange(diff)}
        </div>
      )}
      <div className="text-xs text-slate-500 mt-0.5">{time}</div>
    </div>
  );
}

export function PriceChart({ series, period, market, baseline, baselineLabel }) {
  const { color, domain, step } = useMemo(() => {
    if (!series?.length) return { color: TONE_COLOR.neutral, domain: ['auto', 'auto'], step: null };
    const last = series[series.length - 1].price;
    const ref = baseline ?? series[0].price;
    const prices = series.map((p) => p.price).concat(baseline != null ? [baseline] : []);
    const min = Math.min(...prices);
    const max = Math.max(...prices);
    const pad = (max - min) * 0.08 || max * 0.01;
    // 눈금이 1·2·5 단위의 깔끔한 숫자가 되도록 위아래를 반올림
    const rough = (max - min + pad * 2) / 4;
    const mag = 10 ** Math.floor(Math.log10(rough));
    const step = [1, 2, 5, 10].map((k) => k * mag).find((s) => s >= rough);
    return {
      color: TONE_COLOR[changeTone(last - ref)],
      domain: [Math.floor((min - pad) / step) * step, Math.ceil((max + pad) / step) * step],
      step,
    };
  }, [series, baseline]);

  if (!series?.length) {
    return (
      <div className="h-72 flex items-center justify-center rounded-xl bg-slate-50 text-slate-500 text-sm">
        이 기간의 차트 데이터를 불러올 수 없습니다.
      </div>
    );
  }

  const gradientId = `price-fill-${period}`;

  // 화면 낭독기용 차트 요약 (그래프를 볼 수 없어도 흐름을 알 수 있게)
  const prices = series.map((p) => p.price);
  const first = series[0];
  const last = series[series.length - 1];
  const periodChange = first.price ? ((last.price - first.price) / first.price) * 100 : null;
  const summary =
    `${PERIOD_LABEL[period] || ''} 주가 차트. ${first.time}부터 ${last.time}까지 ` +
    `${formatPrice(first.price, market)}에서 ${formatPrice(last.price, market)}로 ${formatChange(periodChange)} 변동. ` +
    `최고 ${formatPrice(Math.max(...prices), market)}, 최저 ${formatPrice(Math.min(...prices), market)}.`;

  return (
    <div className="h-72 w-full" role="img" aria-label={summary}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={series} margin={{ top: 10, right: 4, left: 4, bottom: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.22} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
          <XAxis
            dataKey="time"
            tickFormatter={(t) => tickLabel(t, period)}
            tick={{ fontSize: 11, fill: 'var(--chart-text)' }}
            axisLine={false}
            tickLine={false}
            minTickGap={40}
          />
          <YAxis
            domain={domain}
            ticks={step ? Array.from({ length: Math.round((domain[1] - domain[0]) / step) + 1 }, (_, i) => domain[0] + i * step) : undefined}
            orientation="right"
            tick={{ fontSize: 11, fill: 'var(--chart-text)' }}
            axisLine={false}
            tickLine={false}
            width={market === 'US' ? 56 : 72}
            tickFormatter={(v) => (market === 'US' ? `$${v.toFixed(step && step < 1 ? 2 : 0)}` : Math.round(v).toLocaleString('ko-KR'))}
          />
          {baseline != null && (
            <ReferenceLine
              y={baseline}
              stroke="var(--chart-axis)"
              strokeDasharray="4 4"
              label={{
                value: `${baselineLabel} ${formatPrice(baseline, market)}`,
                position: 'insideBottomLeft',
                fontSize: 11,
                fill: 'var(--chart-text)',
              }}
            />
          )}
          <Tooltip
            content={<ChartTooltip market={market} baseline={baseline} />}
            cursor={{ stroke: 'var(--chart-axis)', strokeWidth: 1 }}
          />
          <Area
            type="monotone"
            dataKey="price"
            stroke={color}
            strokeWidth={2}
            fill={`url(#${gradientId})`}
            dot={false}
            activeDot={{ r: 4, strokeWidth: 0, fill: color }}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
