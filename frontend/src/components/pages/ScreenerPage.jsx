import React, { useEffect, useMemo, useState } from 'react';
import { fetchScreen, fetchScreens } from '../../api';
import { EX_LABEL, PRICE_BANDS, US_PRICE_BANDS, inBand, priceText } from '../../utils/priceBand';
import { StarButton } from '../StarButton';
import { RateText } from '../market/LiveRank';
import { PageHeader } from './PageHeader';
import { ScreenPicks } from './ScreenPicks';

const PAGE = 50;
const MARKETS = [['KR', '한국 주식'], ['US', '미국 주식']];
const SIZES = {
  KR: [['all', '전체'], ['large', '대형주', '시가총액 1조 이상'], ['mid', '중형주', '1,000억~1조'], ['small', '소형주', '1,000억 미만']],
  US: [['all', '전체'], ['large', '대형주', '시가총액 1,000억 달러 이상'], ['mid', '중형주', '100억~1,000억 달러'], ['small', '소형주', '100억 달러 미만']],
};
const EXCHANGES = { KR: [['all', '전체'], ['KOSPI', '코스피'], ['KOSDAQ', '코스닥']], US: [['all', '전체'], ['NASDAQ', '나스닥'], ['NYSE', '뉴욕']] };
const BANDS = { KR: PRICE_BANDS, US: US_PRICE_BANDS };

