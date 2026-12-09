import React, { useEffect, useRef, useState } from 'react';
import { fetchRank } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { scaleInterval, useSettings } from '../../utils/settings';
import { StarButton } from '../StarButton';
import { MiniChartPanel } from './MiniChart';

const POLL_MS = 5000;
const PREVIEW_COUNT = 5;   // 처음에는 5개만 보여주고 '더보기'로 펼침
const MARKET_TABS = [['ALL', '전체'], ['KR', '국내'], ['US', '해외']];
const SORT_TABS = [['value', '거래대금'], ['volume', '거래량'], ['up', '급상승'], ['down', '급하락'], ['cap', '시가총액']];

const chip = (on) =>
  `shrink-0 cursor-pointer whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-semibold transition-colors ${on ? 'bg-slate-300 text-slate-900' : 'text-slate-500 hover:text-slate-900'}`;

// 마지막으로 받은 순위를 기억해 두었다가, 다음에 열 때 새 값이 올 때까지 바로 보여줌 (빈 표 대신)
const LAST_KEY = 'gsv.rank.last';
const readLast = (key) => {
  try {
    const o = JSON.parse(localStorage.getItem(LAST_KEY) || 'null');
    return o && o.key === key ? o.data : null;
  } catch { return null; }
};

export function RateText({ rate, className = '' }) {
  if (rate == null || Number.isNaN(rate)) return <span className={`text-slate-500 ${className}`}>—</span>;
  const cls = rate > 0 ? 'text-up-600' : rate < 0 ? 'text-down-600' : 'text-slate-600';
  return <span className={`font-semibold tabular-nums ${cls} ${className}`}>{rate > 0 ? '+' : ''}{rate.toFixed(2)}%</span>;
}

