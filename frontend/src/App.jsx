import React, { lazy, Suspense, useCallback, useRef, useState } from 'react';
import { Bot, TrendingUp } from 'lucide-react';
import { SearchBar } from './components/SearchBar';
import { ChatBot } from './components/ChatBot';
import { TrendSummary } from './components/TrendSummary';
import { StockList } from './components/StockList';
import { LoadingSpinner } from './components/LoadingSpinner';
import { MarketDashboard } from './components/MarketDashboard';
import { RankingBoard } from './components/market/RankingBoard';
import { ScreenerPage } from './components/pages/ScreenerPage';
import { SimulatorPage } from './components/pages/SimulatorPage';
import { PriceBandFilter } from './components/PriceBandFilter';
import { BottomTabBar, MainNav, MobileMenu } from './components/MainNav';
import { MarketClock } from './components/MarketClock';
import { WatchlistPage } from './components/pages/WatchlistPage';
import { NewsPage } from './components/pages/NewsPage';
import { EducationPage } from './components/pages/EducationPage';
import { AlertsPage } from './components/pages/AlertsPage';
import { CalendarPage } from './components/pages/CalendarPage';
import { AboutPage, InsidersPage } from './components/pages/MorePages';
import { StylesPage } from './components/pages/StylesPage';
import { KisPage } from './components/pages/KisPage';
import { SettingsPage } from './components/pages/SettingsPage';
import { PRICE_BANDS, inBand } from './utils/priceBand';
import { useAlertWatcher } from './utils/useAlertWatcher';
import { clearChat, useAlerts } from './utils/watchlist';
import { getSettings } from './utils/settings';
import { API_BASE_URL, authGuard } from './api';

// 상세 모달(차트 라이브러리 포함)은 카드를 처음 눌렀을 때만 불러와서 첫 화면을 가볍게 유지
const StockDetailModal = lazy(() =>
  import('./components/detail/StockDetailModal').then((m) => ({ default: m.StockDetailModal })),
);

