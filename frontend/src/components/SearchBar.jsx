import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Sparkles, Star } from 'lucide-react';
import { fetchSearch } from '../api';
import { addRecent, clearRecent, useRecent, useWatchlist } from '../utils/watchlist';

const DEBOUNCE_MS = 200;
const squash = (s) => (s || '').replace(/\s+/g, '').toLowerCase();

/**
 * 헤더 검색창: 글자를 치면 종목 후보가 뜨고(국내·미국), 마지막 항목으로 'AI 키워드 분석'을 고를 수 있어요.
 * - 종목 이름·티커·종목 코드가 맞으면 첫 종목이, 아니면 'AI 분석' 항목이 미리 선택돼 있어요 (Enter가 하는 일이 눈에 보임)
 * - Ctrl+K(맥은 ⌘K)로 어디서든 바로 입력, ↑↓ 이동 · Enter 선택 · Esc 닫기
 */
export function SearchBar({ keyword, setKeyword, onSearch, isLoading, onPickStock }) {
  const inputRef = useRef(null);
  const wrapRef = useRef(null);
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [res, setRes] = useState({ q: '', items: [], error: false });
  const [act, setAct] = useState({ key: '', idx: null });      // 사용자가 화살표로 고른 위치 (같은 후보 목록에서만 유효)
  const recent = useRecent();
  const watch = useWatchlist();

  const q = keyword.trim();

  // 글자를 멈추면 종목 후보를 불러옴 (이전 요청은 취소)
  useEffect(() => {
    if (!q) return undefined;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      fetchSearch(q, ctrl.signal)
        .then((d) => setRes({ q, items: d.items || [], error: false }))
        .catch((e) => e.name !== 'AbortError' && setRes({ q, items: [], error: true }));
    }, DEBOUNCE_MS);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [q]);

  // Ctrl+K / ⌘K
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
        setOpen(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // 바깥을 누르면 닫기
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => !wrapRef.current?.contains(e.target) && setOpen(false);
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [open]);

  const loaded = res.q === q;
  const found = res.items;
  // 선택할 수 있는 항목들: 종목들(검색 결과, 글자가 없으면 최근 본 종목) + (글자를 쳤을 때) 마지막의 AI 분석
  const options = useMemo(() => {
    const stocks = q ? (loaded ? found : []) : recent;
    const list = stocks.map((s) => ({ kind: 'stock', ...s }));
    if (q) list.push({ kind: 'ai' });
    return list;
  }, [q, loaded, found, recent]);

  // 처음 선택돼 있을 항목: 이름·티커가 정확히 같거나 앞부분이 같은 종목이 있으면 그 종목, 아니면 AI 분석
  const defaultIdx = useMemo(() => {
    if (!q) return null;
    const nq = squash(q);
    const hit = options.findIndex((o) => o.kind === 'stock' && (squash(o.name).startsWith(nq) || squash(o.ticker) === nq));
    return hit >= 0 ? hit : options.length - 1;
  }, [q, options]);
  const optKey = `${q}|${options.map((o) => o.ticker || o.kind).join(',')}`;
  const active = act.key === optKey && act.idx != null ? act.idx : defaultIdx;

  const pickStock = (s) => {
    const item = { ticker: s.ticker, name: s.name, market: s.market };
    addRecent(item);
    setOpen(false);
    setKeyword('');
    inputRef.current?.blur();
    onPickStock?.(item);
  };
  const choose = (o) => {
    if (!o) return;
    if (o.kind === 'stock') pickStock(o);
    else { setOpen(false); onSearch(); }
  };

  const onKeyDown = (e) => {
    if (e.key === 'Escape') { setOpen(false); return; }
    if (!options.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      setOpen(true);
      const cur = active ?? -1;
      const next = e.key === 'ArrowDown' ? (cur + 1) % options.length : (cur - 1 + options.length) % options.length;
      setAct({ key: optKey, idx: next });
    } else if (e.key === 'Enter' && open && active != null) {
      e.preventDefault();
      choose(options[active]);
    }
  };

  const showList = open && (q ? true : recent.length > 0);
  const status = !q ? '' : !loaded ? '찾는 중' : `종목 ${res.items.length}개`;
  const optId = (i) => `${listId}-opt-${i}`;

  return (
    <div ref={wrapRef} className="relative w-full">
      <form
        role="search"
        onSubmit={(e) => { e.preventDefault(); setOpen(false); onSearch(); }}
        className="flex w-full items-center rounded-lg border border-slate-300 bg-white pl-3 pr-1 shadow-sm transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-200"
      >
        <svg aria-hidden="true" viewBox="0 0 20 20" className="h-4 w-4 shrink-0 text-slate-500" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="9" cy="9" r="6" /><path d="m14 14 4 4" strokeLinecap="round" />
        </svg>
        <label htmlFor="keyword-input" className="sr-only">종목 이름이나 키워드 검색</label>
        <input
          ref={inputRef}
          id="keyword-input"
          name="keyword"
          type="search"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showList}
          aria-controls={listId}
          aria-activedescendant={showList && active != null ? optId(active) : undefined}
          enterKeyHint="search"
          autoComplete="off"
          value={keyword}
          onChange={(e) => { setKeyword(e.target.value); setOpen(true); }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder="종목·키워드 검색"
          className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm text-slate-900 placeholder-slate-500 focus:outline-none [&::-webkit-search-cancel-button]:hidden"
        />
        <kbd className="mr-1 hidden shrink-0 rounded border border-slate-200 px-1.5 py-0.5 text-[11px] font-medium text-slate-500 sm:inline" aria-hidden="true">Ctrl+K</kbd>
        <button
          type="submit"
          disabled={isLoading}
          title="입력한 키워드를 AI로 분석해요"
          aria-label={isLoading ? '분석 중' : 'AI 키워드 분석'}
          className="my-1 shrink-0 cursor-pointer rounded-md bg-blue-600 px-3 py-1 text-sm font-semibold text-white transition-colors hover:bg-blue-700 disabled:bg-blue-300"
        >
          {isLoading ? <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white align-middle" aria-hidden="true" /> : '분석'}
        </button>
      </form>
      <p className="sr-only" role="status">{status}</p>

      {showList && (
        <ul id={listId} role="listbox" aria-label={q ? '검색 결과' : '최근 본 종목'}
            className="absolute left-0 right-0 top-full z-[60] mt-1 max-h-[26rem] overflow-y-auto rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
          {!q && (
            <li role="presentation" className="flex items-center justify-between px-3 pb-1 pt-2 text-xs font-bold text-slate-500">
              최근 본 종목
              <button type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => clearRecent()} className="cursor-pointer font-semibold text-slate-500 hover:text-red-600">지우기</button>
            </li>
          )}
          {q && !loaded && <li role="presentation" className="px-3 py-2 text-sm text-slate-500">종목을 찾는 중…</li>}
          {q && loaded && res.items.length === 0 && <li role="presentation" className="px-3 py-2 text-sm text-slate-500">{res.error ? '종목 검색을 불러오지 못했어요.' : '맞는 종목이 없어요.'}</li>}

          {options.map((o, i) => (
            <li
              key={o.kind === 'ai' ? 'ai' : o.ticker}
              id={optId(i)}
              role="option"
              aria-selected={active === i}
              onMouseDown={(e) => e.preventDefault()}      // 클릭해도 입력창의 포커스를 잃지 않게
              onClick={() => choose(o)}
              onMouseMove={() => act.idx !== i && setAct({ key: optKey, idx: i })}
              className={`flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 ${active === i ? 'bg-blue-50' : ''} ${o.kind === 'ai' ? 'mt-1 border-t border-slate-100' : ''}`}
            >
              {o.kind === 'ai' ? (
                <>
                  <Sparkles size={18} aria-hidden="true" className="shrink-0 text-violet-400" />
                  <span className="min-w-0 text-sm text-slate-800">
                    <b className="break-all">&lsquo;{q}&rsquo;</b> 키워드로 <b>AI 분석</b>하기
                    <span className="block text-xs text-slate-500">관련 테마와 수혜주를 AI가 정리해요</span>
                  </span>
                </>
              ) : (
                <>
                  <span className="min-w-0 flex-1 truncate text-sm font-semibold text-slate-900">
                    {o.name}
                    {watch.some((w) => w.ticker === o.ticker) && <Star size={13} fill="currentColor" className="ml-1 inline text-amber-400" aria-label="관심목록에 있어요" />}
                  </span>
                  <span className="shrink-0 text-xs tabular-nums text-slate-500" translate="no">{o.ticker}</span>
                  <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600">{o.exchange || (o.market === 'US' ? '미국' : '국내')}</span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
