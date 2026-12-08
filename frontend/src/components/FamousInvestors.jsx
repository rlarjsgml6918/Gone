import React, { useEffect, useState } from 'react';
import { fetchFamousInvestors } from '../api';

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', notation: 'compact', maximumFractionDigits: 1 });
const quarter = (iso) => (iso ? `${iso.slice(0, 4)}년 ${Math.ceil(Number(iso.slice(5, 7)) / 3)}분기` : '');
// 'APPLE INC' → 'Apple Inc' (공시 원문은 대문자라 읽기 어려움)
const titleCase = (s) => s.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase());

// 매수 계열 빨강 / 매도 계열 파랑 (국내 증권 앱 관례)
const KIND_STYLE = {
  new: 'bg-up-50 text-up-700 border-up-200',
  add: 'bg-up-50 text-up-700 border-up-200',
  reduce: 'bg-blue-50 text-violet-300 border-blue-200',
  exit: 'bg-blue-50 text-violet-300 border-blue-200',
};

function Stock({ item, onSelectStock }) {
  if (!item.ticker) return <span className="min-w-0 truncate text-slate-800" title={item.name}>{titleCase(item.name)}</span>;
  return (
    <span className="min-w-0 truncate">
      <button
        type="button"
        onClick={() => onSelectStock?.({ ticker: item.ticker, name: item.ticker })}
        translate="no"
        className="font-mono font-bold text-slate-900 hover:text-violet-300 hover:underline underline-offset-2 cursor-pointer"
        aria-label={`${item.ticker} 상세 보기`}
      >
        {item.ticker}
      </button>
      {item.name && <span className="ml-1.5 text-xs text-slate-500" title={item.name}>{titleCase(item.name)}</span>}
    </span>
  );
}

function InvestorCard({ inv, onSelectStock }) {
  return (
    <li className="rounded-xl border border-slate-200 p-3.5 min-w-0">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-semibold text-slate-900 truncate">{inv.name}</p>
          <p className="text-xs text-slate-500 truncate">{inv.firm}</p>
        </div>
        <a href={inv.url} target="_blank" rel="noopener noreferrer" className="shrink-0 text-xs font-medium text-violet-300 hover:underline">
          SEC 원문<span className="sr-only"> ({inv.name}, 새 탭)</span> ↗
        </a>
      </div>
      <p className="mt-1 text-xs text-slate-600">{inv.style}</p>
      <p className="mt-1 text-[11px] text-slate-500 tabular-nums">
        {quarter(inv.report_date)} 말 기준 · {inv.filed} 공시 · {inv.holding_count}종목 · {usd.format(inv.total_value)}
      </p>

      {inv.changes.length > 0 && (
        <div className="mt-2.5">
          <h5 className="text-[11px] font-semibold text-slate-600 mb-1">직전 분기 대비 큰 변화</h5>
          <ul className="divide-y divide-slate-100">
            {inv.changes.slice(0, 4).map((c) => (
              <li key={c.cusip} className="py-1.5 flex items-center gap-2 text-sm min-w-0">
                <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[11px] font-bold ${KIND_STYLE[c.kind]}`}>{c.kind_ko}</span>
                <span className="flex min-w-0 flex-1"><Stock item={c} onSelectStock={onSelectStock} /></span>
                <span className="shrink-0 text-right text-xs tabular-nums text-slate-600">
                  {c.change_pct != null && c.kind !== 'exit' ? `${c.change_pct > 0 ? '+' : ''}${c.change_pct}%` : ''}
                  {c.kind !== 'exit' && <span className="block text-[11px] text-slate-500">{usd.format(c.value)}</span>}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-2.5">
        <h5 className="text-[11px] font-semibold text-slate-600 mb-1">많이 보유한 종목</h5>
        <ul className="flex flex-wrap gap-1.5">
          {inv.top_holdings.slice(0, 3).map((h) => (
            <li key={h.cusip} className="inline-flex items-center gap-1 rounded-md bg-slate-50 px-2 py-1 text-xs">
              <Stock item={{ ...h, name: h.ticker ? '' : h.name }} onSelectStock={onSelectStock} />
              <span className="text-slate-500 tabular-nums">{h.weight}%</span>
            </li>
          ))}
        </ul>
      </div>
    </li>
  );
}

/** 유명 투자자 13F 보유 현황 (의원 거래 위젯의 두 번째 탭) */
export function FamousInvestors({ onSelectStock }) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    const ctrl = new AbortController();
    fetchFamousInvestors(ctrl.signal)
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ data: null, loading: false, error: e.message }));
    return () => ctrl.abort();
  }, []);

  const { data, loading, error } = state;
  const list = data?.investors ?? [];
  const visible = showAll ? list : list.slice(0, 6);

  if (loading) {
    return (
      <div aria-busy="true">
        <p className="mb-3 text-sm text-slate-600">SEC 공시를 불러오는 중이에요… 처음에는 30초 정도 걸릴 수 있어요.</p>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
          {[0, 1, 2].map((i) => <div key={i} className="h-48 rounded-xl bg-slate-100 animate-pulse" />)}
        </div>
      </div>
    );
  }
  if (error || !list.length) {
    return <p role="alert" className="py-8 text-center text-sm text-slate-600">유명 투자자 공시를 불러오지 못했어요. 잠시 후 새로고침해 주세요.</p>;
  }

  return (
    <>
      <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {visible.map((inv) => <InvestorCard key={inv.key} inv={inv} onSelectStock={onSelectStock} />)}
      </ul>
      {list.length > 6 && (
        <button
          type="button"
          onClick={() => setShowAll((v) => !v)}
          aria-expanded={showAll}
          className="mt-3 w-full rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          {showAll ? '접기' : `투자자 ${list.length - 6}명 더 보기`}
        </button>
      )}
      {data.excluded?.length > 0 && (
        <p className="mt-2 text-[11px] text-slate-500">
          제외: {data.excluded.map((x) => `${x.name}(${x.reason})`).join(', ')}
        </p>
      )}
      <p className="mt-3 text-[11px] text-slate-500 leading-relaxed">
        운용자산 1억 달러 이상 투자사가 분기마다 내는 SEC 13F 공시 기준이에요. 분기 말 보유 현황이 최대 45일 늦게 공개되고,
        매수 포지션만 나오며 사고판 이유는 공시에 없어요. 본인이 아닌 회사 단위 공시라 이미 팔았을 수도 있어요. 매수 추천이 아니에요.
      </p>
    </>
  );
}
