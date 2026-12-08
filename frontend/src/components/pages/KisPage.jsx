import React, { useState } from 'react';
import { fetchKisBalance, fetchKisStatus } from '../../api';
import { useLivePoll } from '../../utils/useLivePoll';
import { EmptyState, PageHeader } from './PageHeader';
import { ManualHoldings } from './ManualHoldings';
import { PortfolioReview } from './PortfolioReview';
import { StatStrip } from '../StatStrip';

const won = (n) => (n == null ? '—' : `${Math.round(n).toLocaleString('ko-KR')}원`);
const signedWon = (n) => (n == null ? '—' : `${n > 0 ? '+' : n < 0 ? '-' : ''}${Math.abs(Math.round(n)).toLocaleString('ko-KR')}원`);
const signedPct = (n) => (n == null ? '—' : `${n > 0 ? '+' : ''}${n.toFixed(2)}%`);
// 국내 관례: 이익·상승 빨강, 손실·하락 파랑
const tone = (n) => (n > 0 ? 'text-up-600' : n < 0 ? 'text-down-600' : 'text-slate-700');

function Summary({ s }) {
  return (
    <StatStrip label="계좌 요약" items={[
      { label: '총 평가금액', value: won(s.total), wide: true },
      { label: '평가손익', value: signedWon(s.pnl), tone: tone(s.pnl), sub: signedPct(s.pnl_rate), subTone: tone(s.pnl) },
      { label: '주식 평가금액', value: won(s.stock_value), sub: `매입금액 ${won(s.cost)}` },
      { label: '예수금(현금)', value: won(s.cash), wide: true },
    ]} />
  );
}

function Holdings({ positions, onSelectStock }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-sm sm:min-w-[40rem]">
        <caption className="sr-only">내 보유 종목</caption>
        <thead className="bg-slate-50 text-xs text-slate-600">
          <tr>
            <th scope="col" className="px-3 py-2 text-left font-semibold">종목</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">수량</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">평균 매입가</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">현재가</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold hidden sm:table-cell">평가금액</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">평가손익</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {positions.map((p) => (
            <tr key={p.ticker}>
              <th scope="row" className="px-3 py-2 text-left font-semibold text-slate-900">
                <button type="button" onClick={() => onSelectStock({ ticker: p.ticker, name: p.name })}
                        className="cursor-pointer text-left hover:text-violet-300 hover:underline">
                  {p.name}<span className="ml-1.5 text-xs font-normal text-slate-500">{p.ticker}</span>
                </button>
                <span className="mt-0.5 flex flex-wrap gap-x-2 text-xs font-normal tabular-nums text-slate-500 sm:hidden">
                  <span className="whitespace-nowrap">{p.qty.toLocaleString('ko-KR')}주</span>
                  <span className="whitespace-nowrap">평균 {won(p.avg_price)}</span>
                  <span className="whitespace-nowrap">현재 {won(p.price)}</span>
                </span>
              </th>
              <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{p.qty.toLocaleString('ko-KR')}주</td>
              <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{won(p.avg_price)}</td>
              <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{won(p.price)}</td>
              <td className="px-3 py-2 text-right tabular-nums hidden sm:table-cell">{won(p.value)}</td>
              <td className={`px-3 py-2 text-right font-semibold tabular-nums ${tone(p.pnl)}`}>
                {signedWon(p.pnl)}<span className="block text-xs">{signedPct(p.pnl_rate)}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 내 한국투자증권 계좌를 조회만 해서 보여줘요. 주문 기능은 없어요 */
export function KisPage({ onSelectStock }) {
  const status = useLivePoll((signal) => fetchKisStatus(signal), 0, []);
  const [env, setEnv] = useState('real');
  const cfg = status.data?.configured;
  const usable = !!cfg?.[env];
  const bal = useLivePoll((signal) => (usable ? fetchKisBalance(env, signal) : Promise.resolve(null)), 15000, [env, usable]);
  const d = bal.data;

  return (
    <section aria-labelledby="kis-title">
      <PageHeader title={<span id="kis-title">내 실계좌 (한국투자증권)</span>} desc="진짜 내 계좌를 보기만 해요. 이 앱에는 주문 기능이 없어서 여기서 사고팔 수 없어요.">
        {cfg?.real && cfg?.paper && (
          <div role="group" aria-label="계좌 종류" className="flex overflow-hidden rounded-lg border border-slate-300 text-sm font-semibold">
            {[['real', '실전'], ['paper', '모의']].map(([k, label]) => (
              <button key={k} type="button" aria-pressed={env === k} onClick={() => setEnv(k)}
                      className={`cursor-pointer px-3 py-1.5 ${env === k ? 'bg-blue-600 text-white' : 'bg-white text-slate-700 hover:bg-slate-50'}`}>{label}</button>
            ))}
          </div>
        )}
      </PageHeader>

      {status.error && <p role="alert" className="py-10 text-center text-sm text-slate-600">{status.error}</p>}
      {!status.error && !status.data && <div className="h-40 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />}

      {status.data && !cfg && (
        <EmptyState title="서버가 아직 옛 버전이에요">
          백엔드 서버를 껐다가 다시 시작하면 이 화면이 열려요. (서버가 실계좌 기능을 모르는 상태예요)
        </EmptyState>
      )}
      {status.data && cfg && !usable && (
        <EmptyState title={`${env === 'real' ? '실전' : '모의'}투자 키가 아직 설정되지 않았어요`}>
          프로젝트 폴더의 .env 파일에 KIS_ 항목을 채우고 서버를 다시 시작해 주세요. 키는 이 화면이나 채팅에 붙여 넣지 마세요.
        </EmptyState>
      )}

      {usable && bal.error && <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{bal.error}</p>}
      {usable && !d && !bal.error && <div className="h-40 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />}

      {usable && d && (
        <>
          <p className="mb-3 text-xs text-slate-500">
            {d.env === 'real' ? '실전 계좌' : '모의투자 계좌'} {d.account} · {d.fetched_at.replace('T', ' ').slice(0, 19)} 기준 · 15초마다 갱신
          </p>
          <Summary s={d.summary} />
          <div className="mt-5">
            {d.positions.length === 0
              ? <EmptyState title="보유 중인 종목이 없어요">한국투자증권 계좌에서 주식을 사면 여기에 보여요.</EmptyState>
              : <Holdings positions={d.positions} onSelectStock={onSelectStock} />}
          </div>
        </>
      )}

      <PortfolioReview onSelectStock={onSelectStock} />
      <ManualHoldings onSelectStock={onSelectStock} />
    </section>
  );
}
