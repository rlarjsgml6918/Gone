import React, { useState } from 'react';
import { SearchBar } from './components/SearchBar';
import { TrendSummary } from './components/TrendSummary';
import { StockList } from './components/StockList';
import { LoadingSpinner } from './components/LoadingSpinner';

// 백엔드 주소: frontend/.env 에 VITE_API_URL=... 로 바꿀 수 있음 (없으면 로컬 개발 서버)
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

export function App() {
  const [keyword, setKeyword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [trendSummary, setTrendSummary] = useState('');
  const [stocks, setStocks] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);

  const handleSearch = async () => {
    if (!keyword.trim()) {
      alert('검색할 키워드를 입력해주세요!');
      return;
    }

    setIsLoading(true);
    setHasSearched(true);
    setTrendSummary('');
    setStocks([]);

    try {
      const response = await fetch(`${API_BASE_URL}/api/analyze?keyword=${encodeURIComponent(keyword)}`);
      const responseText = await response.text();

      let data;
      try {
        data = JSON.parse(responseText);
      } catch (e) {
        throw new Error(`서버 응답이 올바른 JSON이 아닙니다: ${responseText.substring(0, 100)}...`);
      }

      if (data.error) {
        alert(`서버 오류: ${data.error}`);
        setIsLoading(false);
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
        throw new Error(`AI 분석 결과 파싱 실패: ${jsonErr.message}\n원문: ${raw.substring(0, 150)}...`);
      }

      setTrendSummary(aiData.trend_summary || []);
      setStocks(aiData.categories || []);
    } catch (error) {
      console.error('API Error:', error);
      alert(`[분석 에러 발생]\n${error.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 font-sans">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-3xl">🚀</span>
            <h1 className="text-2xl font-black bg-gradient-to-r from-blue-600 to-indigo-600 bg-clip-text text-transparent">
              Geoni's Stock Vibe
            </h1>
          </div>
          <span className="text-sm font-medium text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
            AI Stock & Trend Analyzer
          </span>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-10">
        <div className="text-center mb-8">
          <h2 className="text-3xl font-extrabold text-slate-900 tracking-tight mb-3">
            실시간 뉴스 기반 AI 수혜주 발굴
          </h2>
          <p className="text-slate-600 text-lg max-w-2xl mx-auto">
            관심 있는 키워드를 입력하시면 대장주부터 숨은 수혜주까지 AI가 심층 분석해 드립니다.
          </p>
        </div>

        <SearchBar keyword={keyword} setKeyword={setKeyword} onSearch={handleSearch} isLoading={isLoading} />

        {isLoading && <LoadingSpinner />}

        {!isLoading && hasSearched && (
          <div className="transition-all animate-fadeIn">
            <TrendSummary summary={trendSummary} />
            <StockList categories={stocks} />
          </div>
        )}

        {!hasSearched && !isLoading && (
          <div className="text-center py-20 text-slate-400">
            <p className="text-lg">상단 검색창에 키워드를 입력하고 분석을 시작해보세요.</p>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-6 text-center text-slate-400 text-sm">
        <p>© 2026 Geoni's Stock Vibe. All rights reserved.</p>
      </footer>
    </div>
  );
}

export default App;
