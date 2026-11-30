import React, { lazy, Suspense, useCallback, useRef, useState } from 'react';
import { SearchBar } from './components/SearchBar';
import { TrendSummary } from './components/TrendSummary';
import { StockList } from './components/StockList';
import { LoadingSpinner } from './components/LoadingSpinner';
import { MarketDashboard } from './components/MarketDashboard';
import { TodayPicks } from './components/TodayPicks';
import { PriceBandFilter } from './components/PriceBandFilter';
import { PRICE_BANDS, inBand } from './utils/priceBand';
import { MarketClock } from './components/MarketClock';
import { API_BASE_URL } from './api';

// 상세 모달(차트 라이브러리 포함)은 카드를 처음 눌렀을 때만 불러와서 첫 화면을 가볍게 유지
const StockDetailModal = lazy(() =>
  import('./components/detail/StockDetailModal').then((m) => ({ default: m.StockDetailModal })),
);

export function App() {
  const [keyword, setKeyword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [trendSummary, setTrendSummary] = useState('');
  const [stocks, setStocks] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [selectedStock, setSelectedStock] = useState(null); // { ticker, name }
  const [priceBand, setPriceBand] = useState(PRICE_BANDS[0]);   // 추천 종목 가격대 (1주 가격, 원)
  const [searchedBand, setSearchedBand] = useState(PRICE_BANDS[0]); // 마지막 검색 때 쓴 가격대
  const [error, setError] = useState(null); // { title, message } — 팝업 대신 화면 안에 표시
  const closeDetail = useCallback(() => setSelectedStock(null), []);
  // 가격대를 바꾸면 이미 받은 결과도 바로 그 가격대만 보여줌 (서버가 붙여 준 원화 기준 price_krw로 비교)
  const visibleCategories = stocks
    .map((c) => ({ ...c, stocks: c.stocks.filter((s) => inBand(s.price_krw, priceBand)) }))
    .filter((c) => c.stocks.length > 0);
  const searchId = useRef(0); // 검색 요청 번호: 홈으로 돌아간 뒤 늦게 도착한 이전 결과를 버리기 위함

  // 홈으로: 검색 결과·오류·열린 상세 화면을 모두 초기화하고 맨 위로 이동
  const goHome = () => {
    searchId.current += 1;
    setKeyword('');
    setIsLoading(false);
    setTrendSummary('');
    setStocks([]);
    setHasSearched(false);
    setError(null);
    setSelectedStock(null);
    window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };

  const handleSearch = async () => {
    if (!keyword.trim()) {
      setError({ title: '키워드를 입력해주세요', message: '예: 자율주행, K뷰티, AI 안경처럼 관심 있는 주제를 입력하면 분석을 시작해요.' });
      document.getElementById('keyword-input')?.focus();
      return;
    }

    const myId = ++searchId.current;
    setError(null);
    setIsLoading(true);
    setHasSearched(true);
    setTrendSummary('');
    setStocks([]);

    try {
      const params = new URLSearchParams({ keyword });
      if (priceBand.min != null) params.set('min_price', priceBand.min);
      if (priceBand.max != null) params.set('max_price', priceBand.max);
      setSearchedBand(priceBand);
      const response = await fetch(`${API_BASE_URL}/api/analyze?${params}`);
      const responseText = await response.text();
      if (myId !== searchId.current) return; // 그 사이 홈으로 이동했거나 새 검색을 시작함

      let data;
      try {
        data = JSON.parse(responseText);
      } catch {
        throw new Error('서버 응답을 읽지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.');
      }

      if (data.error) {
        setError({ title: '분석하지 못했어요', message: data.error });
        setHasSearched(false);
        return;
      }

      let raw = data.ai_analysis;
      if (typeof raw === 'string') {
        raw = raw.replace(/```json\n?/g, '').replace(/```/g, '').trim();
      }

      let aiData;
      try {
        aiData = JSON.parse(raw);
      } catch (jsonErr) {
        console.error('AI 분석 결과 파싱 실패:', jsonErr, raw);
        throw new Error('AI 응답 형식이 올바르지 않아요. 잠시 후 다시 시도해 주세요.');
      }

      setTrendSummary(aiData.trend_summary || []);
      setStocks(aiData.categories || []);
    } catch (err) {
      if (myId !== searchId.current) return;
      console.error('API Error:', err);
      const offline = err instanceof TypeError; // fetch 자체 실패 = 서버 연결 불가
      setError({
        title: '분석 중 문제가 생겼어요',
        message: offline
          ? '서버에 연결하지 못했어요. 백엔드 서버(127.0.0.1:8000)가 켜져 있는지 확인한 뒤 다시 시도해 주세요.'
          : err.message,
      });
      setHasSearched(false);
    } finally {
      if (myId === searchId.current) setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 font-sans">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 sm:py-4 flex items-center justify-between gap-3">
          {/* 로고를 누르면 홈으로 */}
          <button
            type="button"
            onClick={goHome}
            aria-label="Geoni's Stock Vibe 홈으로 이동"
            className="flex items-center gap-3 rounded-lg -ml-1 px-1 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
          >
            <span className="text-3xl" aria-hidden="true">🚀</span>
            <span className="text-xl sm:text-2xl font-black tracking-tight text-blue-700 whitespace-nowrap" translate="no">
              Geoni's Stock Vibe
            </span>
          </button>
          <div className="flex items-center gap-3">
            <span className="hidden md:inline text-sm font-medium text-slate-600 bg-slate-100 px-3 py-1 rounded-full">
              AI Stock & Trend Analyzer
            </span>
            <nav aria-label="주요 메뉴">
              <button
                type="button"
                onClick={goHome}
                aria-current={!hasSearched && !isLoading ? 'page' : undefined}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-semibold transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
                  !hasSearched && !isLoading ? 'bg-blue-600 text-white' : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <span aria-hidden="true">🏠</span> 홈
              </button>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 py-10">
        <div className="text-center mb-8">
          <h2 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-3">
            실시간 뉴스 기반 AI 수혜주 발굴
          </h2>
          <p className="text-slate-600 text-lg max-w-2xl mx-auto">
            관심 있는 키워드를 입력하시면 대장주부터 숨은 수혜주까지 AI가 심층 분석해 드립니다.
          </p>
        </div>

        <SearchBar keyword={keyword} setKeyword={setKeyword} onSearch={handleSearch} isLoading={isLoading} />
        <PriceBandFilter value={priceBand} onChange={setPriceBand} />

        {error && (
          <div
            role="alert"
            className="max-w-2xl mx-auto -mt-4 mb-8 rounded-xl border border-red-200 bg-red-50 px-4 py-3 flex items-start gap-3"
          >
            <div className="flex-1 min-w-0">
              <p className="font-semibold text-red-700">{error.title}</p>
              <p className="mt-0.5 text-sm text-red-700/90">{error.message}</p>
            </div>
            <button
              type="button"
              onClick={() => setError(null)}
              aria-label="오류 메시지 닫기"
              className="shrink-0 w-8 h-8 -mr-1 rounded-lg text-red-600 hover:bg-red-100 cursor-pointer"
            >
              ×
            </button>
          </div>
        )}

        {isLoading && <LoadingSpinner />}

        {!isLoading && hasSearched && (
          <div>
            <TrendSummary summary={trendSummary} />
            {priceBand.key !== searchedBand.key && (
              <div className="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-blue-900">
                <span>가격대를 <b>{priceBand.label}</b>(으)로 바꿨어요. 지금은 기존 결과에서 이 가격대만 보여주고 있어요.</span>
                <button type="button" onClick={handleSearch}
                        className="rounded-lg bg-blue-600 px-3 py-1 font-semibold text-white hover:bg-blue-700 cursor-pointer">
                  이 가격대로 다시 분석
                </button>
              </div>
            )}
            {visibleCategories.length === 0 && stocks.length > 0 ? (
              <p className="py-10 text-center text-slate-600">
                {priceBand.label} 가격대에 맞는 추천 종목이 없어요. 위의 '이 가격대로 다시 분석'을 눌러 보세요.
              </p>
            ) : (
              <StockList categories={visibleCategories} onSelectStock={setSelectedStock} />
            )}
          </div>
        )}

        {/* 시장 대시보드: 검색 전에는 검색창 바로 아래, 검색 후에는 분석 결과 아래에 표시 */}
        <div className={hasSearched || isLoading ? 'mt-12 pt-8 border-t border-slate-200' : ''}>
          {/* 오늘의 AI 추천 종목 → 시장 대시보드 순서. 종목을 누르면 상세 화면이 열림 */}
          <div className="space-y-4 sm:space-y-6">
            <MarketClock />
            <TodayPicks onSelectStock={setSelectedStock} priceBand={priceBand} />
            <MarketDashboard onSelectStock={setSelectedStock} />
          </div>
        </div>
      </main>

      {/* 종목 상세 모달 (key로 종목이 바뀌면 내부 상태 초기화) */}
      {selectedStock && (
        <Suspense
          fallback={
            <div role="status" className="fixed inset-0 z-[100] bg-slate-900/40 flex items-center justify-center">
              <span className="rounded-xl bg-white px-4 py-3 text-sm font-medium text-slate-700 shadow-lg">상세 정보를 여는 중…</span>
            </div>
          }
        >
          <StockDetailModal
            key={`${selectedStock.ticker}|${selectedStock.name}`}
            stock={selectedStock}
            onClose={closeDetail}
          />
        </Suspense>
      )}

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-6 text-center text-slate-500 text-sm">
        <p>© 2026 Geoni's Stock Vibe. All rights reserved.</p>
      </footer>
    </div>
  );
}

export default App;
