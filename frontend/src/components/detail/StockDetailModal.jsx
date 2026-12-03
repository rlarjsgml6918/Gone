import React, { useEffect, useRef, useState } from 'react';
import { fetchStockDetail } from '../../api';
import { changeTone, formatChange, TONE_BADGE } from '../../utils/format';
import { PriceChart } from './PriceChart';
import { KeyStats } from './KeyStats';
import { RelatedStocks } from './RelatedStocks';
import { NewsSummary, ArticleList } from './NewsSection';
import { SkeletonBlock } from './Skeleton';
import { ChartSignals } from './ChartSignals';
import { StockAnalysis } from './StockAnalysis';
import { StarButton } from '../StarButton';
import { CompanyProfile } from './CompanyProfile';

const PERIODS = [
  ['1d', '1일'], ['5d', '5일'], ['1m', '1개월'], ['6m', '6개월'], ['ytd', 'YTD'], ['1y', '1년'],
];

const stockKey = (s) => `${s.ticker || ''}|${s.name || ''}`;

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * 종목 상세 모달
 * - 시세·차트(market)와 관련주·뉴스(insights)를 동시에 요청해서 차트를 먼저 보여줌
 * - 관련 종목을 누르면 모달 안에서 그 종목으로 전환되고, '뒤로' 버튼으로 돌아올 수 있음
 */
