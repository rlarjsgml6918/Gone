import React, { useEffect, useRef, useState } from 'react';
import { fetchStockAnalysis, fetchStockInsight } from '../../api';
import { formatPrice } from '../../utils/format';
import { useEnabledStyles } from '../../utils/watchlist';
import { InsightDebate, InsightRecent, InsightTypes } from './StockInsight';

const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`);
const md = (iso) => (iso ? `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}` : '');

// 판정 색: 가격 등락 색(빨강/파랑)과 헷갈리지 않게 따로
const VERDICT_STYLE = {
  better: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  worse: 'border-amber-200 bg-amber-50 text-amber-900',
  same: 'border-slate-200 bg-slate-50 text-slate-700',
  few: 'border-slate-200 bg-slate-50 text-slate-600',
};
const VERDICT_SHORT = { better: '평소보다 좋음', worse: '평소보다 나쁨', same: '평소와 비슷', few: '표본 부족' };

function Section({ title, children }) {
  return (
    <section className="border-t border-slate-100 pt-4">
      <h4 className="mb-2 text-sm font-bold text-slate-900">{title}</h4>
      {children}
    </section>
  );
}

function StatBox({ label, s }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2 tabular-nums">
      <p className="text-[11px] text-slate-500">{label}</p>
      <p className="font-bold text-slate-900">{s?.up_ratio == null ? '—' : `${s.up_ratio}% 상승`}</p>
      <p className="text-xs text-slate-600">평균 {pct(s?.avg_pct)}{s?.count ? ` · ${s.count}번` : ''}</p>
    </div>
  );
}

function InsightLoading() {
  return <div role="status" className="h-20 animate-pulse rounded-lg bg-slate-100"><span className="sr-only">뉴스 유형별 기록을 모으는 중</span></div>;
}

function Result({ d, market, ins }) {
  const nt = d.news_track;
  const pr = d.price_range;
  const signals = Object.values(d.signal_track?.signals || {}).sort((a, b) => b.count - a.count);
  const rangePos = pr ? Math.min(100, Math.max(0, ((pr.last - pr.low) / (pr.high - pr.low)) * 100)) : 0;

  return (
    <div className="space-y-4">
      {/* 한 줄 정리 + 코드가 계산한 판정 */}
      <div className={`rounded-xl border px-4 py-3 ${VERDICT_STYLE[nt.verdict.verdict]}`}>
        {d.summary && <p className="font-semibold leading-relaxed">{d.summary}</p>}
        <p className="mt-1 text-sm">{nt.verdict.text}</p>
      </div>

      <Section title="① 최근 1년 급등·급락과 그 이유">
        {d.events.length === 0 ? (
          <p className="text-sm text-slate-600">하루 ±4% 넘게 움직인 날이 없었어요.</p>
        ) : (
          <ul className="space-y-2.5">
            {d.events.map((e) => (
              <li key={e.date} className="text-sm">
                <div className="flex items-baseline gap-2">
                  <span className="text-xs text-slate-500 tabular-nums">{e.date}</span>
                  <span className={`rounded px-1.5 py-0.5 text-xs font-bold tabular-nums ${e.change_pct > 0 ? 'bg-up-50 text-up-700' : 'bg-down-50 text-down-700'}`}>
                    {e.change_pct > 0 ? '급등' : '급락'} {pct(e.change_pct)}
                  </span>
                </div>
                <p className="mt-0.5 text-slate-800">{e.reason || '뉴스에서 이유를 확인하지 못했어요.'}</p>
                {e.articles?.filter((a) => e.evidence_ids?.includes(a.id)).slice(0, 2).map((a) => (
                  <a key={a.url} href={a.url} target="_blank" rel="noopener noreferrer"
                     className="mt-0.5 block truncate text-xs text-violet-300 hover:underline">
                    {a.title}<span className="sr-only"> (새 탭)</span>
                  </a>
                ))}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="② 이런 뉴스 뒤 주가는 보통">
        {ins.status === 'done' ? <InsightTypes d={ins.data} /> : ins.status === 'error' ? (
          <>
            <p className="mb-2 text-xs text-slate-500">뉴스 유형별 기록을 못 만들어서 호재 기사 성적표만 보여 드려요. ({ins.error})</p>
        <div className="grid grid-cols-2 gap-2">
          <StatBox label={`호재 기사 뒤 (지난 1년 ${nt.headline_count}건 기사)`} s={nt.stats} />
          <StatBox label="아무 날이나 샀을 때 (비교 기준)" s={nt.baseline} />
        </div>
        {nt.misses?.length > 0 && (
          <div className="mt-3">
            <p className="mb-1 text-xs font-semibold text-slate-600">기사는 좋았지만 실제로는 떨어진 사례</p>
            <ul className="space-y-1">
              {nt.misses.map((m) => (
                <li key={m.url} className="flex items-baseline gap-2 text-xs">
                  <span className="shrink-0 tabular-nums text-slate-500">{md(m.date)}</span>
                  <a href={m.url} target="_blank" rel="noopener noreferrer" className="min-w-0 flex-1 truncate text-slate-800 hover:text-violet-300 hover:underline">
                    {m.title}
                  </a>
                  <span className="shrink-0 font-bold tabular-nums text-violet-300">20일 뒤 {pct(m.return_pct)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
          </>
        ) : <InsightLoading />}
      </Section>


      <Section title="③ 지금 뉴스">
        <p className="text-xs text-slate-500 mb-1">
          최근 기사 중 호재 표현 {d.current_news.positive}건 · 악재 표현 {d.current_news.negative}건
        </p>
        <p className="text-sm text-slate-800 leading-relaxed">{d.current_view || '최근 뉴스를 해석하지 못했어요.'}</p>
        {ins.status === 'done' && <InsightRecent d={ins.data} />}
      </Section>

      {pr && (
        <Section title="④ 예상 가격 범위 (변동 폭 참고용)">
          <p className="text-sm text-slate-800">
            최근 {pr.lookback}일처럼 움직인다면 {pr.horizon}거래일 뒤 가격은 대략{' '}
            <b className="tabular-nums">{formatPrice(pr.low, market)} ~ {formatPrice(pr.high, market)}</b> 사이예요.
          </p>
          <div className="relative mt-2 h-2 rounded-full bg-gradient-to-r from-down-200 via-slate-200 to-up-200" aria-hidden="true">
            <span className="absolute -top-1 h-4 w-1.5 -translate-x-1/2 rounded-full bg-slate-900" style={{ left: `${rangePos}%` }} />
          </div>
          <div className="mt-1 flex justify-between text-[11px] text-slate-500 tabular-nums">
            <span>{formatPrice(pr.low, market)}</span><span>현재 {formatPrice(pr.last, market)}</span><span>{formatPrice(pr.high, market)}</span>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            변동성 <b>{pr.grade}</b> (연 {pr.annual_vol_pct}%) · 오를지 내릴지 맞히는 숫자가 아니라 얼마나 출렁이는지를 보여줘요.
          </p>

          {signals.length > 0 && (
            <div className="mt-3 overflow-x-auto">
              <p className="mb-1 text-xs font-semibold text-slate-600">이 종목에서 차트 신호가 떴을 때 20거래일 뒤 성적 (최근 2년)</p>
              <table className="w-full text-xs tabular-nums">
                <thead>
                  <tr className="text-left text-slate-500">
                    <th className="py-1 font-medium">신호</th><th className="font-medium">횟수</th>
                    <th className="font-medium">상승 비율</th><th className="font-medium">평균</th><th className="font-medium">판정</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {signals.map((s) => (
                    <tr key={s.label}>
                      <td className="py-1 font-semibold text-slate-800">{s.label}</td>
                      <td>{s.count}번</td><td>{s.up_ratio}%</td><td>{pct(s.avg_pct)}</td>
                      <td className="text-slate-600">{VERDICT_SHORT[s.verdict.verdict]}</td>
                    </tr>
                  ))}
                  <tr className="text-slate-500">
                    <td className="py-1">평소 (아무 날)</td><td>{d.signal_track.baseline.count}번</td>
                    <td>{d.signal_track.baseline.up_ratio}%</td><td>{pct(d.signal_track.baseline.avg_pct)}</td><td>비교 기준</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </Section>
      )}

      <Section title="⑤ 언제 들어갈까 · 사자 vs 팔자 토론">
        {ins.status === 'done' ? <InsightDebate d={ins.data} /> : ins.status === 'error'
          ? <p className="text-sm text-slate-600">토론을 만들지 못했어요. {ins.error}</p> : <InsightLoading />}
      </Section>

      <p className="text-[11px] text-slate-500 leading-relaxed">
        과거에 실제로 어땠는지 보여주는 성적표일 뿐, 앞으로도 그럴 거라는 예측이나 매수 추천이 아니에요.
        뉴스는 기사 제목만 분석했고, 판정은 AI가 아니라 계산으로 정했어요. 토론과 투자 대가 관점은 AI가 그 숫자로 정리했어요. 데이터 {d.data_from} ~ {d.data_to} · {d.generated_at} 분석
      </p>
    </div>
  );
}

/** 종목 상세 화면의 'AI 종합 분석' (버튼을 눌렀을 때만 분석) */
export function StockAnalysis({ stock, market, ticker }) {
  const styles = useEnabledStyles();
  const [state, setState] = useState({ status: 'idle', data: null, error: null });
  const [ins, setIns] = useState({ status: 'idle', data: null, error: null });
  const ctrl = useRef(null);
  useEffect(() => () => ctrl.current?.abort(), []);

  // 종합 분석과 뉴스 유형별 반응·토론을 동시에 요청. 한쪽이 실패해도 다른 쪽은 보여줌
  const run = () => {
    ctrl.current?.abort();
    ctrl.current = new AbortController();
    const { signal } = ctrl.current;
    setState({ status: 'loading', data: null, error: null });
    setIns(ticker ? { status: 'loading', data: null, error: null } : { status: 'error', data: null, error: '종목 코드를 확인하지 못했어요.' });
    fetchStockAnalysis(stock, signal)
      .then((data) => setState({ status: 'done', data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ status: 'error', data: null, error: e.message }));
    if (ticker) {
      fetchStockInsight(ticker, styles, signal)
        .then((data) => setIns({ status: 'done', data, error: null }))
        .catch((e) => e.name !== 'AbortError' && setIns({ status: 'error', data: null, error: e.message }));
    }
  };

  return (
    <section aria-labelledby="analysis-title" aria-busy={state.status === 'loading'} className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <h3 id="analysis-title" className="font-bold text-slate-900">AI 종합 분석</h3>
      {state.status === 'idle' && (
        <>
          <p className="mt-1 text-sm text-slate-600">
            급등·급락 이유, 계약·실적·자사주 같은 뉴스 뒤 주가가 보통 어땠는지, 지금 뉴스, 예상 가격 범위, 언제 들어가는 게 과거에 나았는지와 사자·팔자 토론까지 한 번에 분석해요.
          </p>
          <button type="button" onClick={run}
                  className="mt-3 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 cursor-pointer">
            AI 종합 분석 보기
          </button>
          <p className="mt-1 text-[11px] text-slate-500">처음에는 30초쯤 걸려요. 결과는 하루 동안 저장돼요.</p>
        </>
      )}
      {state.status === 'loading' && (
        <div className="mt-2" role="status">
          <p className="text-sm text-slate-600">과거 1년 뉴스와 주가를 대조하는 중이에요… 10~30초 정도 걸려요.</p>
          <div className="mt-3 space-y-2" aria-hidden="true">
            {[0, 1, 2].map((i) => <div key={i} className="h-16 rounded-xl bg-slate-100 animate-pulse" />)}
          </div>
        </div>
      )}
      {state.status === 'error' && (
        <div role="alert" className="mt-2 text-sm text-slate-700">
          분석하지 못했어요. {state.error}
          <button type="button" onClick={run} className="ml-2 font-semibold text-violet-300 hover:underline cursor-pointer">다시 시도</button>
        </div>
      )}
      {state.status === 'done' && state.data && <div className="mt-3"><Result d={state.data} market={market} ins={ins} /></div>}
    </section>
  );
}
