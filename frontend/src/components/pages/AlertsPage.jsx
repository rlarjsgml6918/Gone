import React, { useEffect, useState } from 'react';
import { CircleCheck } from 'lucide-react';
import { fetchQuotes, resolveStock } from '../../api';
import { useSettings } from '../../utils/settings';
import { formatPrice } from '../../utils/format';
import { useQuotes } from '../../utils/useQuotes';
import { addAlert, markAlertsSeen, removeAlert, useAlerts, useWatchlist } from '../../utils/watchlist';
import { EmptyState, PageHeader } from './PageHeader';

const dirText = (d) => (d === 'above' ? '이상' : '이하');
const when = (ms) => new Date(ms).toLocaleString('ko-KR', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });

/** 가격 알림: 목표가에 닿으면 알려 줘요. 이 앱이 브라우저에 열려 있는 동안 1분마다 확인해요 */
export function AlertsPage({ draft }) {
  const alerts = useAlerts();
  const watch = useWatchlist();
  const { alertPct, alertsOn } = useSettings();
  const active = alerts.filter((a) => !a.triggeredAt);
  const fired = alerts.filter((a) => a.triggeredAt).sort((a, b) => b.triggeredAt - a.triggeredAt);
  const { quotes } = useQuotes(active.map((a) => a.ticker));

  const [name, setName] = useState(draft?.name ?? '');
  const [dir, setDir] = useState('above');
  const [price, setPrice] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [perm, setPerm] = useState(() => ('Notification' in window ? Notification.permission : 'unsupported'));

  useEffect(() => { markAlertsSeen(); }, [alerts.length]);   // 이 화면을 열면 '새 알림' 표시는 읽음 처리

  const submit = async (e) => {
    e.preventDefault();
    const target = Number(price);
    if (!name.trim() || !(target > 0) || busy) { setMsg({ ok: false, text: '종목과 0보다 큰 가격을 입력해 주세요.' }); return; }
    setBusy(true);
    setMsg(null);
    try {
      const known = watch.find((w) => w.name === name.trim() || w.ticker === name.trim().toUpperCase());
      const s = known ?? await resolveStock(name.trim());
      addAlert({ ticker: s.ticker, name: s.name, market: s.market, dir, price: target });
      setMsg({ ok: true, text: `${s.name} ${formatPrice(target, s.market)} ${dirText(dir)} 알림을 만들었어요.` });
      setPrice('');
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  };

  // 현재가에서 설정한 비율(%)만큼 올랐거나 내린 값을 목표 가격 칸에 채워 줌
  const fill = async () => {
    if (!name.trim() || busy) { setMsg({ ok: false, text: '먼저 종목을 입력해 주세요.' }); return; }
    setBusy(true);
    setMsg(null);
    try {
      const known = watch.find((w) => w.name === name.trim() || w.ticker === name.trim().toUpperCase());
      const s = known ?? await resolveStock(name.trim());
      const now = (await fetchQuotes(s.ticker)).quotes?.[s.ticker]?.price;
      if (now == null) throw new Error('현재가를 확인하지 못했어요.');
      const v = now * (1 + (dir === 'above' ? 1 : -1) * (alertPct / 100));
      setPrice(String(s.market === 'US' ? Math.round(v * 100) / 100 : Math.round(v)));
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const ask = async () => setPerm(await Notification.requestPermission());
  const input = 'rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200';

  return (
    <section aria-labelledby="al-title">
      <PageHeader title={<span id="al-title">알림</span>} desc="원하는 가격에 닿으면 알려 줘요. 한국 주식은 원, 미국 주식은 달러로 입력해요." />

      <form onSubmit={submit} className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div>
          <label htmlFor="al-name" className="block text-xs font-semibold text-slate-600">종목</label>
          <input id="al-name" list="al-watch" value={name} onChange={(e) => setName(e.target.value)} placeholder="이름 또는 티커" className={`mt-1 w-48 ${input}`} />
          <datalist id="al-watch">{watch.map((w) => <option key={w.ticker} value={w.name} />)}</datalist>
        </div>
        <div>
          <label htmlFor="al-dir" className="block text-xs font-semibold text-slate-600">조건</label>
          <select id="al-dir" value={dir} onChange={(e) => setDir(e.target.value)} className={`mt-1 ${input}`}>
            <option value="above">가격이 이상이 되면</option>
            <option value="below">가격이 이하가 되면</option>
          </select>
        </div>
        <div>
          <label htmlFor="al-price" className="block text-xs font-semibold text-slate-600">목표 가격</label>
          <input id="al-price" type="number" inputMode="decimal" min="0" step="any" value={price} onChange={(e) => setPrice(e.target.value)} className={`mt-1 w-32 tabular-nums ${input}`} />
        </div>
        <button type="button" onClick={fill} disabled={busy} className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50">
          현재가에서 {alertPct}%
        </button>
        <button type="submit" disabled={busy} className="cursor-pointer rounded-lg bg-blue-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:bg-blue-300">
          {busy ? '확인 중…' : '알림 만들기'}
        </button>
      </form>
      {!alertsOn && <p role="note" className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">설정에서 가격 알림 확인이 꺼져 있어요. 알림을 만들어도 도달 여부를 확인하지 않아요.</p>}
      {msg && <p role={msg.ok ? 'status' : 'alert'} className={`mt-2 text-sm ${msg.ok ? 'text-emerald-700' : 'text-red-700'}`}>{msg.text}</p>}

      {perm === 'default' && (
        <p className="mt-3 text-sm text-slate-700">
          바탕화면 알림도 받고 싶다면{' '}
          <button type="button" onClick={ask} className="cursor-pointer font-semibold text-violet-300 underline underline-offset-2">알림 권한 허용하기</button>
        </p>
      )}
      {perm === 'denied' && <p className="mt-3 text-xs text-slate-500">브라우저에서 알림이 막혀 있어요. 이 화면 안의 표시로만 알려 드려요.</p>}

      <h3 className="mb-2 mt-7 font-bold text-slate-900">대기 중인 알림 <span className="text-slate-500">{active.length}</span></h3>
      {active.length === 0 ? (
        <EmptyState title="대기 중인 알림이 없어요">위에서 종목과 목표 가격을 정해 만들어 보세요.</EmptyState>
      ) : (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white">
          {active.map((a) => {
            const p = quotes[a.ticker]?.price;
            const gap = p != null ? ((a.price - p) / p) * 100 : null;
            return (
              <li key={a.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
                <span className="font-bold text-slate-900">{a.name}</span>
                <span className="text-slate-700">{formatPrice(a.price, a.market)} {dirText(a.dir)}</span>
                <span className="text-xs text-slate-500 tabular-nums">
                  {p != null ? `현재 ${formatPrice(p, a.market)} · 목표까지 ${gap > 0 ? '+' : ''}${gap.toFixed(1)}%` : '현재가 확인 중…'}
                </span>
                <button type="button" onClick={() => removeAlert(a.id)} aria-label={`${a.name} 알림 삭제`} className="ml-auto cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-red-600">삭제</button>
              </li>
            );
          })}
        </ul>
      )}

      {fired.length > 0 && (
        <>
          <h3 className="mb-2 mt-7 font-bold text-slate-900">도달한 알림 <span className="text-slate-500">{fired.length}</span></h3>
          <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-emerald-200 bg-emerald-50/50">
            {fired.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
                <CircleCheck size={18} aria-hidden="true" className="text-emerald-600" />
                <span className="font-bold text-slate-900">{a.name}</span>
                <span className="text-slate-700">{formatPrice(a.price, a.market)} {dirText(a.dir)} 도달 (그때 {formatPrice(a.triggeredPrice, a.market)})</span>
                <span className="text-xs text-slate-500 tabular-nums">{when(a.triggeredAt)}</span>
                <button type="button" onClick={() => removeAlert(a.id)} aria-label={`${a.name} 도달 알림 지우기`} className="ml-auto cursor-pointer rounded-md px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-white hover:text-red-600">지우기</button>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="mt-6 text-xs text-slate-500">알림은 이 브라우저에만 저장되고, 이 앱을 열어 둔 동안(탭이 보일 때) 1분마다 확인해요. 앱을 닫아 두면 확인하지 못해요.</p>
    </section>
  );
}
