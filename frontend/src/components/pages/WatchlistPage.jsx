import React, { useState } from 'react';
import { resolveStock } from '../../api';
import { changeTone, formatChange, formatPrice, TONE_TEXT } from '../../utils/format';
import { useQuotes } from '../../utils/useQuotes';
import { addWatch, toggleWatch, useWatchlist } from '../../utils/watchlist';
import { EmptyState, PageHeader } from './PageHeader';
import { StyleAdvice } from '../StyleAdvice';

/** 내 관심목록: 별(★)로 담은 종목의 현재가. 이 브라우저에만 저장돼요 */
export function WatchlistPage({ onSelectStock, onAlert, onGoStyles }) {
  const list = useWatchlist();
  const { quotes, error, updatedAt } = useQuotes(list.map((w) => w.ticker));
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  const add = async (e) => {
    e.preventDefault();
    if (!q.trim() || busy) return;
    setBusy(true);
    setMsg(null);
    try {
      const s = await resolveStock(q.trim());
      addWatch({ ticker: s.ticker, name: s.name, market: s.market });
      setMsg({ ok: true, text: `${s.name}을(를) 담았어요.` });
      setQ('');
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="wl-title">
      <PageHeader title={<span id="wl-title">내 관심목록</span>} desc="종목 상세 화면의 ☆를 누르거나 아래에서 직접 담을 수 있어요. 이 브라우저에만 저장돼요.">
        <form onSubmit={add} className="flex items-center gap-2">
          <label htmlFor="wl-add" className="sr-only">관심목록에 담을 종목 이름 또는 티커</label>
          <input id="wl-add" value={q} onChange={(e) => setQ(e.target.value)} placeholder="종목 이름 또는 티커"
                 className="w-48 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200" />
          <button type="submit" disabled={busy} className="cursor-pointer rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:bg-blue-300">
            {busy ? '찾는 중…' : '담기'}
          </button>
        </form>
      </PageHeader>
      {msg && <p role={msg.ok ? 'status' : 'alert'} className={`mb-3 text-sm ${msg.ok ? 'text-emerald-700' : 'text-red-700'}`}>{msg.text}</p>}

      {list.length === 0 ? (
        <EmptyState title="아직 담은 종목이 없어요">추천 카드나 종목 상세 화면의 ☆를 눌러 담아 보세요.</EmptyState>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-sm sm:min-w-[520px]">
            <caption className="sr-only">관심 종목 현재가</caption>
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-600">
              <tr>
                <th scope="col" className="px-4 py-2.5 text-left font-semibold">종목</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">현재가</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">등락률</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold"><span className="sr-only">동작</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {list.map((w) => {
                const qt = quotes[w.ticker];
                const tone = changeTone(qt?.change_rate);
                return (
                  <tr key={w.ticker} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <button type="button" onClick={() => onSelectStock({ ticker: w.ticker, name: w.name })}
                              className="cursor-pointer text-left font-bold text-slate-900 underline-offset-2 hover:text-violet-300 hover:underline">{w.name}</button>
                      <span className="ml-2 font-mono text-xs text-slate-500" translate="no">{w.ticker}</span>
                    </td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums text-slate-900">{qt ? formatPrice(qt.price, w.market) : '…'}</td>
                    <td className={`px-4 py-3 text-right font-semibold tabular-nums ${TONE_TEXT[tone]}`}>{qt ? formatChange(qt.change_rate) : '…'}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <button type="button" onClick={() => onAlert(w)} className="cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100">🔔 알림</button>
                      <button type="button" onClick={() => toggleWatch(w)} aria-label={`${w.name} 관심목록에서 빼기`} className="cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-red-600">빼기</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {list.length > 0 && (
        <p className="mt-2 text-xs text-slate-500">
          {error || (updatedAt ? `${new Date(updatedAt).toLocaleTimeString('ko-KR')} 기준 · 1분마다 갱신` : '시세를 불러오는 중…')}
        </p>
      )}
      {list.length > 0 && <StyleAdvice list={list} onSelectStock={onSelectStock} onGoStyles={onGoStyles} />}
    </section>
  );
}
