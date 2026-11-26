import React from 'react';

export function SearchBar({ keyword, setKeyword, onSearch, isLoading }) {
  return (
    <div className="max-w-2xl mx-auto mb-10">
      <div className="flex shadow-lg rounded-2xl overflow-hidden border border-slate-200 bg-white p-2 transition-shadow focus-within:ring-2 focus-within:ring-blue-500">
        <label htmlFor="keyword-input" className="sr-only">분석할 키워드</label>
        <input
          id="keyword-input"
          name="keyword"
          type="search"
          enterKeyHint="search"
          autoComplete="off"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          placeholder="예: 자율주행, K뷰티, AI 안경…"
          className="min-w-0 flex-1 px-3 sm:px-4 py-3 text-base sm:text-lg text-slate-800 placeholder-slate-500 focus:outline-none bg-transparent"
        />
        <button
          onClick={onSearch}
          disabled={isLoading}
          aria-label={isLoading ? '분석 중' : undefined}
          className="shrink-0 whitespace-nowrap bg-blue-600 hover:bg-blue-700 text-white font-semibold px-5 sm:px-8 py-3 rounded-xl transition-colors shadow-md disabled:bg-blue-300 flex items-center justify-center sm:min-w-[120px]"
        >
          {isLoading ? (
            <svg aria-hidden="true" className="animate-spin h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
          ) : (
            "분석 시작"
          )}
        </button>
      </div>
    </div>
  );
}
