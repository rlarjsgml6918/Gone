import React from 'react';

/** 추천 카드에 붙는 '전문가 스타일 합격' 배지 (켜 둔 스타일을 모두 통과했다는 표시) */
export function StyleBadges({ results }) {
  if (!results?.length) return null;
  return (
    <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="통과한 투자 스타일">
      {results.map((r) => (
        <li key={r.id} className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-800"
            title={`${r.name}: 기준 ${r.counted}개 중 ${r.passed}개 통과, 미달 없음`}>
          <span aria-hidden="true">✓</span>{r.name.replace(' 스타일', '')} 합격
        </li>
      ))}
    </ul>
  );
}

/** 켜 둔 스타일로 거른 결과 요약. 하나도 통과하지 못했을 때는 왜 그런지, 가장 가까웠던 종목은 무엇이 모자랐는지 알려 줌 */
export function StyleGateNote({ gate, emptyLabel = '추천' }) {
  if (!gate) return null;
  const names = gate.styles.map((s) => s.name).join(' · ');
  const none = gate.passed === 0;
  return (
    <div role="status" className={`mt-3 rounded-xl border px-4 py-3 text-sm leading-relaxed ${none ? 'border-slate-300 bg-slate-50 text-slate-800' : 'border-emerald-200 bg-emerald-50/60 text-emerald-900'}`}>
      <p>
        <b>🧑‍🏫 전문가 스타일 점검</b> ({names}) — 후보 {gate.pool}개 중 <b>{gate.passed}개</b>가 켜 둔 스타일을 모두, 미달 기준 없이 통과했어요.
      </p>
      {none && (
        <>
          <p className="mt-1">지금은 조건을 모두 채운 {emptyLabel} 종목이 없어요. 억지로 채우지 않고 비워 뒀어요.</p>
          {gate.near_miss?.length > 0 && (
            <div className="mt-2">
              <p className="text-xs font-bold text-slate-600">가장 가까웠던 종목</p>
              <ul className="mt-1 space-y-1 text-xs text-slate-700">
                {gate.near_miss.map((n) => (
                  <li key={n.ticker}>
                    <b className="text-slate-900">{n.name}</b>
                    <span className="text-slate-500"> · 기준 통과율 {Math.round((n.pass_ratio ?? 0) * 100)}%</span>
                    {n.missing?.length > 0 && <span> — 모자란 점: {n.missing.join(' / ')}</span>}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className="mt-2 text-xs text-slate-600">더 많이 보고 싶다면 <b>더보기 ▸ 투자 스타일 헬퍼</b>에서 스타일을 줄이거나 꺼 보세요.</p>
        </>
      )}
      <p className="mt-1.5 text-[11px] text-slate-500">&lsquo;합격&rsquo;은 숫자 기준을 채웠다는 뜻이지, 오를 거라는 보장이 아니에요.</p>
    </div>
  );
}