// 열 형식: price 원 · usd 달러 · rate 등락률 · krw 금액(서버가 만든 글자) · pct 퍼센트 · x 배 · days 일 · years 년
function Cell({ col, item }) {
  const v = item[col.key];
  if (col.fmt === 'krw') return <>{item[`${col.key}_text`] ?? '—'}</>;
  if (v == null) return <span className="text-slate-500">—</span>;
  if (col.fmt === 'price') return <>{Math.round(v).toLocaleString('ko-KR')}원</>;
  if (col.fmt === 'usd') return <>${v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</>;
  if (col.fmt === 'rate') return <RateText rate={v} />;
  if (col.fmt === 'pct') return <>{v.toFixed(1)}%</>;
  if (col.fmt === 'x') return <>{v.toFixed(v < 10 ? 2 : 1)}배</>;
  if (col.fmt === 'days') return <>{v}일</>;
  if (col.fmt === 'years') return <>{v ? `${v}년 연속` : '—'}</>;
  return <>{String(v)}</>;
}

function Chips({ label, options, value, onChange, counts }) {
  return (
    <div role="group" aria-label={label} className="flex flex-nowrap items-center gap-1.5 overflow-x-auto [scrollbar-width:none]">
      <span className="mr-1 w-14 shrink-0 text-xs font-semibold text-slate-500">{label}</span>
      {options.map(([k, l, hint]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onChange(k)} title={hint}
                className={`shrink-0 cursor-pointer whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-semibold transition-colors ${value === k ? 'bg-blue-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>
          {l}{counts && <span className={`ml-1 tabular-nums ${value === k ? 'text-white/70' : 'text-slate-500'}`}>{counts[k] ?? 0}</span>}
        </button>
      ))}
    </div>
  );
}

function Result({ id, market, onSelectStock }) {
  const [state, setState] = useState({ id: null, data: null, error: null });
  const [size, setSize] = useState('all');
  const [band, setBand] = useState(BANDS[market][0]);
  const [exchange, setExchange] = useState('all');
  const [sort, setSort] = useState(null);       // { key, dir } — 없으면 카테고리 기본 정렬
  const [shown, setShown] = useState(PAGE);
  const us = market === 'US';

  useEffect(() => {
    const ctrl = new AbortController();
    fetchScreen(id, market, ctrl.signal)
      .then((data) => setState({ id, data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ id, data: null, error: e.message }));
    return () => ctrl.abort();
  }, [id, market]);

  const d = state.id === id ? state.data : null;
  const all = d?.items;
  const base = useMemo(
    () => (all ?? []).filter((it) => inBand(it.price, band) && (exchange === 'all' || it.exchange === exchange)),
    [all, band, exchange],
  );
  const sizeCounts = useMemo(() => {
    const c = { all: base.length, large: 0, mid: 0, small: 0 };
    base.forEach((it) => { c[it.size] += 1; });
    return c;
  }, [base]);
  const rows = useMemo(() => {
    const list = base.filter((it) => size === 'all' || it.size === size);
    if (!sort) return list;   // 서버가 카테고리 핵심 지표 순으로 정렬해 둠
    return [...list].sort((a, b) => {
      const x = a[sort.key];
      const y = b[sort.key];
      if (x == null) return 1;
      if (y == null) return -1;
      return sort.dir === 'asc' ? x - y : y - x;
    });
  }, [base, size, sort]);

  if (!d) {
    if (state.id === id && state.error) return <p role="alert" className="py-10 text-center text-sm text-slate-600">{state.error}</p>;
    return (
      <div role="status" className="space-y-2" aria-label="종목을 고르는 중">
        <p className="text-sm text-slate-600">
          {us ? '나스닥·뉴욕 상장 종목에서 조건에 맞는 회사를 고르는 중이에요…' : '국내 전체 종목에서 조건에 맞는 회사를 고르는 중이에요… 서버를 막 켰다면 1분 정도 걸려요.'}
        </p>
        {[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-11 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />)}
      </div>
    );
  }

  const activeSort = sort ?? d.sort;
  const toggleSort = (key) => {
    setShown(PAGE);
    setSort((s) => {
      const cur = s ?? d.sort;
      return cur.key === key ? { key, dir: cur.dir === 'desc' ? 'asc' : 'desc' } : { key, dir: key === 'per' || key === 'pbr' || key === 'debt_ratio' ? 'asc' : 'desc' };
    });
  };
  const sortCols = [{ key: 'price', label: '현재가', fmt: us ? 'usd' : 'price' }, ...d.columns.filter((c) => c.key !== 'price')];
  // 모바일에서는 현재가·등락률은 종목 이름 아래에 적고, 카테고리의 핵심 지표 2개만 열로 보여줌
  const colCls = (i) => (i === 2 || i === 3 ? '' : 'hidden sm:table-cell');
  const reset = (fn) => (v) => { fn(v); setShown(PAGE); };

  return (
    <div>
      <h3 className="text-2xl font-bold tracking-tight text-slate-900">{d.title}</h3>
      <p className="mt-0.5 text-sm text-slate-600">{d.desc}</p>
      <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="적용된 조건">
        {d.filters.map((f) => <li key={f} className="rounded-md border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-semibold text-violet-300">{f}</li>)}
      </ul>

      {/* 나눠 보기: 회사 규모 · 한 주 가격 · 시장 */}
      <div className="mt-4 space-y-2 rounded-xl border border-slate-200 bg-slate-50/60 p-3">
        <Chips label="규모" options={SIZES[market]} value={size} onChange={reset(setSize)} counts={sizeCounts} />
        <Chips label="한 주 가격" options={BANDS[market].map((b) => [b.key, b.label])} value={band.key}
               onChange={reset((k) => setBand(BANDS[market].find((b) => b.key === k)))} />
        <Chips label="시장" options={EXCHANGES[market]} value={exchange} onChange={reset(setExchange)} />
      </div>

      <ScreenPicks id={id} market={market} size={size} exchange={exchange} band={band} onSelectStock={onSelectStock} />

      <p className="mb-2 mt-4 text-sm text-slate-600" role="status">
        검색된 주식 <b className="tabular-nums text-slate-900">{rows.length}</b>개
        <span className="text-slate-500">
          {us ? ` · 야후 조건 검색 ${d.universe.toLocaleString('ko-KR')}종목 중 다시 확인 통과 ${d.total}개`
              : ` · 국내 ${d.universe.toLocaleString('ko-KR')}종목 중 조건 통과 ${d.total}개`}
        </span>
      </p>

      {rows.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 bg-white py-12 text-center text-sm text-slate-600">이 조건으로 나눈 결과에는 종목이 없어요. 규모나 가격대를 바꿔 보세요.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-sm sm:min-w-[720px]">
            <caption className="sr-only">{d.title} 검색 결과. 열 제목을 눌러 정렬할 수 있어요.</caption>
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
              <tr>
                <th scope="col" className="hidden w-12 px-3 py-2.5 text-left font-semibold sm:table-cell">순위</th>
                <th scope="col" className="px-3 py-2.5 text-left font-semibold">종목</th>
                {sortCols.map((c, ci) => {
                  const on = activeSort.key === c.key;
                  return (
                    <th key={c.key} scope="col" aria-sort={on ? (activeSort.dir === 'asc' ? 'ascending' : 'descending') : 'none'} className={`px-1 py-1 text-right font-semibold ${colCls(ci)}`}>
                      <button type="button" onClick={() => toggleSort(c.key)}
                              className={`inline-flex cursor-pointer items-center gap-0.5 rounded px-2 py-1.5 hover:bg-slate-100 ${on ? 'text-slate-900' : ''}`}>
                        {c.label}<span aria-hidden="true" className={on ? '' : 'opacity-30'}>{on && activeSort.dir === 'asc' ? '▲' : '▼'}</span>
                      </button>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.slice(0, shown).map((it, i) => (
                <tr key={it.ticker} className="cursor-pointer hover:bg-slate-50" onClick={() => onSelectStock({ ticker: it.ticker, name: it.name })}>
                  <td className="hidden px-3 py-2.5 tabular-nums text-slate-600 sm:table-cell">{i + 1}</td>
                  <td className="px-2 py-2.5 sm:px-3">
                    <div className="flex items-center gap-1.5">
                      <StarButton item={{ ticker: it.ticker, name: it.name, market }} className="-ml-1.5 !h-7 !w-7 !text-base" />
                      <button type="button" onClick={(e) => { e.stopPropagation(); onSelectStock({ ticker: it.ticker, name: it.name }); }}
                              className="max-w-[7rem] cursor-pointer truncate text-left font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline sm:max-w-none">{it.name}</button>
                      <span className="hidden shrink-0 rounded bg-slate-100 px-1 text-[10px] font-bold text-slate-600 sm:inline">{EX_LABEL[it.exchange] ?? it.exchange}</span>
                    </div>
                    <p className="mt-0.5 text-xs tabular-nums text-slate-500 sm:hidden">{priceText(it)} · <RateText rate={it.change_rate} className="text-xs" /></p>
                  </td>
                  {sortCols.map((c, ci) => <td key={c.key} className={`whitespace-nowrap px-2 py-2.5 text-right tabular-nums text-slate-800 sm:px-3 ${colCls(ci)}`}><Cell col={c} item={it} /></td>)}
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length > shown && (
            <button type="button" onClick={() => setShown((n) => n + PAGE)}
                    className="block w-full cursor-pointer border-t border-slate-100 py-3 text-sm font-semibold text-violet-300 hover:bg-slate-50">
              더 보기 ({shown} / {rows.length})
            </button>
          )}
        </div>
      )}
      <p className="mt-3 text-xs leading-relaxed text-slate-500">
        {us
          ? '야후 파이낸스의 최근 12개월 값으로 고른 나스닥·뉴욕 상장 종목이에요(시가총액은 원으로 환산). 성장률은 1년 기준이라 국내(3년 연평균)와 다르고, 받은 값으로 적자·이상한 배당은 한 번 더 걸렀어요. ETF는 뺐어요. 조건에 맞는다고 오른다는 뜻은 아니에요.'
          : '실적은 네이버 증권의 최근 3개 결산연도 값이에요. 성장률은 3년간 연평균, PER·PBR·배당수익률은 지금 주가를 최근 결산 실적으로 나눈 값이라 증권사 앱과 조금 다를 수 있어요. ETF·스팩·우선주는 뺐어요. 조건에 맞는다고 오른다는 뜻은 아니에요.'}
        {d.updated_at && ` (${d.updated_at.slice(11)} 기준)`}
      </p>
    </div>
  );
}

/** 주식 카테고리: 조건별 카테고리를 왼쪽에 나열하고, 고르면 조건에 맞는 국내 종목을 규모·가격대별로 나눠 보여줘요 */
export function ScreenerPage({ onSelectStock }) {
  const [market, setMarket] = useState('KR');
  const [list, setList] = useState({ market: null, screens: null, error: null });
  const [current, setCurrent] = useState('small-growth');

  useEffect(() => {
    const ctrl = new AbortController();
    fetchScreens(market, ctrl.signal)
      .then((d) => {
        setList({ market, screens: d.screens, error: null });
        // 미국에는 없는 카테고리가 있어서, 지금 고른 게 없으면 첫 카테고리로
        setCurrent((c) => (d.screens.some((s) => s.id === c) ? c : d.screens[0]?.id));
      })
      .catch((e) => e.name !== 'AbortError' && setList({ market, screens: null, error: e.message }));
    return () => ctrl.abort();
  }, [market]);
  const ready = list.market === market;

  return (
    <section aria-labelledby="scr-title">
      <PageHeader title={<span id="scr-title">주식 카테고리</span>} desc="실적과 주가로 나눈 카테고리예요. 한국·미국 주식을 따로 보고, 규모·한 주 가격·시장으로 다시 나눠 볼 수 있어요." />
      <div role="group" aria-label="한국·미국 주식 고르기" className="mb-4 inline-flex gap-1 rounded-xl bg-slate-100 p-1">
        {MARKETS.map(([k, l]) => (
          <button key={k} type="button" aria-pressed={market === k} onClick={() => setMarket(k)}
                  className={`cursor-pointer whitespace-nowrap rounded-lg px-4 py-1.5 text-sm font-semibold transition-colors ${market === k ? 'bg-slate-300 text-slate-900' : 'text-slate-500 hover:text-slate-900'}`}>
            {l}
          </button>
        ))}
      </div>
      {list.error && <p role="alert" className="py-10 text-center text-sm text-slate-600">{list.error}</p>}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[16rem_minmax(0,1fr)] lg:items-start">
        <nav aria-label="주식 카테고리 목록" className="lg:sticky lg:top-40">
          <ul className="flex gap-1.5 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible lg:pb-0">
            {(ready ? list.screens ?? [] : []).map((s) => (
              <li key={s.id} className="shrink-0">
                <button type="button" onClick={() => setCurrent(s.id)} aria-current={current === s.id ? 'true' : undefined}
                        title={`${s.desc}\n· ${s.filters.join('\n· ')}`}
                        className={`flex w-full cursor-pointer items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-left text-sm font-semibold transition-colors ${current === s.id ? 'bg-blue-600 text-white' : 'text-slate-800 hover:bg-slate-100'}`}>
                  {s.title}
                  {s.popular && <span className={`rounded px-1.5 text-[11px] font-bold ${current === s.id ? 'bg-white/20 text-white' : 'bg-blue-50 text-violet-300'}`}>추천</span>}
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0" aria-live="polite">
          {ready && current && <Result key={`${market}-${current}`} id={current} market={market} onSelectStock={onSelectStock} />}
        </div>
      </div>
    </section>
  );
}
