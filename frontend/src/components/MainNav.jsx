import React, { useEffect, useRef, useState } from 'react';

const NAV_ITEMS = [
  { id: 'market', label: '시장' },
  { id: 'screener', label: '주식 카테고리' },
  { id: 'simulator', label: '시뮬레이터', icon: '🎮' },
  { id: 'watchlist', label: '내 관심목록', icon: '★' },
  { id: 'news', label: '뉴스' },
  { id: 'education', label: 'AI 주식교육' },
  { id: 'alerts', label: '알림' },
  { id: 'calendar', label: '캘린더' },
];

const MORE_ITEMS = [
  { id: 'insiders', label: '미국 의원 · 유명 투자자 거래', desc: '의원 주식 공시와 13F 보유 현황' },
  { id: 'about', label: '이용 안내 · 유의사항', desc: '데이터 출처와 한계' },
];

/** 주요 메뉴 줄: 시장 · 내 관심목록 · 뉴스 · AI 주식교육 · 알림 · 캘린더 · 더보기 */
export function MainNav({ view, onChange, alertBadge }) {
  const [moreOpen, setMoreOpen] = useState(false);
  const moreRef = useRef(null);
  const moreActive = MORE_ITEMS.some((m) => m.id === view);

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onDown = (e) => !moreRef.current?.contains(e.target) && setMoreOpen(false);
    const onKey = (e) => e.key === 'Escape' && setMoreOpen(false);
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey); };
  }, [moreOpen]);

  const tab = (active) =>
    `relative inline-flex shrink-0 cursor-pointer items-center gap-1 whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-blue-600 ${
      active ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-700 hover:text-blue-700'
    }`;

  return (
    <nav aria-label="주요 메뉴" className="-mx-1 flex items-center overflow-x-auto px-1 [scrollbar-width:none]">
      {NAV_ITEMS.map((it) => (
        <button key={it.id} type="button" onClick={() => onChange(it.id)} aria-current={view === it.id ? 'page' : undefined} className={tab(view === it.id)}>
          {it.icon && <span aria-hidden="true" className="text-amber-500">{it.icon}</span>}
          {it.label}
          {it.id === 'alerts' && alertBadge > 0 && (
            <span className="ml-0.5 rounded-full bg-red-600 px-1.5 text-[11px] font-bold leading-4 text-white" aria-label={`새 알림 ${alertBadge}개`}>{alertBadge}</span>
          )}
        </button>
      ))}

      <div ref={moreRef} className="relative shrink-0">
        <button type="button" onClick={() => setMoreOpen((v) => !v)} aria-haspopup="menu" aria-expanded={moreOpen} className={tab(moreActive)}>
          더보기 <span aria-hidden="true" className={`text-[10px] transition-transform ${moreOpen ? 'rotate-180' : ''}`}>▾</span>
        </button>
        {moreOpen && (
          <ul role="menu" className="absolute left-0 top-full z-50 mt-0.5 w-72 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
            {MORE_ITEMS.map((m) => (
              <li key={m.id} role="none">
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => { setMoreOpen(false); onChange(m.id); }}
                  className="block w-full cursor-pointer rounded-lg px-3 py-2 text-left hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none"
                >
                  <span className="block text-sm font-semibold text-slate-900">{m.label}</span>
                  <span className="block text-xs text-slate-500">{m.desc}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </nav>
  );
}