export function StockDetailModal({ stock, onClose, onTrade }) {
  const [history, setHistory] = useState([stock]);
  const current = history[history.length - 1];
  const currentKey = stockKey(current);
  const [period, setPeriod] = useState('1m');

  // market 결과는 어느 종목·기간의 것인지 함께 저장 (기간 전환 중에는 이전 차트를 흐리게 유지)
  const [market, setMarket] = useState({ key: null, data: null, error: null });
  const [insights, setInsights] = useState({ key: null, data: null, error: null });

  // 시세·차트·지표
  useEffect(() => {
    const ctrl = new AbortController();
    const key = `${currentKey}|${period}`;
    fetchStockDetail({ ...current, period, include: 'market' }, ctrl.signal)
      .then((data) => setMarket({ key, data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setMarket({ key, data: null, error: e.message }));
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentKey, period]);

  // 관련주·뉴스·AI 요약 (기간과 무관)
  useEffect(() => {
    const ctrl = new AbortController();
    fetchStockDetail({ ...current, include: 'insights' }, ctrl.signal)
      .then((data) => setInsights({ key: currentKey, data, error: null }))
      .catch((e) => e.name !== 'AbortError' && setInsights({ key: currentKey, data: null, error: e.message }));
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentKey]);

  // 키보드 접근성: 열릴 때 모달로 포커스 이동, Tab은 모달 안에서만 순환, ESC로 닫기,
  // 닫히면 모달을 열었던 요소(카드)로 포커스 복귀. 배경 스크롤도 잠금.
  const dialogRef = useRef(null);
  useEffect(() => {
    const opener = document.activeElement;
    dialogRef.current?.focus();

    const onKey = (e) => {
      if (e.key === 'Escape') {
        onClose();
        return;
      }
      if (e.key !== 'Tab' || !dialogRef.current) return;
      const focusables = [...dialogRef.current.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement;
      if (e.shiftKey && (active === first || active === dialogRef.current)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      } else if (!dialogRef.current.contains(active)) {
        e.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = prevOverflow;
      if (opener instanceof HTMLElement && document.contains(opener)) opener.focus();
    };
  }, [onClose]);

  const sameStock = market.key?.startsWith(`${currentKey}|`);
  const m = sameStock ? market.data : null;                       // 다른 종목의 데이터는 보여주지 않음
  const marketLoading = market.key !== `${currentKey}|${period}`; // 지금 기간의 데이터가 아직 없음
  const ins = insights.key === currentKey ? insights.data : null;
  const insightsLoading = insights.key !== currentKey;
  const marketError = !marketLoading && market.error;

  // 헤더 제목: 한국어 이름 + (영어 이름). 데이터가 오기 전엔 카드에서 넘어온 이름을 사용
  const koName = m?.ko_name || ins?.ko_name || (current.name || current.ticker || '').replace(/\(.*\)$/, '');
  const enName = m?.en_name || ins?.en_name || null;
  const tone = changeTone(m?.quote?.change_rate);

  const openRelated = (next) => {
    setHistory((h) => [...h, next]);
    document.getElementById('stock-detail-scroll')?.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const goBack = () => setHistory((h) => (h.length > 1 ? h.slice(0, -1) : h));

  return (
    <div
      className="fixed inset-0 z-[100] bg-slate-900/50 backdrop-blur-sm flex items-start justify-center p-0 sm:p-6"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="stock-detail-title"
        id="stock-detail-scroll"
        ref={dialogRef}
        tabIndex={-1}
        className="bg-slate-50 w-full max-w-6xl h-full sm:h-auto sm:max-h-[calc(100vh-3rem)] overflow-y-auto overscroll-contain sm:rounded-2xl shadow-2xl focus:outline-none"
      >
        {/* 상단 헤더 */}
        <header className="sticky top-0 z-10 bg-white/95 backdrop-blur border-b border-slate-200 px-4 sm:px-7 py-3 sm:py-4">
          {/* 1행: 뒤로 · 종목명 · 닫기 */}
          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={history.length > 1 ? goBack : onClose}
              aria-label={history.length > 1 ? '이전 종목으로' : '목록으로'}
              className="shrink-0 h-9 px-2 -ml-2 rounded-lg text-sm font-medium text-slate-500 hover:text-slate-900 hover:bg-slate-100 flex items-center gap-1 cursor-pointer"
            >
              <span aria-hidden="true">←</span>
              <span className="hidden sm:inline">{history.length > 1 ? '이전 종목' : '목록으로'}</span>
            </button>
            <h2 id="stock-detail-title" className="flex-1 min-w-0 truncate text-lg sm:text-2xl font-extrabold text-slate-900 tracking-tight">
              {koName}
              {enName && <span className="ml-1.5 text-sm sm:text-base font-semibold text-slate-500">({enName})</span>}
            </h2>
            {m?.ticker && <StarButton item={{ ticker: m.ticker, name: koName, market: m.market }} />}
            {m?.ticker && onTrade && (
              <button
                type="button"
                onClick={() => onTrade({ ticker: m.ticker, name: koName, market: m.market })}
                className="shrink-0 cursor-pointer rounded-lg bg-red-600 px-3 py-1.5 text-sm font-bold text-white hover:bg-red-700"
              >
                가상 매수
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="닫기"
              className="shrink-0 w-9 h-9 rounded-full hover:bg-slate-100 text-slate-500 hover:text-slate-900 text-xl leading-none cursor-pointer"
            >
              ×
            </button>
          </div>

          {/* 2행: 현재가 · 등락률 · 티커 */}
          <div className="mt-1.5 sm:mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
            {m ? (
              <>
                <span className={`text-2xl sm:text-3xl font-extrabold tabular-nums ${m.quote.current_price == null ? 'text-slate-500' : 'text-slate-900'}`}>
                  {m.quote.price_text}
                </span>
                <span className={`px-2 py-0.5 sm:px-2.5 sm:py-1 rounded-lg border text-sm font-bold tabular-nums ${TONE_BADGE[tone]}`}>
                  전일 대비 {formatChange(m.quote.change_rate)}
                </span>
              </>
            ) : (
              <>
                <SkeletonBlock className="h-8 w-32" />
                <SkeletonBlock className="h-6 w-24" />
              </>
            )}
            <span className="flex items-center gap-2 text-xs text-slate-500 sm:ml-auto">
              {(m?.ticker || current.ticker) && (
                <span className="px-2 py-0.5 rounded-md bg-slate-100 font-mono" translate="no">{m?.ticker || current.ticker}</span>
              )}
              {m?.market && <span>{m.market === 'US' ? '미국 증시' : '한국 증시'}</span>}
            </span>
          </div>
        </header>

        <div className="px-4 pt-4 sm:px-7 sm:pt-6">
          <CompanyProfile ticker={m?.ticker || (/^[A-Za-z0-9.-]{1,7}$/.test(current.ticker || '') ? current.ticker : null)} />
        </div>

        {/* 데스크톱: [차트 | 관련 종목] / [뉴스 | (관련 종목 계속)]
            모바일: 차트 → 관련 종목 → 뉴스 순서로 쌓임 */}
        <div className="p-4 sm:p-7 grid gap-4 sm:gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
          <section
            aria-label="주가 차트와 핵심 지표"
            aria-busy={marketLoading}
            className="min-w-0 lg:col-start-1 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"
          >
              <div className="flex gap-1 mb-4 overflow-x-auto -mx-1 px-1" role="group" aria-label="차트 기간">
                {PERIODS.map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={period === value}
                    onClick={() => setPeriod(value)}
                    className={`shrink-0 px-2.5 sm:px-3 py-1.5 rounded-lg text-sm font-semibold transition-colors cursor-pointer ${
                      period === value ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {marketError ? (
                <div role="alert" className="h-72 flex items-center justify-center text-sm text-red-700 bg-red-50 rounded-xl px-4 text-center">
                  시세 정보를 불러오지 못했어요. 잠시 후 기간을 다시 눌러 주세요. ({market.error})
                </div>
              ) : m ? (
                <div className={`transition-opacity ${marketLoading ? 'opacity-40' : ''}`}>
                  <PriceChart
                    series={m.series}
                    period={m.period}
                    market={m.market}
                    baseline={m.baseline}
                    baselineLabel={m.baseline_label}
                  />
                </div>
              ) : (
                <SkeletonBlock className="h-72" />
              )}

              <div className="mt-5">
                {m ? <KeyStats stats={m.stats} market={m.market} /> : <SkeletonBlock className="h-36" />}
              </div>
              {m && <ChartSignals data={m.chart_signals} rules={m.signal_rules} market={m.market} />}
          </section>

          {/* 관련 종목: 데스크톱은 오른쪽 열 전체, 모바일은 차트 바로 아래 */}
          <aside
            aria-label="관련 종목"
            aria-busy={insightsLoading}
            className="min-w-0 lg:col-start-2 lg:row-start-1 lg:row-span-2 lg:sticky lg:top-28 self-start"
          >
            <RelatedStocks related={ins?.related} loading={insightsLoading} onSelect={openRelated} />
          </aside>

          <div aria-busy={insightsLoading} className="min-w-0 lg:col-start-1 space-y-4 sm:space-y-6">
            {/* 버튼을 눌렀을 때만 분석 (종목이 바뀌면 key로 초기화) */}
            <StockAnalysis key={currentKey} stock={current} market={m?.market} />
            {insights.error && insights.key === currentKey ? (
              <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 text-red-700 text-sm p-4">
                뉴스를 불러오지 못했어요. 창을 닫았다가 다시 열어 주세요. ({insights.error})
              </div>
            ) : (
              <>
                <NewsSummary summary={ins?.news_summary} loading={insightsLoading} />
                <ArticleList articles={ins?.articles} loading={insightsLoading} />
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
