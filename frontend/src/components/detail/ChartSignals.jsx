import React from 'react';
import { SignalBadges } from '../SignalBadges';
import { formatPrice } from '../../utils/format';

// RSI 막대: 30 미만 과매도(파랑), 70 초과 과열(빨강) 구간 표시
function RsiMeter({ value }) {
  if (value == null) return <span className="text-slate-500">—</span>;
  const zone = value < 30 ? '과매도 구간' : value > 70 ? '과열 구간' : '중립 구간';
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-lg font-bold tabular-nums text-slate-900">{value.toFixed(1)}</span>
        <span className="text-xs text-slate-500">{zone}</span>
      </div>
      <div
        className="relative mt-1.5 h-2 rounded-full bg-gradient-to-r from-blue-200 via-slate-200 to-red-200"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(value)}
        aria-label={`RSI ${value.toFixed(1)}, ${zone}`}
      >
        <span className="absolute inset-y-0 left-[30%] w-px bg-slate-400" aria-hidden="true" />
        <span className="absolute inset-y-0 left-[70%] w-px bg-slate-400" aria-hidden="true" />
        <span
          className="absolute -top-1 h-4 w-1.5 -translate-x-1/2 rounded-full bg-slate-900"
          style={{ left: `${Math.min(Math.max(value, 0), 100)}%` }}
          aria-hidden="true"
        />
      </div>
      {/* 눈금 글자를 막대의 30%·70% 위치에 정확히 맞춤 */}
      <div className="relative mt-1 h-3 text-[10px] text-slate-500 tabular-nums" aria-hidden="true">
        <span className="absolute left-0">0</span>
        <span className="absolute left-[30%] -translate-x-1/2">30</span>
        <span className="absolute left-[70%] -translate-x-1/2">70</span>
        <span className="absolute right-0">100</span>
      </div>
    </div>
  );
}

export function ChartSignals({ data, rules, market }) {
  if (!data) return null;
  const matched = data.signals || [];

  return (
    <section aria-labelledby="chart-signals-title" className="mt-5 rounded-xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-3">
        <h3 id="chart-signals-title" className="font-bold text-slate-900">차트 신호</h3>
        {data.close_date && <span className="text-xs text-slate-500 tabular-nums">{data.close_date} 종가 기준 (완성된 일봉)</span>}
      </div>

      {!data.available ? (
        <p className="text-sm text-slate-600">{data.reason || '차트 신호를 계산하지 못했어요.'}</p>
      ) : (
        <>
          {matched.length > 0 ? (
            <ul className="space-y-2 mb-4">
              {matched.map((s) => (
                <li key={s.key} className="flex flex-col gap-1 sm:flex-row sm:items-start sm:gap-3">
                  <SignalBadges signals={[s]} size="md" />
                  <p className="text-sm text-slate-700 leading-relaxed">{s.desc}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mb-4 text-sm text-slate-600">지금은 5가지 신호 조건 중 맞는 것이 없어요.</p>
          )}

          <dl className="grid gap-4 sm:grid-cols-3">
            <div>
              <dt className="text-xs text-slate-500 mb-1">RSI (14일)</dt>
              <dd><RsiMeter value={data.rsi} /></dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500 mb-1">20일 이동평균</dt>
              <dd className="tabular-nums">
                <span className="text-lg font-bold text-slate-900">{formatPrice(data.ma20, market)}</span>
                <span className={`ml-2 text-xs font-semibold ${data.above_ma20 ? 'text-red-600' : 'text-blue-700'}`}>
                  종가가 {data.above_ma20 ? '위' : '아래'}
                </span>
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500 mb-1">직전 20거래일 최고 종가</dt>
              <dd className="text-lg font-bold text-slate-900 tabular-nums">{formatPrice(data.high20, market)}</dd>
            </div>
          </dl>
        </>
      )}

      {rules?.length > 0 && (
        <details className="mt-4 text-sm group">
          <summary className="cursor-pointer text-slate-600 hover:text-slate-900 font-medium select-none">신호 판정 기준 보기</summary>
          <ul className="mt-2 space-y-1.5 text-slate-700">
            {rules.map((r) => (
              <li key={r.key}>
                <span className="font-semibold">{r.label}</span> — {r.desc}
              </li>
            ))}
          </ul>
        </details>
      )}

      <p className="mt-3 text-[11px] text-slate-500">
        신호는 조건에 맞는 차트라는 뜻일 뿐, 매수 추천이 아니에요. 판정 규칙: day-trader-skill trader-scanner (MIT).
      </p>
    </section>
  );
}
