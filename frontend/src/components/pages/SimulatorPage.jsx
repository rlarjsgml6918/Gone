import React, { useEffect, useMemo, useRef, useState } from 'react';
import { fetchQuotes, fetchSimAccount, fetchSimAdvice, fetchSimAdviceSummary, fetchStyleEvaluation, placeSimOrder, resetSimAccount, resolveStock } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { StarButton } from '../StarButton';
import { StyleRow } from '../StyleAdvice';
import { HOLDING_LABEL } from '../../utils/format';
import { useEnabledStyles } from '../../utils/watchlist';
import { PageHeader } from './PageHeader';

const won = (n) => `${Math.round(n).toLocaleString('ko-KR')}원`;
const signedWon = (n) => `${n > 0 ? '+' : n < 0 ? '-' : ''}${Math.abs(Math.round(n)).toLocaleString('ko-KR')}원`;
const signedPct = (n) => (n == null ? '—' : `${n > 0 ? '+' : ''}${n.toFixed(2)}%`);
// 국내 관례: 이익·상승 빨강, 손실·하락 파랑
const tone = (n) => (n > 0 ? 'text-up-600' : n < 0 ? 'text-down-600' : 'text-slate-700');
const native = (n, market) => (market === 'US' ? `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : won(n));

const STANCE_CLS = {
  good: 'border-emerald-300 bg-emerald-50 text-emerald-800',
  neutral: 'border-slate-300 bg-slate-100 text-slate-800',
  warn: 'border-amber-300 bg-amber-50 text-amber-900',
  bad: 'border-red-300 bg-red-50 text-red-800',
};
const TONE_BADGE = {
  positive: { label: '호재 표현', cls: 'bg-up-50 text-up-700 border-up-200' },
  negative: { label: '악재 표현', cls: 'bg-down-50 text-down-700 border-down-200' },
};

// 화면에 들어올 때마다 한 번 '접속'으로 세어, 지난 접속 이후 변화를 받음 (개발 모드의 이중 실행에도 한 번만 호출)
let visitCall = { at: 0, promise: null };
function getVisit() {
  if (!visitCall.promise || Date.now() - visitCall.at > 3000) {
    visitCall = { at: Date.now(), promise: fetchSimAccount(true) };
  }
  return visitCall.promise;
}

function Summary({ v }) {
  const card = 'rounded-xl border border-slate-200 bg-white p-4';
  return (
    <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
      <div className={`${card} col-span-2 md:col-span-1`}>
        <dt className="text-xs font-semibold text-slate-500">총 자산</dt>
        <dd className="mt-1 text-2xl font-extrabold tabular-nums text-slate-900">{won(v.total)}</dd>
        <dd className="text-xs text-slate-500">시작 {won(v.initial)}</dd>
      </div>
      <div className={card}>
        <dt className="text-xs font-semibold text-slate-500">총 손익</dt>
        <dd className={`mt-1 text-2xl font-extrabold tabular-nums ${tone(v.pnl_krw)}`}>{signedWon(v.pnl_krw)}</dd>
        <dd className={`text-xs font-semibold tabular-nums ${tone(v.pnl_krw)}`}>{signedPct(v.pnl_rate)}</dd>
      </div>
      <div className={card}>
        <dt className="text-xs font-semibold text-slate-500">오늘 변동 (보유 종목)</dt>
        <dd className={`mt-1 text-2xl font-extrabold tabular-nums ${tone(v.day_change_krw)}`}>{signedWon(v.day_change_krw)}</dd>
        <dd className="text-xs text-slate-500">전일 종가 대비</dd>
      </div>
      <div className={`${card} col-span-2 md:col-span-1`}>
        <dt className="text-xs font-semibold text-slate-500">현금 · 주식 평가금액</dt>
        <dd className="mt-1 text-lg font-bold tabular-nums text-slate-900">{won(v.cash)}</dd>
        <dd className="text-xs tabular-nums text-slate-500">주식 {won(v.stock_value)} · 실현손익 <span className={tone(v.realized_krw)}>{signedWon(v.realized_krw)}</span></dd>
      </div>
    </dl>
  );
}

function OrderPanel({ account, draft, onDone }) {
  const [q, setQ] = useState('');
  const [stock, setStock] = useState(draft ?? null);          // { ticker, name, market }
  const [side, setSide] = useState('buy');
  const [qty, setQty] = useState('1');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  const held = account.positions.find((p) => p.ticker === stock?.ticker);
  const quote = useLivePoll((signal) => (stock ? fetchQuotes(stock.ticker, signal) : Promise.resolve(null)), 5000, [stock?.ticker ?? '']);
  const price = quote.data?.quotes?.[stock?.ticker]?.price ?? null;
  const market = stock?.market ?? quote.data?.quotes?.[stock?.ticker]?.market;
  const priceKrw = price == null ? null : market === 'US' ? price * account.fx : price;
  const feeRate = market === 'US' ? 0.001 : 0.00015;
  const n = Number(qty);
  const valid = Number.isInteger(n) && n >= 1;
  const gross = priceKrw != null && valid ? priceKrw * n : null;
  const fee = gross != null ? gross * feeRate : null;
  const tax = gross != null && side === 'sell' && market !== 'US' ? gross * 0.002 : 0;
  const maxBuy = priceKrw ? Math.floor(account.cash / (priceKrw * (1 + feeRate))) : 0;

  const search = async (e) => {
    e.preventDefault();
    if (!q.trim()) return;
    setMsg(null);
    try {
      const s = await resolveStock(q.trim());
      setStock({ ticker: s.ticker, name: s.name, market: s.market });
      setSide('buy');
      setQ('');
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    }
  };

  const submit = async () => {
    if (!stock || !valid || busy) return;
    setBusy(true);
    setMsg(null);
    try {
      const r = await placeSimOrder({ ticker: stock.ticker, side, qty: n, name: stock.name });
      const t = r.trade;
      setMsg({ ok: true, text: `${stock.name} ${t.qty}주를 ${native(t.price, t.market)}에 ${side === 'buy' ? '샀어요' : '팔았어요'}.${side === 'sell' ? ` 실현손익 ${signedWon(t.pnl_krw)}` : ''}` });
      onDone(r);
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const input = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200';
  return (
    <aside id="sim-order" aria-label="주문하기" className="order-first scroll-mt-40 rounded-xl border border-slate-200 bg-white p-4 lg:order-none lg:sticky lg:top-40">
      <h3 className="font-bold text-slate-900">가상 주문</h3>
      <form onSubmit={search} className="mt-3 flex gap-2">
        <label htmlFor="sim-q" className="sr-only">종목 이름 또는 티커</label>
        <input id="sim-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="종목 이름 또는 티커" className={input} />
        <button type="submit" className="shrink-0 cursor-pointer rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-blue-700">찾기</button>
      </form>

      {!stock ? (
        <p className="py-8 text-center text-sm text-slate-500">사고 싶은 종목을 찾아 보세요.<br />종목 상세 화면의 &lsquo;가상 매수&rsquo;로도 올 수 있어요.</p>
      ) : (
        <div className="mt-4">
          <p className="font-bold text-slate-900">{stock.name} <span className="text-xs font-normal text-slate-500" translate="no">{stock.ticker}</span></p>
          <p className="text-sm tabular-nums text-slate-700">
            현재가 <b className="text-slate-900">{price == null ? '확인 중…' : native(price, market)}</b>
            {market === 'US' && priceKrw != null && <span className="text-slate-500"> (약 {won(priceKrw)})</span>}
          </p>

          <div role="group" aria-label="매수 또는 매도" className="mt-3 grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1">
            <button type="button" aria-pressed={side === 'buy'} onClick={() => setSide('buy')}
                    className={`cursor-pointer rounded-md py-1.5 text-sm font-bold ${side === 'buy' ? 'bg-up-600 text-white' : 'text-slate-600 hover:bg-white'}`}>매수</button>
            <button type="button" aria-pressed={side === 'sell'} disabled={!held} onClick={() => setSide('sell')}
                    className={`rounded-md py-1.5 text-sm font-bold disabled:cursor-not-allowed disabled:opacity-40 ${side === 'sell' ? 'bg-blue-600 text-white' : 'cursor-pointer text-slate-600 hover:bg-white'}`}>
              매도{held ? ` (${held.qty}주 보유)` : ''}
            </button>
          </div>

          <label htmlFor="sim-qty" className="mt-3 block text-xs font-semibold text-slate-600">수량 (주)</label>
          <div className="mt-1 flex gap-2">
            <input id="sim-qty" type="number" inputMode="numeric" min="1" step="1" value={qty} onChange={(e) => setQty(e.target.value)} className={`${input} tabular-nums`} />
            <button type="button" onClick={() => setQty(String(side === 'buy' ? Math.max(1, maxBuy) : held?.qty ?? 1))}
                    className="shrink-0 cursor-pointer rounded-lg border border-slate-300 px-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">최대</button>
          </div>
          {side === 'buy' && <p className="mt-1 text-xs text-slate-500">지금 현금으로 최대 {maxBuy.toLocaleString('ko-KR')}주까지 살 수 있어요.</p>}

          <dl className="mt-3 space-y-1 rounded-lg bg-slate-50 p-3 text-sm tabular-nums">
            <div className="flex justify-between"><dt className="text-slate-600">주문 금액</dt><dd className="font-semibold">{gross == null ? '—' : won(gross)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-600">수수료{tax ? '·거래세' : ''}</dt><dd>{fee == null ? '—' : won(fee + tax)}</dd></div>
            <div className="flex justify-between border-t border-slate-200 pt-1">
              <dt className="font-semibold text-slate-700">{side === 'buy' ? '내 현금에서 빠지는 돈' : '내 현금에 들어오는 돈'}</dt>
              <dd className="font-bold">{gross == null ? '—' : won(side === 'buy' ? gross + fee : gross - fee - tax)}</dd>
            </div>
          </dl>

          <button type="button" onClick={submit} disabled={busy || !valid || price == null}
                  className={`mt-3 w-full cursor-pointer rounded-lg py-2.5 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50 ${side === 'buy' ? 'bg-up-600 hover:bg-up-500' : 'bg-down-600 hover:bg-down-700'}`}>
            {busy ? '주문 중…' : `${side === 'buy' ? '가상 매수' : '가상 매도'}하기`}
          </button>
          <p className="mt-1.5 text-[11px] text-slate-500">누르는 순간의 현재가로 체결돼요. 장이 닫혀 있으면 마지막 가격으로 체결돼요.</p>
        </div>
      )}
      {msg && <p role={msg.ok ? 'status' : 'alert'} className={`mt-3 text-sm ${msg.ok ? 'text-emerald-700' : 'text-red-700'}`}>{msg.text}</p>}
    </aside>
  );
}

function Positions({ v, visit, onSelectStock, onTrade }) {
  if (v.positions.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-600">
        아직 산 주식이 없어요. 오른쪽에서 종목을 찾아 첫 주문을 해 보세요.
      </p>
    );
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-sm md:min-w-[720px]">
        <caption className="sr-only">보유 종목</caption>
        <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
          <tr>
            <th scope="col" className="px-3 py-2.5 text-left font-semibold">종목</th>
            <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold md:table-cell">현재가</th>
            <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold md:table-cell">오늘</th>
            {visit?.since && <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold md:table-cell">지난 접속 후</th>}
            <th scope="col" className="hidden px-3 py-2.5 text-right font-semibold md:table-cell">평가금액</th>
            <th scope="col" className="px-3 py-2.5 text-right font-semibold">평가손익</th>
            <th scope="col" className="px-3 py-2.5 text-right font-semibold"><span className="sr-only">주문</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {v.positions.map((p) => {
            const ch = visit?.changes?.[p.ticker];
            return (
              <tr key={p.ticker} className="hover:bg-slate-50">
                <td className="px-3 py-3">
                  <div className="flex items-center gap-1.5">
                    <button type="button" onClick={() => onSelectStock({ ticker: p.ticker, name: p.name })}
                            className="cursor-pointer text-left font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline">{p.name}</button>
                    <span className="text-[11px] text-slate-500" aria-hidden="true">{p.market === 'US' ? '🇺🇸' : '🇰🇷'}</span>
                  </div>
                  <p className="text-xs tabular-nums text-slate-500">{p.qty.toLocaleString('ko-KR')}주 · 평균 {won(p.avg_cost_krw)}</p>
                  <p className="mt-0.5 text-xs tabular-nums text-slate-600 md:hidden">{p.price == null ? '—' : native(p.price, p.market)} · 오늘 <span className={`font-semibold ${tone(p.change_rate)}`}>{signedPct(p.change_rate)}</span>{p.value_krw != null && ` · ${won(p.value_krw)}`}</p>
                </td>
                <td className="hidden px-3 py-3 text-right font-semibold tabular-nums text-slate-900 md:table-cell">{p.price == null ? '—' : native(p.price, p.market)}</td>
                <td className={`hidden px-3 py-3 text-right tabular-nums md:table-cell ${tone(p.change_rate)}`}>
                  <span className="font-semibold">{signedPct(p.change_rate)}</span>
                  {p.day_change_krw != null && <span className="block text-xs">{signedWon(p.day_change_krw)}</span>}
                </td>
                {visit?.since && <td className={`hidden px-3 py-3 text-right font-semibold tabular-nums md:table-cell ${tone(ch)}`}>{ch == null ? '—' : signedPct(ch)}</td>}
                <td className="hidden px-3 py-3 text-right tabular-nums text-slate-800 md:table-cell">{p.value_krw == null ? '—' : won(p.value_krw)}</td>
                <td className={`px-3 py-3 text-right tabular-nums ${tone(p.pnl_krw)}`}>
                  <span className="font-bold">{p.pnl_krw == null ? '—' : signedWon(p.pnl_krw)}</span>
                  <span className="block text-xs font-semibold">{signedPct(p.pnl_rate)}</span>
                </td>
                <td className="whitespace-nowrap px-3 py-3 text-right">
                  <StarButton item={{ ticker: p.ticker, name: p.name, market: p.market }} className="!h-7 !w-7 !text-base" />
                  <button type="button" onClick={() => onTrade({ ticker: p.ticker, name: p.name, market: p.market })}
                          className="ml-1 cursor-pointer rounded-md border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-800 hover:bg-slate-50">매매</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Advice({ tickersKey, onSelectStock, onGoStyles }) {
  const [tick, setTick] = useState(0);
  const enabled = useEnabledStyles();
  // 점검 의견(규칙)과 뉴스는 바로, AI 요약은 느릴 수 있어 따로 받아서 나중에 채움. 주문 뒤 다시 불러오는 동안에도 이전 카드를 그대로 보여줌
  const { data, loading, error } = useLivePoll((signal) => fetchSimAdvice(signal), 0, [tickersKey, tick], true);
  const sum = useLivePoll((signal) => fetchSimAdviceSummary(signal), 0, [tickersKey, tick], true);
  const items = data?.items ?? [];
  const summaries = sum.data?.summaries ?? {};
  // 켜 둔 전문가 스타일 시점의 평가 (규칙 기반이라 빠름, 보유 종목이 바뀌거나 스타일을 켜고 끄면 다시 계산)
  const tickers = items.map((it) => it.ticker);
  const styleEval = useLivePoll(
    (signal) => (tickers.length && enabled.length ? fetchStyleEvaluation(tickers, enabled, signal) : Promise.resolve(null)),
    0, [tickers.join(','), enabled.join(',')], true,
  );
  const styleByTicker = Object.fromEntries((styleEval.data?.items ?? []).map((x) => [x.ticker, x]));

  return (
    <section aria-labelledby="adv-title" className="mt-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="adv-title" className="text-lg font-bold text-slate-900">보유 종목 점검 <span className="text-sm font-normal text-slate-500">계속 들고 있어도 될까?</span></h3>
        <button type="button" onClick={() => setTick((n) => n + 1)} disabled={loading}
                className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">
          {loading ? '갱신 중…' : '다시 점검'}
        </button>
      </div>
      <p className="mt-1 text-xs text-slate-500">종목마다 최근 뉴스와 가격 흐름을 모아서 정해진 규칙으로 점검한 참고 의견이에요. 정답이 아니고 투자 자문도 아니에요.</p>

      {loading && !items.length && <div className="mt-3 space-y-3" aria-hidden="true">{[0, 1].map((i) => <div key={i} className="h-36 animate-pulse rounded-xl bg-slate-100" />)}</div>}
      {error && !loading && <p role="alert" className="mt-3 text-sm text-slate-600">{error}</p>}

      <ul className="mt-3 space-y-3">
        {items.map((it) => (
          <li key={it.ticker} className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <button type="button" onClick={() => onSelectStock({ ticker: it.ticker, name: it.name })}
                      className="cursor-pointer text-base font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline">{it.name}</button>
              <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${STANCE_CLS[it.tone]}`}>{it.label}</span>
              <span className={`text-sm font-semibold tabular-nums ${tone(it.pnl_rate)}`}>내 손익 {signedPct(it.pnl_rate)}</span>
              <span className="text-xs text-slate-500">뉴스 {it.news_counts.total}건 중 호재 {it.news_counts.positive} · 악재 {it.news_counts.negative}</span>
            </div>

            <ExpertView it={styleByTicker[it.ticker]} enabledCount={enabled.length} loading={styleEval.loading && !styleEval.data} onGoStyles={onGoStyles} />

            <div className="mt-3 grid gap-4 md:grid-cols-2">
              <div>
                <h4 className="text-xs font-bold text-slate-500">이렇게 판단했어요</h4>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-800">{it.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                {it.notes.map((n) => <p key={n} className="mt-2 rounded-md bg-amber-50 px-2.5 py-1.5 text-xs leading-relaxed text-amber-900">{n}</p>)}
                {summaries[it.ticker] && <p className="mt-2 text-sm leading-relaxed text-slate-700"><b className="text-slate-900">뉴스 요약 </b>{summaries[it.ticker]}</p>}
              </div>
              <div>
                <h4 className="text-xs font-bold text-slate-500">최근 뉴스</h4>
                {it.news.length === 0 ? <p className="mt-1 text-sm text-slate-500">최근 기사를 찾지 못했어요.</p> : (
                  <ul className="mt-1 space-y-1">
                    {it.news.slice(0, 4).map((n) => (
                      <li key={n.url || n.title}>
                        <a href={n.url} target="_blank" rel="noopener noreferrer" className="group block rounded-lg bg-slate-50 px-2.5 py-1.5 hover:bg-slate-100">
                          <span className="block text-[13px] font-medium leading-snug text-slate-800 group-hover:text-violet-300">
                            {TONE_BADGE[n.tone] && <span className={`mr-1.5 rounded border px-1 text-[10px] font-bold ${TONE_BADGE[n.tone].cls}`}>{TONE_BADGE[n.tone].label}</span>}
                            {n.title}<span aria-hidden="true"> ↗</span><span className="sr-only"> (새 탭에서 열기)</span>
                          </span>
                          <span className="block text-[11px] text-slate-500">{[n.source, n.published_at?.slice(5, 16)].filter(Boolean).join(' · ')}</span>
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** 보유 종목 점검 카드 안: 켜 둔 투자 스타일(전문가) 시점에서 이 종목이 좋은지 나쁜지 */
function ExpertView({ it, enabledCount, loading, onGoStyles }) {
  if (enabledCount === 0) {
    return (
      <p className="mt-3 rounded-lg border border-dashed border-slate-300 px-3 py-2 text-xs text-slate-600">
        전문가 시점으로도 보고 싶다면 <button type="button" onClick={onGoStyles} className="cursor-pointer font-semibold text-violet-300 underline">투자 스타일 헬퍼</button>에서 스타일을 켜 보세요.
      </p>
    );
  }
  if (loading || !it) return <div className="mt-3 h-12 animate-pulse rounded-lg bg-slate-100" aria-hidden="true" />;
  if (it.error) return <p className="mt-3 text-xs text-slate-500">전문가 시점 점검: {it.error}</p>;
  const good = it.styles.filter((s) => s.verdict === 'fit').length;
  const bad = it.styles.filter((s) => s.verdict === 'no').length;
  return (
    <div className="mt-3 rounded-xl border border-blue-100 bg-blue-50/40 p-3">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <h4 className="text-xs font-bold text-slate-600">전문가 시점으로 보면</h4>
        <p className="text-sm text-slate-800" role="status">
          켜 둔 {it.styles.length}개 스타일 중 <b className="text-emerald-700">{good}개는 좋게</b>, <b className="text-slate-900">{bad}개는 안 좋게</b> 봐요.
        </p>
      </div>
      <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="스타일별 한 줄 평가">
        {it.styles.map((s) => (
          <li key={s.id} className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${s.verdict === 'fit' ? 'border-emerald-300 bg-emerald-50 text-emerald-800' : s.verdict === 'partial' ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-slate-300 bg-slate-100 text-slate-700'}`}>
            {s.name.replace(' 스타일', '')}: {HOLDING_LABEL[s.verdict]}
          </li>
        ))}
      </ul>
      <details className="mt-2">
        <summary className="cursor-pointer text-xs font-semibold text-slate-600 hover:text-violet-300">스타일별 이유와 기준 보기</summary>
        <ul className="mt-2 space-y-2">{it.styles.map((s) => <StyleRow key={s.id} s={s} holding />)}</ul>
      </details>
      <p className="mt-1.5 text-[11px] text-slate-500">실제 투자자의 판단이 아니라, 그 투자 방식의 공개된 원칙을 숫자 기준으로 단순화한 참고 자료예요.</p>
    </div>
  );
}

function History({ trades }) {
  if (!trades.length) return null;
  return (
    <section aria-labelledby="hist-title" className="mt-6">
      <h3 id="hist-title" className="mb-2 text-lg font-bold text-slate-900">거래 내역</h3>
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-sm md:min-w-[620px]">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
            <tr>
              <th scope="col" className="hidden px-3 py-2 text-left font-semibold md:table-cell">시각</th>
              <th scope="col" className="px-3 py-2 text-left font-semibold">구분</th>
              <th scope="col" className="px-3 py-2 text-left font-semibold">종목</th>
              <th scope="col" className="hidden px-3 py-2 text-right font-semibold md:table-cell">수량 · 가격</th>
              <th scope="col" className="hidden px-3 py-2 text-right font-semibold md:table-cell">수수료·세금</th>
              <th scope="col" className="px-3 py-2 text-right font-semibold">실현손익</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {trades.map((t) => (
              <tr key={t.at + t.ticker + t.side}>
                <td className="hidden px-3 py-2 text-xs tabular-nums text-slate-500 md:table-cell">{t.at.slice(5, 16)}</td>
                <td className={`px-3 py-2 font-bold ${t.side === 'buy' ? 'text-up-600' : 'text-down-600'}`}>{t.side === 'buy' ? '매수' : '매도'}</td>
                <td className="px-3 py-2 font-semibold text-slate-900">{t.name}<span className="block text-xs font-normal tabular-nums text-slate-500 md:hidden">{t.at.slice(5, 16)} · {t.qty}주 · {native(t.price, t.market)}</span></td>
                <td className="hidden px-3 py-2 text-right tabular-nums md:table-cell">{t.qty}주 · {native(t.price, t.market)}</td>
                <td className="hidden px-3 py-2 text-right tabular-nums text-slate-600 md:table-cell">{won(t.fee_krw + t.tax_krw)}</td>
                <td className={`px-3 py-2 text-right font-semibold tabular-nums ${tone(t.pnl_krw)}`}>{t.pnl_krw == null ? '—' : signedWon(t.pnl_krw)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** 시뮬레이터: 가상 계좌 200만원으로 모의투자. 들어올 때마다 보유 종목의 등락·손익·뉴스 점검을 보여줘요 */
export function SimulatorPage({ draft, onSelectStock, onGoStyles }) {
  const [visit, setVisit] = useState(null);
  const [override, setOverride] = useState(null);          // 주문·초기화 직후 서버가 돌려 준 최신 계좌
  const [orderDraft, setOrderDraft] = useState(draft ?? null);
  const [confirmReset, setConfirmReset] = useState(false);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    getVisit().then((d) => mounted.current && setVisit(d.visit)).catch(() => {});
    return () => { mounted.current = false; };
  }, []);

  const poll = useLivePoll((signal) => fetchSimAccount(false, signal), 10000, []);
  // 주문 직후에는 서버가 돌려 준 최신 값을 쓰고, 10초 갱신이 새 값을 가져오면(poll.at이 바뀌면) 그 값으로 돌아감
  const fresh = override && override.base === poll.at ? override : null;
  const account = fresh?.account ?? poll.data?.account;
  const trades = fresh?.trades ?? poll.data?.trades ?? [];
  const remember = (r) => setOverride({ ...r, base: poll.at });

  const tickersKey = useMemo(() => (account ? account.positions.map((p) => `${p.ticker}:${p.qty}`).join(',') : ''), [account]);

  if (!account) {
    return (
      <section aria-labelledby="sim-title">
        <PageHeader title={<span id="sim-title">시뮬레이터</span>} />
        {poll.error ? <p role="alert" className="py-10 text-center text-sm text-slate-600">{poll.error}</p> : <div className="h-40 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />}
      </section>
    );
  }

  const reset = async () => {
    try {
      remember(await resetSimAccount());
      setConfirmReset(false);
      setVisit(null);
    } catch { /* 실패하면 그대로 둠 */ }
  };
  const sinceTotal = visit?.since && visit.total_before != null ? account.total - visit.total_before : null;

  return (
    <section aria-labelledby="sim-title">
      <PageHeader title={<span id="sim-title">시뮬레이터</span>} desc="진짜 돈이 아닌 가상 계좌 200만원으로 연습해요. 실제 시세로 체결돼요.">
        {confirmReset ? (
          <div role="alertdialog" aria-label="계좌 초기화 확인" className="flex items-center gap-2 text-sm">
            <span className="text-slate-700">거래 내역이 모두 지워지고 현금 200만원으로 돌아가요.</span>
            <button type="button" onClick={reset} className="cursor-pointer rounded-lg bg-red-600 px-3 py-1.5 font-semibold text-white hover:bg-red-500">초기화</button>
            <button type="button" onClick={() => setConfirmReset(false)} className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-50">취소</button>
          </div>
        ) : (
          <button type="button" onClick={() => setConfirmReset(true)} className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">계좌 초기화</button>
        )}
      </PageHeader>

      {visit?.since && (
        <p role="status" className="mb-3 rounded-lg bg-blue-50 px-3 py-2 text-sm text-violet-200">
          마지막으로 본 <b>{visit.since.slice(5)}</b> 이후 총 자산이 <b className={tone(sinceTotal)}>{signedWon(sinceTotal ?? 0)}</b> 달라졌어요.
        </p>
      )}
      {!account.priced_all && <p role="alert" className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">일부 종목의 현재가를 받지 못해 평가에서 빠졌어요. 잠시 후 다시 갱신돼요.</p>}

      <Summary v={account} />

      <div className="mt-5 grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          <h3 className="mb-2 text-lg font-bold text-slate-900">보유 종목</h3>
          <Positions v={account} visit={visit} onSelectStock={onSelectStock} onTrade={(p) => { setOrderDraft(p); document.getElementById('sim-order')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }} />
          {account.positions.length > 0 && <Advice tickersKey={tickersKey} onSelectStock={onSelectStock} onGoStyles={onGoStyles} />}
          <History trades={trades} />
        </div>
        <OrderPanel key={orderDraft?.ticker ?? 'none'} account={account} draft={orderDraft} onDone={remember} />
      </div>

      <p className="mt-6 text-xs leading-relaxed text-slate-500">
        수수료는 국내 0.015%·해외 0.1%, 국내 매도 때 거래세 0.2%를 대략 적용했어요(실제와 다를 수 있어요). 미국 주식은 체결 때 환율로 원화 원가를 정하고 지금 환율로 평가해서, 환율 변화도 손익에 들어가요.
        계좌는 이 컴퓨터의 서버에 저장돼요. 점검 의견은 뉴스 속 단어와 가격 흐름으로 계산한 연습용 참고 자료이고, 오를지 내릴지 맞히는 게 아니에요.
      </p>
    </section>
  );
}
