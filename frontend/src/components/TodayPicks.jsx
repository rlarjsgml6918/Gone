import React, { useState } from 'react';
import { fetchPickRecord, fetchTodayPicks } from '../api';
import { changeTone, TONE_BADGE } from '../utils/format';
import { SignalBadges } from './SignalBadges';
import { inBand } from '../utils/priceBand';
import { StarButton } from './StarButton';
import { StyleBadges, StyleGateNote } from './StyleGate';
import { useLivePoll } from '../utils/useLivePoll';
import { useEnabledStyles } from '../utils/watchlist';

// '2026-11-30 09:12' → '11/30 09:12'
const shortTime = (s) => (s ? `${Number(s.slice(5, 7))}/${Number(s.slice(8, 10))} ${s.slice(11, 16)}` : '');

function PickCard({ pick, onSelectStock }) {
  const [open, setOpen] = useState(false);
  const panelId = `pick-detail-${pick.ticker}`;
  const tone = changeTone(pick.change_rate);

  return (
    <li className="flex flex-col rounded-xl border border-slate-200 bg-white p-4 min-w-0">
      {/* 이름 · 가격 */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          {pick.theme && (
            <span className="inline-block mb-1 rounded-md bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-violet-300">
              {pick.theme}
            </span>
          )}
          <button
            type="button"
            onClick={() => onSelectStock?.({ ticker: pick.ticker, name: pick.display_name })}
            className="block max-w-full truncate text-left text-lg font-bold text-slate-900 hover:text-violet-300 hover:underline underline-offset-2 cursor-pointer"
          >
            {pick.display_name}
          </button>
          <p className="text-xs text-slate-500 font-mono" translate="no">{pick.ticker}</p>
        </div>
        <div className="shrink-0 text-right">
          <StarButton item={{ ticker: pick.ticker, name: pick.display_name, market: pick.market }} className="float-left -ml-8" />
          <p className="font-bold text-slate-900 tabular-nums">{pick.price_text}</p>
          <span className={`inline-block mt-0.5 rounded-md border px-2 py-0.5 text-xs font-semibold tabular-nums ${TONE_BADGE[tone]}`}>
            {pick.change_text}
          </span>
        </div>
      </div>

      {pick.chart_signals?.signals?.length > 0 && (
        <div className="mt-2"><SignalBadges signals={pick.chart_signals.signals} /></div>
      )}
      <StyleBadges results={pick.style_results} />

      {/* 종합 분석 판정: 상세 화면의 'AI 종합 분석'과 같은 계산 */}
      {pick.outlook?.reasons?.length > 0 && (
        <p className="mt-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-900 leading-relaxed">
          <span className="font-bold">종합 분석 긍정 </span>
          {pick.outlook.reasons.join(' · ')}
        </p>
      )}

      {/* 간단한 이유 */}
      <p className="mt-3 text-sm text-slate-700 leading-relaxed">
        <span className="font-semibold text-slate-900">추천 이유 </span>
        {pick.reason}
      </p>

      {/* 자세히 보기 */}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls={panelId}
        className="mt-3 self-start inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
      >
        {open ? '접기' : '자세히 보기'}
        <span aria-hidden="true" className={`transition-transform ${open ? 'rotate-180' : ''}`}>▾</span>
      </button>

      {open && (
        <div id={panelId} className="mt-3 border-t border-slate-100 pt-3 space-y-3">
          <div>
            <h5 className="text-xs font-bold text-slate-900 mb-2">어떤 뉴스 때문에 주목했나요?</h5>
            <ol className="space-y-3">
              {pick.evidence.map((ev, i) => (
                <li key={i} className="text-sm">
                  <p className="text-slate-800 leading-relaxed">
                    <span className="mr-1 font-bold text-up-600" aria-hidden="true">▲</span>
                    {ev.why}
                  </p>
                  <ul className="mt-1.5 space-y-1">
                    {ev.articles.map((a) => (
                      <li key={a.id}>
                        <a
                          href={a.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="group block rounded-lg bg-slate-50 px-2.5 py-1.5 hover:bg-slate-100"
                        >
                          <span className="block text-[13px] font-medium text-slate-800 group-hover:text-violet-300 leading-snug">
                            {a.title} <span aria-hidden="true">↗</span>
                            <span className="sr-only"> (새 탭에서 기사 열기)</span>
                          </span>
                          <span className="block text-[11px] text-slate-500 tabular-nums">
                            {[a.source, shortTime(a.published_at)].filter(Boolean).join(' · ')}
                          </span>
                        </a>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ol>
          </div>
          {pick.risk && (
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 leading-relaxed">
              <span className="font-bold">주의할 점 </span>{pick.risk}
            </p>
          )}
          <button
            type="button"
            onClick={() => onSelectStock?.({ ticker: pick.ticker, name: pick.display_name })}
            className="text-sm font-semibold text-violet-300 hover:underline cursor-pointer"
          >
            차트·지표 상세 보기 →
          </button>
        </div>
      )}
    </li>
  );
}

/** 홈 화면: 오늘의 AI 추천 종목 */
export function TodayPicks({ onSelectStock, priceBand }) {
  // 켜 둔 투자 스타일을 서버에 알려서, 그 스타일을 모두 합격한 종목만 받음 (스타일을 바꾸면 다시 거름, 그동안 이전 카드는 유지)
  const enabled = useEnabledStyles();
  const { data, loading: busy, error } = useLivePoll((signal) => fetchTodayPicks(enabled, signal), 0, [enabled.join(',')], true);
  const loading = busy && !data;
  const picks = (data?.picks ?? []).filter((p) => inBand(p.price_krw, priceBand));
  const filtered = priceBand && priceBand.key !== 'all';

  return (
    <section aria-labelledby="today-title" aria-busy={loading} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-6 min-w-0">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 id="today-title" className="text-xl font-bold text-slate-900">
          오늘의 AI 추천 종목
        </h3>
        {data?.generated_at && (
          <p className="text-xs text-slate-500 tabular-nums">
            최근 48시간 뉴스 {data.news_count}건 분석 · {data.generated_at.slice(11)} 기준
            {data.stale && <span className="ml-1 text-amber-700">(갱신 지연 중{data.stale_reason ? `: ${data.stale_reason}` : ''})</span>}
          </p>
        )}
      </div>

      {loading && (
        <div className="mt-4">
          <p className="text-sm text-slate-600">AI가 최근 뉴스를 읽고 종목을 고르는 중이에요… 종목마다 과거 성적까지 확인하느라 처음에는 30초~1분 걸려요.</p>
          <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3" aria-hidden="true">
            {[0, 1, 2].map((i) => <div key={i} className="h-44 rounded-xl bg-slate-100 animate-pulse" />)}
          </div>
        </div>
      )}

      {!loading && (error || !data?.picks?.length) && !data?.style_gate && (
        <p role="alert" className="mt-4 py-6 text-center text-sm text-slate-600">
          {error || data?.error || '오늘의 추천 종목을 만들지 못했어요. 잠시 후 새로고침해 주세요.'}
        </p>
      )}

      {!loading && data?.style_gate && <StyleGateNote gate={data.style_gate} emptyLabel="오늘의 AI 추천" />}

      {data?.picks?.length > 0 && (
        <>
          {data.market_summary && (
            <p className="mt-4 text-sm text-slate-700 leading-relaxed">
              <span className="font-semibold text-slate-900">오늘의 흐름 </span>
              {data.market_summary}
            </p>
          )}
          {filtered && (
            <p className="mt-3 text-xs text-slate-600">
              <b>{priceBand.label}</b> 가격대만 보여주고 있어요 ({data.picks.length}개 중 {picks.length}개)
            </p>
          )}
          {picks.length === 0 ? (
            <p className="mt-4 rounded-xl bg-slate-50 py-6 text-center text-sm text-slate-600">
              오늘 추천 중에는 {priceBand?.label} 가격대 종목이 없어요. 가격대를 바꾸거나, 위에서 키워드로 검색하면 이 가격대 안에서 골라 드려요.
            </p>
          ) : (
            <ul className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3 items-start">
              {picks.map((p) => <PickCard key={p.ticker} pick={p} onSelectStock={onSelectStock} />)}
            </ul>
          )}
          <p className="mt-3 text-[11px] text-slate-500 leading-relaxed">
            실제 상장 여부와 근거 기사를 확인한 뒤, 'AI 종합 분석'(호재 뉴스 뒤 과거 성적·지금 뉴스·차트 신호 성적)에서 나쁜 신호가 없는 종목만 보여줘요
            {data.screened_from ? ` (뉴스로 고른 ${data.screened_from}개 중 ${data.picks.length}개 통과)` : ''}.
            1시간마다 새로 분석해요.
          </p>
          {/* 유의사항: 눈에 크게 띄지 않게 맨 아래에 작게 */}
          <p role="note" className="mt-1 text-[11px] text-slate-500 leading-relaxed">
            참고용 추천일 뿐이에요. 통과했다고 오른다는 뜻은 아니고, 뉴스는 이미 주가에 반영됐을 수 있고 AI가 기사를 잘못 해석할 수도 있어요. 투자 판단과 책임은 본인에게 있어요.
          </p>
        </>
      )}
      <PickRecord />
    </section>
  );
}

const pct = (v) => (v == null ? '-' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`);

/** AI 추천 성적표: 지금까지의 추천이 같은 기간 시장(코스피·S&P 500)보다 나았는지 */
function PickRecord() {
  const { data } = useLivePoll((signal) => fetchPickRecord(signal), 0, ['record']);
  if (!data || data.error) return null;
  const rows = [[5, '5거래일 뒤'], [20, '20거래일 뒤']].map(([h, label]) => ({ h, label, s: data.summary?.[h] || { count: 0 } }));
  const scored = rows.some((r) => r.s.count > 0);

  return (
    <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
      <h4 className="text-sm font-bold text-slate-900">AI 추천 성적표</h4>
      {!data.total ? (
        <p className="mt-1 text-xs text-slate-600">오늘부터 추천을 기록해요. 5거래일이 지나면 시장과 비교한 성적이 여기 나와요.</p>
      ) : !scored ? (
        <p className="mt-1 text-xs text-slate-600">{data.since}부터 {data.total}개를 기록했어요. 가장 오래된 추천이 5거래일을 넘기면 성적이 나와요.</p>
      ) : (
        <>
          <p className="mt-1 text-xs text-slate-600">{data.since}부터 기록한 추천 {data.total}개를, 추천한 날 종가에 샀다고 보고 같은 기간 {data.bench?.KR}·{data.bench?.US}와 비교했어요.</p>
          <table className="mt-3 w-full text-sm tabular-nums">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="py-1 font-semibold">기간</th><th className="py-1 font-semibold">채점</th>
                <th className="py-1 font-semibold">평균 수익률</th><th className="py-1 font-semibold">시장 대비</th><th className="py-1 font-semibold">시장보다 나음</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ h, label, s }) => (
                <tr key={h} className="border-t border-slate-200">
                  <td className="py-1.5 text-slate-700">{label}</td>
                  <td className="py-1.5 text-slate-700">{s.count}개</td>
                  <td className="py-1.5 text-slate-900">{s.count ? pct(s.avg_ret) : '-'}</td>
                  <td className={`py-1.5 font-semibold ${s.avg_excess > 0 ? 'text-up-600' : s.avg_excess < 0 ? 'text-down-600' : 'text-slate-600'}`}>{s.count ? `${s.avg_excess > 0 ? '+' : ''}${s.avg_excess}%p` : '-'}</td>
                  <td className="py-1.5 text-slate-900">{s.count ? `${s.beat_ratio}%` : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
            채점한 추천이 30개보다 적으면 우연일 가능성이 커요. 시장 대비가 몇 달 동안 꾸준히 플러스일 때만 의미가 있어요.
          </p>
        </>
      )}
    </div>
  );
}
