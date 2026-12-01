import React, { useEffect, useRef } from 'react';

/** 헤더에 들어가는 작은 검색창. Ctrl+K(맥은 ⌘K)로 어디서든 바로 입력 가능 */
export function SearchBar({ keyword, setKeyword, onSearch, isLoading }) {
  const inputRef = useRef(null);

  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <form
      role="search"
      onSubmit={(e) => { e.preventDefault(); onSearch(); }}
      className="flex w-full items-center rounded-lg border border-slate-300 bg-white pl-3 pr-1 shadow-sm transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-200"
    >
      <svg aria-hidden="true" viewBox="0 0 20 20" className="h-4 w-4 shrink-0 text-slate-500" fill="none" stroke="currentColor" strokeWidth="2">
        <circle cx="9" cy="9" r="6" /><path d="m14 14 4 4" strokeLinecap="round" />
      </svg>
      <label htmlFor="keyword-input" className="sr-only">분석할 키워드</label>
      <input
        ref={inputRef}
        id="keyword-input"
        name="keyword"
        type="search"
        enterKeyHint="search"
        autoComplete="off"
        value={keyword}
        onChange={(e) => setKeyword(e.target.value)}
        placeholder="키워드 검색"
        className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm text-slate-900 placeholder-slate-500 focus:outline-none [&::-webkit-search-cancel-button]:hidden"
      />
      <kbd className="mr-1 hidden shrink-0 rounded border border-slate-200 px-1.5 py-0.5 text-[11px] font-medium text-slate-500 sm:inline" aria-hidden="true">Ctrl+K</kbd>
      <button
        type="submit"
        disabled={isLoading}
        aria-label={isLoading ? '분석 중' : undefined}
        className="my-1 shrink-0 cursor-pointer rounded-md bg-blue-600 px-3 py-1 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:bg-blue-300"
      >
        {isLoading ? <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white align-middle" aria-hidden="true" /> : '분석'}
      </button>
    </form>
  );
}
