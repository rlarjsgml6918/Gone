import React, { useEffect, useState } from 'react';
import { fetchCongressTrades } from '../api';
import { FamousInvestors } from './FamousInvestors';

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', notation: 'compact', maximumFractionDigits: 1 });
const amountRange = (lo, hi) => (lo == null ? '금액 미상' : hi == null ? `${usd.format(lo)} 이상` : `${usd.format(lo)}–${usd.format(hi)}`);
const shortDate = (iso) => (iso ? `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}` : '—');

// 매수 빨강 / 매도 파랑 (국내 증권 앱 관례)
function TradeType({ type, label }) {
  const cls = type === 'P'
    ? 'bg-up-50 text-up-700 border-up-200'
    : type?.startsWith('S') ? 'bg-blue-50 text-violet-300 border-blue-200' : 'bg-slate-100 text-slate-700 border-slate-200';
  return <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[11px] font-bold ${cls}`}>{label}</span>;
}

function TickerButton({ ticker, onSelect, className = '' }) {
  return (
    <button
      type="button"
      onClick={() => onSelect?.({ ticker, name: ticker })}
      translate="no"
      className={`font-mono font-bold text-slate-900 hover:text-violet-300 hover:underline underline-offset-2 cursor-pointer ${className}`}
      aria-label={`${ticker} 상세 보기`}
    >
      {ticker}
    </button>
  );
}

const PREVIEW = 3;      // 의원별로 처음 보여줄 거래 수
const FIRST_FILINGS = 6;

function FilingCard({ filing, onSelectStock }) {
  const [open, setOpen] = useState(false);
  const shown = open ? filing.trades : filing.trades.slice(0, PREVIEW);
  const more = filing.trades.length - PREVIEW;

  return (
    <li className="rounded-xl border border-slate-200 p-3.5 min-w-0">
      <div className="flex items-start justify-between gap-2 mb-2">
        <div className="min-w-0">
          <p className="font-semibold text-slate-900 truncate">{filing.member}</p>
          <p className="text-xs text-slate-500 tabular-nums">{filing.district} · {filing.filed} 공시</p>
        </div>
        <a
          href={filing.url}
          target="_blank"
          rel="noopener noreferrer"
          className="shrink-0 text-xs font-medium text-violet-300 hover:underline"
        >
          원문 PDF<span className="sr-only"> ({filing.member}, 새 탭)</span> ↗
        </a>
      </div>

      {!filing.parsed ? (
        <p className="text-xs text-slate-500">거래 내역을 읽지 못했어요. 원문 PDF에서 확인해 주세요.</p>
      ) : filing.trades.length === 0 ? (
        <p className="text-xs text-slate-500">종목 코드가 있는 주식 거래가 없어요 (채권·펀드 등).</p>
      ) : (
        <>
          <ul className={`divide-y divide-slate-100 ${open ? 'max-h-72 overflow-y-auto pr-1' : ''}`}>
            {shown.map((t, i) => (
              <li key={`${t.ticker}-${t.date}-${i}`} className="py-1.5 flex items-center gap-2 text-sm min-w-0">
                <TradeType type={t.type} label={t.type_ko} />
                <TickerButton ticker={t.ticker} onSelect={onSelectStock} />
                <span className="min-w-0 flex-1 truncate text-xs text-slate-500" title={t.asset}>
                  {t.asset}{t.option ? ` · ${t.option.kind === 'call' ? '콜' : '풋'}옵션` : ''}
                </span>
                <span className="shrink-0 text-right text-xs tabular-nums text-slate-700">
                  {amountRange(t.amount_low, t.amount_high)}
                  <span className="block text-[11px] text-slate-500">
                    {shortDate(t.date)} 거래 · {t.owner_ko}
                    {t.late && <span className="ml-1 font-semibold text-amber-700">늦은 공시</span>}
                  </span>
                </span>
              </li>
            ))}
          </ul>
          {more > 0 && (
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              aria-expanded={open}
              className="mt-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 cursor-pointer"
            >
              {open ? '접기' : `거래 ${more}건 더 보기`}
            </button>
          )}
        </>
      )}
    </li>
  );
}

/** 미국 하원의원 주식 거래 공시 위젯 (trader-pelosi 파서 기반) */
export function CongressTradesWidget({ onSelectStock }) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const [showAll, setShowAll] = useState(false);
  const [tab, setTab] = useState('congress'); // congress: 의원 거래 | investors: 유명 투자자

  useEffect(() => {
    const ctrl = new AbortController();
    fetchCongressTrades(ctrl.signal)
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ data: null, loading: false, error: e.message }));
    return () => ctrl.abort();
  }, []);

  const { data, loading, error } = state;
  const filings = data?.filings ?? [];
  const visible = showAll ? filings : filings.slice(0, FIRST_FILINGS);

  return (
    <section aria-labelledby="congress-title" aria-busy={loading} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 min-w-0">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 mb-3">
        <div>
          <h3 id="congress-title" className="text-lg font-bold text-slate-900">미국 의원 · 유명 투자자 거래</h3>
          <p className="text-xs text-slate-500">
            {tab === 'congress' ? (
              <>
                하원 공개 거래 보고서(PTR) · 최근 {data?.days ?? 30}일
                {data && ` · 공시 ${data.total_filings}건 중 최신 ${filings.length}건`}
                {data?.stale && <span className="ml-1 text-amber-700">(갱신 지연 중)</span>}
              </>
            ) : (
              '유명 투자자 13명의 분기별 보유 종목 공시(SEC 13F)'
            )}
          </p>
        </div>
        <div className="inline-flex rounded-lg bg-slate-100 p-1" role="group" aria-label="보기 선택">
          {[['congress', '의원 거래'], ['investors', '유명 투자자']].map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={tab === value}
              onClick={() => setTab(value)}
              className={`px-3 py-1 rounded-md text-sm font-semibold transition-colors cursor-pointer ${
                tab === value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === 'investors' ? (
        <FamousInvestors onSelectStock={onSelectStock} />
      ) : (
      <>
      {loading && (
        <div className="grid gap-3 md:grid-cols-2" aria-hidden="true">
          {[0, 1, 2, 3].map((i) => <div key={i} className="h-28 rounded-xl bg-slate-100 animate-pulse" />)}
        </div>
      )}

      {!loading && (error || !data) && (
        <p role="alert" className="py-8 text-center text-sm text-slate-600">
          의원 거래 공시를 불러오지 못했어요. 잠시 후 새로고침해 주세요.
        </p>
      )}

      {data && (
        <>
          {data.parser_available === false && (
            <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
              서버에 pdftotext가 없어 거래 내역 대신 공시 목록만 보여줘요.
            </p>
          )}

          {data.top_tickers?.length > 0 && (
            <div className="mb-4">
              <h4 className="text-xs font-semibold text-slate-600 mb-1.5">여러 의원이 거래한 종목</h4>
              <ul className="flex gap-2 overflow-x-auto pb-1 [scrollbar-width:thin]">
                {data.top_tickers.map((t) => (
                  <li key={t.ticker} className="shrink-0 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2" title={t.members.join(', ')}>
                    <TickerButton ticker={t.ticker} onSelect={onSelectStock} className="text-sm" />
                    <p className="text-[11px] text-slate-600 tabular-nums whitespace-nowrap">
                      <span className="text-up-700 font-semibold">매수 {t.buys}</span>
                      {' · '}
                      <span className="text-down-700 font-semibold">매도 {t.sells}</span>
                      {' · '}의원 {t.member_count}명
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {visible.map((f) => <FilingCard key={f.doc_id} filing={f} onSelectStock={onSelectStock} />)}
          </ul>
          {filings.length > FIRST_FILINGS && (
            <button
              type="button"
              onClick={() => setShowAll((v) => !v)}
              aria-expanded={showAll}
              className="mt-3 w-full rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              {showAll ? '접기' : `의원 ${filings.length - FIRST_FILINGS}명 더 보기`}
            </button>
          )}

          <p className="mt-3 text-[11px] text-slate-500 leading-relaxed">
            공시는 거래 후 최대 45일 늦게 올라오고, 금액은 정확한 값이 아니라 구간이에요. 공개된 정보일 뿐 매수 추천이 아니에요.
            상원 공시는 포함하지 않아요. 데이터: 미국 하원 사무처 · 파서: day-trader-skill trader-pelosi (MIT).
          </p>
        </>
      )}
      </>
      )}
    </section>
  );
}
