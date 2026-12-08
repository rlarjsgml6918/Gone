import React, { useEffect, useRef, useState } from 'react';
import { deleteManualHolding, fetchManualHoldings, fetchSearch, saveManualHolding } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { EmptyState } from './PageHeader';
import { StatStrip } from '../StatStrip';

const won = (n) => (n == null ? '—' : `${Math.round(n).toLocaleString('ko-KR')}원`);
const signedWon = (n) => (n == null ? '—' : `${n > 0 ? '+' : n < 0 ? '-' : ''}${Math.abs(Math.round(n)).toLocaleString('ko-KR')}원`);
const signedPct = (n) => (n == null ? '—' : `${n > 0 ? '+' : ''}${n.toFixed(2)}%`);
const tone = (n) => (n > 0 ? 'text-up-600' : n < 0 ? 'text-down-600' : 'text-slate-700');
const unit = (market) => (market === 'US' ? '달러' : '원');
const local = (n, market) => (market === 'US' ? `$${n.toLocaleString('en-US', { maximumFractionDigits: 2 })}` : won(n));

/** 종목을 찾아서 고르고, 수량과 평균 매입가를 넣는 작은 폼 */
function AddForm({ initial, onSaved, onCancel }) {
  const [q, setQ] = useState('');
  const [results, setResults] = useState([]);
  const [stock, setStock] = useState(initial ? { ticker: initial.ticker, name: initial.name, market: initial.market } : null);
  const [qty, setQty] = useState(initial ? String(initial.qty) : '');
  const [avg, setAvg] = useState(initial ? String(initial.avg_price) : '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const timer = useRef(null);
  const ctrl = useRef(null);

  useEffect(() => () => { clearTimeout(timer.current); ctrl.current?.abort(); }, []);

  const onType = (text) => {
    setQ(text);
    clearTimeout(timer.current);
    ctrl.current?.abort();
    if (!text.trim()) { setResults([]); return; }
    timer.current = setTimeout(() => {
      ctrl.current = new AbortController();
      fetchSearch(text.trim(), ctrl.current.signal)
        .then((d) => setResults((d.items ?? []).slice(0, 6)))
        .catch(() => {});
    }, 250);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!stock || busy) return;
    setBusy(true);
    setError(null);
    try {
      onSaved(await saveManualHolding({ ticker: stock.ticker, name: stock.name, qty: Number(qty), avgPrice: Number(avg) }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const input = 'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200';
  return (
    <form onSubmit={submit} className="mb-4 rounded-xl border border-blue-200 bg-blue-50/40 p-4" aria-label="보유 종목 입력">
      {!stock ? (
        <>
          <label htmlFor="mh-search" className="text-sm font-semibold text-slate-800">종목 찾기</label>
          <input id="mh-search" value={q} onChange={(e) => onType(e.target.value)} placeholder="종목 이름이나 코드 (예: 삼성전자, NVDA)" className={`${input} mt-1`} autoComplete="off" />
          {results.length > 0 && (
            <ul className="mt-2 divide-y divide-slate-100 overflow-hidden rounded-lg border border-slate-200 bg-white">
              {results.map((r) => (
                <li key={`${r.ticker}-${r.market}`}>
                  <button type="button" onClick={() => setStock({ ticker: r.ticker, name: r.name, market: r.market })}
                          className="flex w-full cursor-pointer items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-blue-50">
                    <span className="font-semibold text-slate-900">{r.name}</span>
                    <span className="text-xs text-slate-500">{r.ticker} · {r.market === 'US' ? '미국' : '국내'}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <>
          <p className="text-sm font-bold text-slate-900">
            {stock.name} <span className="text-xs font-normal text-slate-500">{stock.ticker} · {stock.market === 'US' ? '미국' : '국내'}</span>
            {!initial && <button type="button" onClick={() => setStock(null)} className="ml-2 cursor-pointer text-xs font-semibold text-violet-300 underline">다른 종목 고르기</button>}
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="mh-qty" className="text-xs font-semibold text-slate-600">보유 수량 (주)</label>
              <input id="mh-qty" type="number" inputMode="numeric" min="1" step="1" required value={qty} onChange={(e) => setQty(e.target.value)} className={`${input} mt-1`} />
            </div>
            <div>
              <label htmlFor="mh-avg" className="text-xs font-semibold text-slate-600">평균 매입가 ({unit(stock.market)}, 1주당)</label>
              <input id="mh-avg" type="number" inputMode="decimal" min="0" step="any" required value={avg} onChange={(e) => setAvg(e.target.value)} className={`${input} mt-1`} />
            </div>
          </div>
        </>
      )}
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      <div className="mt-3 flex gap-2">
        <button type="submit" disabled={!stock || busy} className="cursor-pointer rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300">{busy ? '저장 중…' : '저장'}</button>
        <button type="button" onClick={onCancel} className="cursor-pointer rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">취소</button>
      </div>
    </form>
  );
}

/** 내가 직접 입력한 보유 종목 (예: 토스증권에서 산 주식). 자동 연동이 아니라 입력한 숫자 그대로 계산해요 */
export function ManualHoldings({ onSelectStock }) {
  const poll = useLivePoll((signal) => fetchManualHoldings(signal), 15000, []);
  const [override, setOverride] = useState(null);       // 저장·삭제 직후 서버가 돌려준 최신 값
  const [form, setForm] = useState(null);               // null | { initial? }
  const [confirmDel, setConfirmDel] = useState(null);
  const [error, setError] = useState(null);
  const fresh = override && override.base === poll.at ? override : null;
  const d = fresh?.data ?? poll.data;
  const remember = (data) => setOverride({ data, base: poll.at });

  const remove = async (ticker) => {
    setError(null);
    try { remember(await deleteManualHolding(ticker)); setConfirmDel(null); } catch (e) { setError(e.message); }
  };

  return (
    <section aria-labelledby="mh-title" className="mt-10">
      <div className="mb-2 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h3 id="mh-title" className="text-xl font-bold text-slate-900">토스증권 등 직접 입력한 보유 종목</h3>
          <p className="mt-1 hidden text-sm text-slate-600 sm:block">자동 연동이 안 되는 증권사는 종목, 수량, 평균 매입가를 직접 넣어요. 이 PC에만 저장돼요.</p>
        </div>
        {!form && <button type="button" onClick={() => setForm({})} className="cursor-pointer rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700">+ 보유 종목 추가</button>}
      </div>
      <details className="mb-3 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-900 sm:hidden">
        <summary className="cursor-pointer font-semibold">입력한 값 그대로 계산해요 (안내)</summary>
        <p className="mt-1">직접 입력한 숫자 그대로 계산한 값이라 실제 증권사 잔고와 다를 수 있어요. 미국 종목의 원화 원가는 지금 환율로 환산한 근사값이에요.</p>
      </details>
      <p role="note" className="mb-3 hidden rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 sm:block">
        직접 입력한 숫자 그대로 계산한 값이라 실제 증권사 잔고와 다를 수 있어요. 미국 종목의 원화 원가는 지금 환율로 환산한 근사값이에요.
      </p>

      {form && <AddForm key={form.initial?.ticker || 'new'} initial={form.initial} onCancel={() => setForm(null)} onSaved={(data) => { remember(data); setForm(null); }} />}
      {error && <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {poll.error && !d && <p role="alert" className="text-sm text-slate-600">{poll.error}</p>}
      {!d && !poll.error && <div className="h-24 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />}

      {d && d.positions.length === 0 && !form && <EmptyState title="직접 입력한 종목이 없어요">위의 &lsquo;보유 종목 추가&rsquo;를 눌러 토스에서 산 종목을 넣어 보세요.</EmptyState>}

      {d && d.positions.length > 0 && (
        <>
          <div className="mb-3">
            <StatStrip label="직접 입력 보유 종목 요약" items={[
              { label: '평가금액', value: won(d.summary.value), sub: `매입 ${won(d.summary.cost)}` },
              { label: '평가손익', value: signedWon(d.summary.pnl), tone: tone(d.summary.pnl), sub: signedPct(d.summary.pnl_rate), subTone: tone(d.summary.pnl) },
              { label: '오늘 변동', value: signedWon(d.summary.day_change), tone: tone(d.summary.day_change), wide: true },
            ]} />
          </div>
          {!d.summary.priced_all && <p role="alert" className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">일부 종목의 현재가를 받지 못해 합계에서 빠졌어요.</p>}
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-sm sm:min-w-[44rem]">
              <caption className="sr-only">직접 입력한 보유 종목</caption>
              <thead className="bg-slate-50 text-xs text-slate-600">
                <tr>
                  <th scope="col" className="px-3 py-2 text-left font-semibold">종목</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">수량</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">평균 매입가</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">현재가</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">평가금액</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold">평가손익</th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold"><span className="sr-only">관리</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {d.positions.map((p) => (
                  <tr key={p.ticker}>
                    <th scope="row" className="px-3 py-2 text-left font-semibold text-slate-900">
                      <button type="button" onClick={() => onSelectStock({ ticker: p.ticker, name: p.name })} className="cursor-pointer text-left hover:text-violet-300 hover:underline">
                        {p.name}<span className="ml-1.5 text-xs font-normal text-slate-500">{p.ticker}</span>
                      </button>
                      <span className="mt-0.5 flex flex-wrap gap-x-2 text-xs font-normal tabular-nums text-slate-500 sm:hidden">
                        <span className="whitespace-nowrap">{p.qty.toLocaleString('ko-KR')}주</span>
                        <span className="whitespace-nowrap">평균 {local(p.avg_price, p.market)}</span>
                        {p.price != null && <span className="whitespace-nowrap">현재 {local(p.price, p.market)}</span>}
                      </span>
                    </th>
                    <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{p.qty.toLocaleString('ko-KR')}주</td>
                    <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{local(p.avg_price, p.market)}</td>
                    <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{p.price == null ? '—' : local(p.price, p.market)}</td>
                    <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{won(p.value_krw)}</td>
                    <td className={`px-3 py-2 text-right font-semibold tabular-nums ${tone(p.pnl_krw)}`}>{signedWon(p.pnl_krw)}<span className="block text-xs">{signedPct(p.pnl_rate)}</span></td>
                    <td className="whitespace-nowrap px-1 py-2 text-right sm:px-3">
                      {confirmDel === p.ticker ? (
                        <span className="inline-flex items-center gap-1.5">
                          <button type="button" onClick={() => remove(p.ticker)} className="cursor-pointer rounded-md bg-red-600 px-2 py-1 text-xs font-semibold text-white hover:bg-red-500">삭제</button>
                          <button type="button" onClick={() => setConfirmDel(null)} className="cursor-pointer rounded-md border border-slate-300 px-2 py-1 text-xs font-semibold text-slate-700">취소</button>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5">
                          <button type="button" onClick={() => { setForm({ initial: p }); setConfirmDel(null); }} className="cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-violet-300 hover:bg-blue-50">수정</button>
                          <button type="button" onClick={() => setConfirmDel(p.ticker)} aria-label={`${p.name} 삭제`} className="cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-red-50 hover:text-red-600">삭제</button>
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
