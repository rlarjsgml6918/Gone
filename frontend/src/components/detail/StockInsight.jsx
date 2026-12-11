import React from 'react';

const sign = (v) => (v == null ? '-' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`);
const tone = (v) => (v > 0 ? 'text-up-600' : v < 0 ? 'text-down-600' : 'text-slate-700');

/** 뉴스 뒤 0~20거래일 평균 흐름 (0선 = 뉴스 전날 종가) */
function Spark({ path, label }) {
  if (!path?.length) return null;
  const lo = Math.min(0, ...path), hi = Math.max(0, ...path), span = hi - lo || 1;
  const y = (v) => 30 - ((v - lo) / span) * 28;
  const pts = path.map((v, i) => `${(i / (path.length - 1)) * 118 + 1},${y(v)}`).join(' ');
  return (
    <svg viewBox="0 0 120 32" className="h-8 w-28 shrink-0" role="img" aria-label={`${label} 뉴스 뒤 20거래일 평균 흐름, 20일 뒤 ${sign(path[path.length - 1])}`}>
      <line x1="0" x2="120" y1={y(0)} y2={y(0)} className="stroke-slate-300" strokeDasharray="2 2" />
      <polyline points={pts} fill="none" strokeWidth="1.5" className={path[path.length - 1] >= 0 ? 'stroke-up-600' : 'stroke-down-600'} />
    </svg>
  );
}

function StatLine({ who, s }) {
  if (!s?.count) return <p className="text-xs text-slate-500">{who}: 기록 없음</p>;
  return (
    <div className="flex items-start gap-3">
      <Spark path={s.path} label={who} />
      <div className="min-w-0 text-xs">
        <p className="tabular-nums text-slate-700">
          <b className="text-slate-900">{who}</b> {s.count}번 · 당일 <span className={tone(s.d0)}>{sign(s.d0)}</span>
          {' '}· 5일 <span className={tone(s.d5)}>{sign(s.d5)}</span> · 20일 <span className={tone(s.d20)}>{sign(s.d20)}</span>
          <span className="text-slate-500"> (평소 {sign(s.baseline20)})</span>
        </p>
        <p className="mt-0.5 text-slate-600">{s.timing.text}</p>
      </div>
    </div>
  );
}

/** 최근 30일 뉴스를 유형 표시와 함께 */
export function InsightRecent({ d }) {
  if (!d.recent.length) return <p className="mt-2 text-xs text-slate-500">계약·실적 같은 유형으로 잡히는 최근 30일 뉴스는 없어요.</p>;
  return (
    <ul className="mt-2 space-y-1 text-sm text-slate-800">
      {d.recent.map((r, i) => (
        <li key={i}><span className="mr-1 rounded bg-slate-100 px-1.5 text-[11px] font-semibold text-slate-700">{r.label}</span>
          {r.url ? <a href={r.url} target="_blank" rel="noopener noreferrer" className="hover:underline">{r.title}<span className="sr-only"> (새 탭)</span></a> : r.title}
          <span className="ml-1 text-xs tabular-nums text-slate-500">{r.date}</span></li>
      ))}
    </ul>
  );
}

/** 뉴스 유형별 과거 반응: 이 종목 vs 전체 종목 */
export function InsightTypes({ d }) {
  return (
    <>
      {d.types.length ? (
        <ul className="space-y-3">
          {d.types.map((t) => (
            <li key={t.id} className="rounded-lg bg-slate-50 p-3">
              <p className="mb-1.5 text-sm font-semibold text-slate-900">{t.label}</p>
              <div className="space-y-2">
                <StatLine who="이 종목" s={t.mine} />
                <StatLine who={`전체 ${d.pooled_stocks}개 종목`} s={t.pooled} />
              </div>
            </li>
          ))}
        </ul>
      ) : <p className="text-sm text-slate-600">유형이 잡히는 기사가 아직 없어요.</p>}
      <p className="mt-2 text-[11px] text-slate-500">지난 18개월 기사를 유형별로 나눠 뉴스 전날 종가를 0으로 보고 평균을 냈어요. 표본이 적거나 차이가 우연한 흔들림 안쪽이면 '뚜렷하지 않음'으로 나와요. 전체 종목 기록은 분석할수록 쌓여요.</p>
    </>
  );
}

/** 언제 들어가는 게 나았나 + 사자 vs 팔자 + 투자 대가 관점 */
export function InsightDebate({ d }) {
  return (
    <div className="space-y-3">
      {d.ai_error && <p className="text-xs text-amber-800">{d.ai_error}</p>}
      {d.ai && (
        <>
          {d.ai.timing && (
            <div className="rounded-lg border border-violet-500/40 bg-violet-500/10 p-3">
              <h5 className="text-xs font-bold text-violet-500">언제 들어가는 게 과거엔 나았나</h5>
              <p className="mt-1 text-sm leading-relaxed text-slate-800">{d.ai.timing}</p>
            </div>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <h5 className="text-xs font-bold text-up-600">사자는 쪽</h5>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-800">{d.ai.bull.map((x, i) => <li key={i}>{x}</li>)}</ul>
            </div>
            <div>
              <h5 className="text-xs font-bold text-down-600">팔자는 쪽</h5>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-800">{d.ai.bear.map((x, i) => <li key={i}>{x}</li>)}</ul>
            </div>
          </div>
          {d.ai.judge.reason && (
            <p className="text-sm text-slate-800"><b>판정: {{ bull: '사자는 쪽 근거가 더 탄탄', bear: '팔자는 쪽 근거가 더 탄탄', even: '팽팽' }[d.ai.judge.side]}</b> · {d.ai.judge.reason}</p>
          )}
          {d.ai.legends.length > 0 && (
            <div>
              <h5 className="text-xs font-bold text-slate-600">투자 대가라면</h5>
              <ul className="mt-1 space-y-1 text-sm text-slate-800">
                {d.ai.legends.map((l) => <li key={l.id}><b>{l.name.replace(/\s*스타일.*$/, '')}</b>: {l.view}</li>)}
              </ul>
            </div>
          )}
        </>
      )}
      {!d.legends.length && <p className="text-xs text-slate-500">투자 대가 헬퍼에서 대가를 켜 두면 그 사람 관점도 같이 보여 줘요.</p>}
    </div>
  );
}
