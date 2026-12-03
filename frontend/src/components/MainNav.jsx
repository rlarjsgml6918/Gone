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
  { id: 'styles', label: '투자 스타일 헬퍼', desc: '대가들의 투자법으로 관심 종목 점검 (켜고 끄기)' },
  { id: 'insiders', label: '미국 의원 · 유명 투자자 거래', desc: '의원 주식 공시와 13F 보유 현황' },
  { id: 'about', label: '이용 안내 · 유의사항', desc: '데이터 출처와 한계' },
];

/** 주요 메뉴 줄: 시장 · 내 관심목록 · 뉴스 · AI 주식교육 · 알림 · 캘린더 · 더보기 */
export function MainNav({ view, onChange, alertBadge }) {
  const [moreOpen, setMoreOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ left: 0, top: 0 });
  const moreRef = useRef(null);
  const moreBtnRef = useRef(null);
  const moreActive = MORE_ITEMS.some((m) => m.id === view);

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onDown = (e) => !moreRef.current?.contains(e.target) && setMoreOpen(false);
    const onKey = (e) => e.key === 'Escape' && setMoreOpen(false);
    const close = () => setMoreOpen(false);   // 화면이 움직이면 떠 있는 목록이 어긋나므로 닫음
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    window.addEventListener('resize', close);
    window.addEventListener('scroll', close, true);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', close);
      window.removeEventListener('scroll', close, true);
    };
  }, [moreOpen]);

  // 메뉴 줄(overflow)에 잘리지 않게, 버튼 위치를 재서 화면 기준(fixed)으로 목록을 띄움
  const toggleMore = () => {
    if (!moreOpen) {
      const r = moreBtnRef.current?.getBoundingClientRect();
      if (r) setMenuPos({ left: Math.max(8, Math.min(r.left, window.innerWidth - 296)), top: r.bottom + 2 });
    }
    setMoreOpen((v) => !v);
  };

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
        <button ref={moreBtnRef} type="button" onClick={toggleMore} aria-haspopup="menu" aria-expanded={moreOpen} className={tab(moreActive)}>
          더보기 <span aria-hidden="true" className={`text-[10px] transition-transform ${moreOpen ? 'rotate-180' : ''}`}>▾</span>
        </button>
        {moreOpen && (
          <ul role="menu" style={{ left: menuPos.left, top: menuPos.top }} className="fixed z-[60] w-72 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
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

/** 모바일 메뉴: ☰ 버튼을 누르면 왼쪽에서 메뉴 목록이 펼쳐짐 (컴퓨터 화면에서는 숨김) */
export function MobileMenu({ view, onChange, alertBadge }) {
  const [open, setOpen] = useState(false);
  const openerRef = useRef(null);
  const closeRef = useRef(null);

  // 열리면 닫기 버튼으로 포커스, Esc로 닫기, 뒤쪽 화면 스크롤 잠금. 닫히면 ☰ 버튼으로 포커스 복귀
  useEffect(() => {
    if (!open) return undefined;
    const opener = openerRef.current;
    closeRef.current?.focus();
    const onKey = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = prev;
      opener?.focus();
    };
  }, [open]);

  const pick = (id) => {
    setOpen(false);
    onChange(id);
  };
  const item = (active) =>
    `flex w-full cursor-pointer items-center gap-2 rounded-xl px-4 py-3 text-left text-base font-semibold transition-colors ${
      active ? 'bg-blue-50 text-blue-700' : 'text-slate-800 hover:bg-slate-100'
    }`;

  return (
    <div className="sm:hidden">
      <button
        ref={openerRef}
        type="button"
        onClick={() => setOpen(true)}
        aria-label={alertBadge > 0 ? `메뉴 열기, 새 알림 ${alertBadge}개` : '메뉴 열기'}
        aria-haspopup="dialog"
        aria-expanded={open}
        className="relative flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-lg text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
      >
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <path d="M4 7h16M4 12h16M4 17h16" />
        </svg>
        {alertBadge > 0 && <span className="absolute right-1 top-1 h-2.5 w-2.5 rounded-full bg-red-600 ring-2 ring-white" aria-hidden="true" />}
      </button>

      {open && (
        <div className="fixed inset-0 z-[70]">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setOpen(false)} aria-hidden="true" />
          <nav role="dialog" aria-modal="true" aria-label="전체 메뉴" className="absolute inset-y-0 left-0 flex w-[19rem] max-w-[85vw] flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
              <p className="text-lg font-black tracking-tight text-blue-700" translate="no">Geoni's Stock Vibe</p>
              <button ref={closeRef} type="button" onClick={() => setOpen(false)} aria-label="메뉴 닫기"
                      className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full text-xl leading-none text-slate-500 hover:bg-slate-100">×</button>
            </div>
            <ul className="flex-1 space-y-0.5 overflow-y-auto p-2">
              {NAV_ITEMS.map((it) => (
                <li key={it.id}>
                  <button type="button" onClick={() => pick(it.id)} aria-current={view === it.id ? 'page' : undefined} className={item(view === it.id)}>
                    <span className="w-6 text-center" aria-hidden="true">{it.icon ?? '·'}</span>
                    {it.label}
                    {it.id === 'alerts' && alertBadge > 0 && (
                      <span className="ml-auto rounded-full bg-red-600 px-2 text-xs font-bold leading-5 text-white" aria-label={`새 알림 ${alertBadge}개`}>{alertBadge}</span>
                    )}
                  </button>
                </li>
              ))}
              <li role="presentation" className="px-4 pb-1 pt-4 text-xs font-bold text-slate-500">더보기</li>
              {MORE_ITEMS.map((m) => (
                <li key={m.id}>
                  <button type="button" onClick={() => pick(m.id)} aria-current={view === m.id ? 'page' : undefined} className={item(view === m.id)}>
                    <span className="w-6 text-center" aria-hidden="true">·</span>
                    <span>
                      {m.label}
                      <span className="block text-xs font-normal text-slate-500">{m.desc}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      )}
    </div>
  );
}
