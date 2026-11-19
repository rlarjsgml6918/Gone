import React from 'react';

export function SearchBar({ keyword, setKeyword, onSearch, isLoading }) {
  return (
    <div className="max-w-2xl mx-auto mb-10">
      <div className="flex shadow-lg rounded-2xl overflow-hidden border border-slate-200 bg-white p-2 transition-all focus-within:ring-2 focus-within:ring-blue-500">
        <input
          type="text"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && onSearch()}
          placeholder="키워드를 입력하세요 (예: 자율주행, K뷰티, AI 안경)"
          className="flex-grow px-4 py-3 text-lg text-slate-800 placeholder-slate-400 focus:outline-none bg-transparent"
        />
        <button
          onClick={onSearch}
          disabled={isLoading}
          className="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-8 py-3 rounded-xl transition-all shadow-md hover:shadow-lg disabled:bg-blue-300 flex items-center justify-center min-w-[120px]"
        >
          {isLoading ? (
            <svg className="animate-spin h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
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