export function App() {
  // view: market(시장) | watchlist | news | education | alerts | calendar | insiders · about(더보기) | search(키워드 분석 결과)
  const [view, setView] = useState(() => getSettings().startView);   // 설정 > 처음 보는 화면
  const [chatOpen, setChatOpen] = useState(false);       // AI 주식 헬퍼 챗봇 패널
  const [menuOpen, setMenuOpen] = useState(false);       // 폰 전체 메뉴 시트
  const closeMenu = useCallback(() => setMenuOpen(false), []);
  const closeChat = useCallback(() => {
    setChatOpen(false);
    if (!getSettings().chatSave) clearChat();   // 설정 > AI 헬퍼 > 대화 저장을 껐다면 닫을 때 지움
  }, []);
  const [simDraft, setSimDraft] = useState(null);       // 상세 화면에서 '가상 매수'를 눌렀을 때 주문 창에 미리 채울 종목
  const [alertDraft, setAlertDraft] = useState(null);   // 관심목록에서 '알림'을 눌렀을 때 알림 화면에 미리 채울 종목
  const [keyword, setKeyword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [trendSummary, setTrendSummary] = useState('');
  const [stocks, setStocks] = useState([]);
  const [selectedStock, setSelectedStock] = useState(null); // { ticker, name }
  const [priceBand, setPriceBand] = useState(PRICE_BANDS[0]);   // 추천 종목 가격대 (1주 가격, 원)
  const [searchedBand, setSearchedBand] = useState(PRICE_BANDS[0]); // 마지막 검색 때 쓴 가격대
  const [error, setError] = useState(null); // { title, message } — 팝업 대신 화면 안에 표시
  const closeDetail = useCallback(() => setSelectedStock(null), []);

  useAlertWatcher();
  const newAlerts = useAlerts().filter((a) => a.triggeredAt && !a.seen).length;

  // 가격대를 바꾸면 이미 받은 결과도 바로 그 가격대만 보여줌 (서버가 붙여 준 원화 기준 price_krw로 비교)
  const visibleCategories = stocks
    .map((c) => ({ ...c, stocks: c.stocks.filter((s) => inBand(s.price_krw, priceBand)) }))
    .filter((c) => c.stocks.length > 0);
  const searchId = useRef(0); // 검색 요청 번호: 화면을 옮긴 뒤 늦게 도착한 이전 결과를 버리기 위함

  const scrollTop = () => window.scrollTo({ top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });

  // 메뉴 이동: 열린 상세 화면과 오류를 닫고 맨 위로
  const go = (next) => {
    setView(next);
    setError(null);
    setSelectedStock(null);
    scrollTop();
  };

  // 홈(시장)으로: 검색 결과·오류·열린 상세 화면을 모두 초기화
  const goHome = () => {
    searchId.current += 1;
    setKeyword('');
    setIsLoading(false);
    setTrendSummary('');
    setStocks([]);
    go('market');
  };

  // 종목 상세 화면의 '가상 매수'에서 시뮬레이터로: 그 종목을 주문 창에 채워서 이동
  const goTrade = (stock) => {
    setSimDraft(stock);
    go('simulator');
  };

  const goAlert = (stock) => {
    setAlertDraft(stock);
    go('alerts');
  };

  const handleSearch = async () => {
    if (!keyword.trim()) {
      setError({ title: '키워드를 입력해주세요', message: '관심 있는 주제를 입력하면 분석을 시작해요.' });
      document.getElementById('keyword-input')?.focus();
      return;
    }

    const myId = ++searchId.current;
    setError(null);
    setIsLoading(true);
    setView('search');
    setSelectedStock(null);
    setTrendSummary('');
    setStocks([]);

    try {
      const params = new URLSearchParams({ keyword });
      if (priceBand.min != null) params.set('min_price', priceBand.min);
      if (priceBand.max != null) params.set('max_price', priceBand.max);
      setSearchedBand(priceBand);
      const response = authGuard(await fetch(`${API_BASE_URL}/api/analyze?${params}`, { credentials: 'include' }));
      const responseText = await response.text();
      if (myId !== searchId.current) return; // 그 사이 다른 화면으로 이동했거나 새 검색을 시작함

      let data;
      try {
        data = JSON.parse(responseText);
      } catch {
        throw new Error('서버 응답을 읽지 못했어요. 백엔드 서버가 켜져 있는지 확인해 주세요.');
      }

      if (data.error) {
        setError({ title: '분석하지 못했어요', message: data.error });
        setView('market');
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
      setView('market');
    } finally {
      if (myId === searchId.current) setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col text-slate-900 font-sans pb-[calc(4.25rem+env(safe-area-inset-bottom))] sm:pb-0">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50">
        {/* 맨 위 줄: 현재 시각과 한국·미국 장 상태 (왼쪽 상단) */}
        <div className="border-b border-slate-100">
          <div className="max-w-7xl mx-auto px-3 sm:px-6 py-1.5">
            <MarketClock />
          </div>
        </div>

        {/* 메뉴(모바일) · 로고 · 검색 */}
        <div className="max-w-7xl mx-auto px-3 sm:px-6 py-2 sm:py-2.5 flex items-center gap-2 sm:gap-6">
          <button
            type="button"
            onClick={goHome}
            aria-label="Geoni's Stock Vibe 홈으로 이동"
            className="flex shrink-0 items-center gap-2 rounded-lg -ml-1 px-1 cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-[10px] bg-blue-500 text-white" aria-hidden="true">
              <TrendingUp size={18} strokeWidth={2.6} />
            </span>
            <span className="hidden sm:inline text-[17px] font-extrabold tracking-tight text-slate-900 whitespace-nowrap" translate="no">
              Geoni's Stock Vibe
            </span>
          </button>
          <div className="min-w-0 flex-1 max-w-xl">
            <SearchBar keyword={keyword} setKeyword={setKeyword} onSearch={handleSearch} isLoading={isLoading} onPickStock={setSelectedStock} />
          </div>
          {/* AI 주식 헬퍼 챗봇 열기 */}
          <button
            type="button"
            onClick={() => setChatOpen(true)}
            aria-label="AI 주식 헬퍼 열기"
            aria-haspopup="dialog"
            title="AI 주식 헬퍼"
            className="flex h-10 shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-xl bg-slate-100 px-2.5 text-slate-700 transition-colors hover:bg-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 sm:px-3"
          >
            <Bot size={20} strokeWidth={2} aria-hidden="true" />
            <span className="hidden text-sm font-semibold lg:inline">AI 헬퍼</span>
          </button>
        </div>

        {/* 주요 메뉴 (컴퓨터·태블릿 화면. 모바일은 위의 ☰ 메뉴를 씀) */}
        <div className="hidden border-t border-slate-100 sm:block">
          <div className="max-w-7xl mx-auto px-4 sm:px-6">
            <MainNav view={view} onChange={go} alertBadge={newAlerts} />
          </div>
        </div>
      </header>

      <main className="flex-1 w-full max-w-7xl mx-auto px-3 sm:px-6 py-4 sm:py-6">
        {error && (
          <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 flex items-start gap-3">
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

        {/* 시장: 추천 · 증시 현황. 언마운트하지 않고 hidden으로만 숨겨서 다시 돌아오면 바로 보임 */}
        <div hidden={view !== 'market'} className="space-y-4 sm:space-y-6">
          <RankingBoard active={view === 'market'} onSelectStock={setSelectedStock} priceBand={priceBand} onPriceBand={setPriceBand} />
          <MarketDashboard />
        </div>

        {view === 'search' && (
          <div>
            <PriceBandFilter value={priceBand} onChange={setPriceBand} />
            {isLoading && <LoadingSpinner />}
            {!isLoading && (
              <>
                <TrendSummary summary={trendSummary} />
                {priceBand.key !== searchedBand.key && (
                  <div className="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-violet-200">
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
              </>
            )}
          </div>
        )}

        {view === 'screener' && <ScreenerPage onSelectStock={setSelectedStock} />}
        {view === 'simulator' && <SimulatorPage key={simDraft?.ticker || 'sim'} draft={simDraft} onSelectStock={setSelectedStock} onGoStyles={() => go('styles')} />}
        {view === 'watchlist' &&<WatchlistPage onSelectStock={setSelectedStock} onAlert={goAlert} onGoStyles={() => go('styles')} />}
        {view === 'news' && <NewsPage />}
        {view === 'education' && <EducationPage />}
        {view === 'alerts' && <AlertsPage key={alertDraft?.ticker || 'new'} draft={alertDraft} />}
        {view === 'calendar' && <CalendarPage />}
        {view === 'insiders' && <InsidersPage onSelectStock={setSelectedStock} />}
        {view === 'about' && <AboutPage />}
        {view === 'styles' && <StylesPage onGoWatchlist={() => go('watchlist')} />}
        {view === 'kis' && <KisPage onSelectStock={setSelectedStock} />}
        {view === 'settings' && <SettingsPage />}
      </main>

      {/* AI 주식 헬퍼: 답에 나온 종목을 누르면 상세 화면이 챗봇 위에 열림 (상세 모달이 더 높은 층) */}
      <BottomTabBar view={view} onChange={go} alertBadge={newAlerts} menuOpen={menuOpen} onOpenMenu={() => setMenuOpen(true)} />
      <MobileMenu view={view} onChange={go} alertBadge={newAlerts} open={menuOpen} onClose={closeMenu} />
      <ChatBot open={chatOpen} onClose={closeChat} onSelectStock={setSelectedStock} />

      {/* 종목 상세 모달 (key로 종목이 바뀌면 내부 상태 초기화) */}
      {selectedStock && (
        <Suspense
          fallback={
            <div role="status" className="fixed inset-0 z-[100] bg-black/40 flex items-center justify-center">
              <span className="rounded-xl bg-white px-4 py-3 text-sm font-medium text-slate-700 shadow-lg">상세 정보를 여는 중…</span>
            </div>
          }
        >
          <StockDetailModal
            key={`${selectedStock.ticker}|${selectedStock.name}`}
            stock={selectedStock}
            onClose={closeDetail}
            onTrade={goTrade}
          />
        </Suspense>
      )}

      <footer className="border-t border-slate-200 bg-white py-5 text-center text-slate-500 text-xs">
        <p>© 2026 Geoni's Stock Vibe · 참고용 분석이며 투자 판단과 책임은 본인에게 있어요.</p>
      </footer>
    </div>
  );
}

export default App;