/** 실시간 차트: 국내·해외 거래대금/거래량/급상승/급하락 순위. 5초마다 갱신되고, 가격이 바뀐 칸은 잠깐 반짝여요 */
export function LiveRank({ onSelectStock }) {
  const [market, setMarket] = useState('ALL');
  const [sort, setSort] = useState('value');
  const [etf, setEtf] = useState(false);
  const [hover, setHover] = useState(null);
  const [expanded, setExpanded] = useState(false);
  const prev = useRef({ key: null, map: {} });

  // 가격이 바뀐 종목을 응답을 받는 순간에 비교해 표시 (같은 조건의 직전 응답과만 비교)
  const fetcher = (signal) => fetchRank({ sort, market, etf }, signal).then((d) => {
    const key = `${sort}|${market}|${etf}`;
    const before = prev.current.key === key ? prev.current.map : null;
    const flash = {};
    if (before) d.items.forEach((r) => { const p = before[r.ticker]; if (p != null && p !== r.price) flash[r.ticker] = r.price > p ? 'tick-up' : 'tick-down'; });
    prev.current = { key, map: Object.fromEntries(d.items.map((r) => [r.ticker, r.price])) };
    return { ...d, flash };
  });
  const { data, loading, error, at } = useLivePoll(fetcher, POLL_MS, [sort, market, etf]);
  const { refresh } = useSettings();
  const every = scaleInterval(POLL_MS, refresh);   // 화면에 보이는 갱신 주기 문구용
  const cacheKey = `${sort}|${market}|${etf}`;
  const [first] = useState(() => ({ key: cacheKey, data: readLast(cacheKey) }));   // 처음 열 때 한 번만 읽음
  useEffect(() => {
    if (!data?.items) return;
    try { localStorage.setItem(LAST_KEY, JSON.stringify({ key: cacheKey, data: { items: data.items } })); } catch { /* 저장 공간이 없으면 건너뜀 */ }
  }, [data, cacheKey]);
  const items = (data ?? (first.key === cacheKey ? first.data : null))?.items ?? [];   // 새 값이 오기 전에는 지난번 값을 보여줌
  const visible = expanded ? items : items.slice(0, PREVIEW_COUNT);
  const flash = data?.flash ?? {};

  const shown = hover && items.find((r) => r.ticker === hover.ticker) ? hover : items[0] ?? null;
  const th = 'px-2 py-2.5 sm:px-3 font-semibold';

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pb-3">
        <div role="group" aria-label="시장 범위" className="flex gap-1 rounded-xl bg-slate-100 p-1">
          {MARKET_TABS.map(([k, l]) => <button key={k} type="button" aria-pressed={market === k} onClick={() => setMarket(k)} className={chip(market === k)}>{l}</button>)}
        </div>
        <div data-adv role="group" aria-label="정렬 기준" className="flex max-w-full gap-1 overflow-x-auto rounded-xl bg-slate-100 p-1 [scrollbar-width:none]">
          {SORT_TABS.map(([k, l]) => <button key={k} type="button" aria-pressed={sort === k} onClick={() => setSort(k)} className={chip(sort === k)}>{l}</button>)}
        </div>
        <label data-adv className="flex cursor-pointer items-center gap-1.5 text-sm text-slate-700">
          <input type="checkbox" checked={etf} onChange={(e) => setEtf(e.target.checked)} className="h-4 w-4 accent-blue-600" /> ETF 포함
        </label>
        <p className="ml-auto flex items-center gap-1.5 text-xs text-slate-500 tabular-nums" role="status">
          <span className={`h-2 w-2 rounded-full ${error ? 'bg-amber-500' : 'bg-emerald-500 motion-safe:animate-pulse'}`} aria-hidden="true" />
          {error ? '갱신 지연 중' : at ? `${new Date(at).toLocaleTimeString('ko-KR', { hourCycle: 'h23' })} 기준 · ${every ? `${every / 1000}초마다 갱신` : '자동 갱신 꺼짐'}` : '불러오는 중…'}
        </p>
      </div>

      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white" aria-busy={loading}>
          <table className="w-full text-sm sm:min-w-[640px]">
            <caption className="sr-only">실시간 종목 순위</caption>
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
              <tr>
                <th scope="col" className={`${th} w-8 text-left sm:w-14`}>순위</th>
                <th scope="col" className={`${th} text-left`}>종목</th>
                <th scope="col" className={`${th} text-right`}>현재가</th>
                <th scope="col" className={`${th} hidden text-right sm:table-cell`}>등락률</th>
                <th data-adv scope="col" className={`${th} hidden text-right sm:table-cell`}>거래대금</th>
                <th data-adv scope="col" className={`${th} hidden text-right sm:table-cell`}>시가총액</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && !items.length && [...Array(8)].map((_, i) => (
                <tr key={i} aria-hidden="true"><td colSpan={6} className="px-3 py-3"><div className="h-5 animate-pulse rounded bg-slate-100" /></td></tr>
              ))}
              {visible.map((r) => (
                <tr
                  key={r.ticker}
                  onMouseEnter={() => setHover(r)}
                  onClick={() => onSelectStock({ ticker: r.ticker, name: r.name })}
                  className={`cursor-pointer hover:bg-slate-50 ${shown?.ticker === r.ticker ? 'bg-blue-50/50' : ''}`}
                >
                  <td className="px-2 py-2.5 tabular-nums text-slate-600 sm:px-3">{r.rank}</td>
                  <td className="px-2 py-2.5 sm:px-3">
                    <div className="flex items-center gap-1.5">
                      <StarButton item={{ ticker: r.ticker, name: r.name, market: r.market }} className="-ml-1.5 !h-7 !w-7 !text-base" />
                      <button
                        type="button"
                        onFocus={() => setHover(r)}
                        onClick={(e) => { e.stopPropagation(); onSelectStock({ ticker: r.ticker, name: r.name }); }}
                        className="min-w-0 max-w-[10rem] cursor-pointer text-left line-clamp-2 sm:line-clamp-none font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline sm:max-w-none"
                      >
                        {r.name}
                      </button>
                      <span className="hidden shrink-0 text-[11px] text-slate-500 sm:inline" aria-hidden="true">{r.market === 'US' ? '🇺🇸' : '🇰🇷'}</span>
                      <span className="sr-only">{r.market === 'US' ? '해외' : '국내'}</span>
                      {r.is_etf && <span className="shrink-0 rounded bg-slate-100 px-1 text-[10px] font-bold text-slate-600">ETF</span>}
                    </div>
                  </td>
                  <td key={`${r.ticker}-${r.price}`} className={`px-2 py-2.5 sm:px-3 text-right font-semibold tabular-nums text-slate-900 ${flash[r.ticker] || ''}`}>{r.price_text}<span className="block text-xs sm:hidden"><RateText rate={r.change_rate} className="text-xs" /></span></td>
                  <td className={`hidden px-2 py-2.5 text-right sm:table-cell sm:px-3 ${flash[r.ticker] || ''}`} key={`${r.ticker}-r-${r.change_rate}`}><RateText rate={r.change_rate} /></td>
                  <td data-adv className="hidden px-2 py-2.5 sm:px-3 text-right tabular-nums text-slate-700 sm:table-cell">{r.value_text}</td>
                  <td data-adv className="hidden px-2 py-2.5 sm:px-3 text-right tabular-nums text-slate-700 sm:table-cell">{r.cap_text}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!loading && !items.length && <p role="alert" className="py-10 text-center text-sm text-slate-600">{error || '표시할 종목이 없어요.'}</p>}
          {items.length > PREVIEW_COUNT && (
            <button
              type="button"
              aria-expanded={expanded}
              onClick={() => setExpanded((v) => !v)}
              className="w-full cursor-pointer border-t border-slate-100 py-3 text-sm font-semibold text-slate-600 hover:bg-slate-50 hover:text-slate-900"
            >
              {expanded ? '접기' : `더보기 (${items.length - PREVIEW_COUNT}개 더)`}
            </button>
          )}
        </div>

        <aside data-adv aria-label="선택한 종목 차트" className="hidden rounded-xl border border-slate-200 bg-white lg:sticky lg:top-40 lg:block">
          <MiniChartPanel stock={shown} />
        </aside>
      </div>
      <p className="mt-2 text-xs text-slate-500">
        국내는 네이버 증권, 해외는 Yahoo Finance 기준이에요. 해외 거래대금은 가격×거래량을 원화로 바꾼 추정치이고, 해외 시세는 약간 늦을 수 있어요. 장이 닫힌 시간에는 값이 바뀌지 않아요.
      </p>
    </div>
  );
}
