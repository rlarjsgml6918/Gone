import React, { useEffect, useRef, useState } from 'react';
import { useSettings } from '../utils/settings';
import { Bell, Calendar, ChevronDown, GraduationCap, Info, LayoutGrid, Landmark, Menu, Newspaper, Settings, SlidersHorizontal, Star, TrendingUp, Wallet, Gamepad2, X } from 'lucide-react';

const NAV_ITEMS = [
  { id: 'market', label: '시장', Icon: TrendingUp },
  { id: 'screener', label: '주식 카테고리', Icon: LayoutGrid },
  { id: 'kis', label: '내 실계좌', Icon: Wallet },
  { id: 'watchlist', label: '내 관심목록', Icon: Star },
  { id: 'news', label: '뉴스', Icon: Newspaper },
  { id: 'education', label: 'AI 주식교육', Icon: GraduationCap },
  { id: 'alerts', label: '알림', Icon: Bell },
  { id: 'calendar', label: '캘린더', Icon: Calendar },
  { id: 'settings', label: '설정', Icon: Settings },
];

const MORE_ITEMS = [
  { id: 'styles', label: '투자 대가 헬퍼', desc: '유명 투자자 42명 도감 · 투자법으로 관심 종목 점검', Icon: SlidersHorizontal },
  { id: 'simulator', label: '시뮬레이터', desc: '가상 계좌 200만원으로 모의투자 연습', Icon: Gamepad2 },
  { id: 'insiders', label: '미국 의원 · 유명 투자자 거래', desc: '의원 주식 공시와 13F 보유 현황', Icon: Landmark },
  { id: 'about', label: '이용 안내 · 유의사항', desc: '데이터 출처와 한계', Icon: Info },
];

// 간편 화면에서 남기는 메뉴 (설정 > 간편 화면)
const SIMPLE_IDS = ['market', 'kis', 'watchlist', 'news', 'settings'];

// 폰 하단 탭: 가장 자주 쓰는 네 곳 + '전체'(나머지 메뉴)
const TAB_IDS = ['market', 'kis', 'watchlist', 'news'];

// 컴퓨터 메뉴 줄이 너무 길어서(10개) 덜 자주 쓰는 곳은 '더보기'로 (폰 전체 메뉴는 그대로)
const DESKTOP_MORE_DESC = {
  education: 'AI가 풀어 주는 주식 기초 수업',
  calendar: '증시 휴장일과 주요 일정',
  settings: '테마 · 상승·하락 색 · 간편 화면',
};

/** 주요 메뉴 줄 (컴퓨터·태블릿): 글자 중심, 지금 보는 곳은 진하게 */
export function MainNav({ view, onChange, alertBadge }) {
  const { simple } = useSettings();
  const navItems = simple ? NAV_ITEMS.filter((n) => SIMPLE_IDS.includes(n.id)) : NAV_ITEMS.filter((n) => !DESKTOP_MORE_DESC[n.id]);
  const moreItems = [...NAV_ITEMS.filter((n) => DESKTOP_MORE_DESC[n.id]).map((n) => ({ ...n, desc: DESKTOP_MORE_DESC[n.id] })), ...MORE_ITEMS];
  const [moreOpen, setMoreOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ left: 0, top: 0 });
  const moreRef = useRef(null);
  const moreBtnRef = useRef(null);
  const moreActive = !simple && moreItems.some((m) => m.id === view);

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
      if (r) setMenuPos({ left: Math.max(8, Math.min(r.left, window.innerWidth - 312)), top: r.bottom + 4 });
    }
    setMoreOpen((v) => !v);
  };

  const tab = (active) =>
    `relative inline-flex shrink-0 cursor-pointer items-center gap-1 whitespace-nowrap border-b-2 px-3 py-3 text-[15px] transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-blue-600 ${
      active ? 'border-slate-900 font-bold text-slate-900' : 'border-transparent font-semibold text-slate-500 hover:text-slate-900'
    }`;

  return (
    <nav aria-label="주요 메뉴" className="-mx-1 flex items-center overflow-x-auto px-1 [scrollbar-width:none]">
      {navItems.map((it) => (
        <button key={it.id} type="button" onClick={() => onChange(it.id)} aria-current={view === it.id ? 'page' : undefined} className={tab(view === it.id)}>
          {it.label}
          {it.id === 'alerts' && alertBadge > 0 && (
            <span className="ml-0.5 rounded-full bg-red-500 px-1.5 text-[11px] font-bold leading-4 text-white" aria-label={`새 알림 ${alertBadge}개`}>{alertBadge}</span>
          )}
        </button>
      ))}

      <div ref={moreRef} className={`relative shrink-0 ${simple ? 'hidden' : ''}`}>
        <button ref={moreBtnRef} type="button" onClick={toggleMore} aria-haspopup="menu" aria-expanded={moreOpen} className={tab(moreActive)}>
          더보기 <ChevronDown size={14} aria-hidden="true" className={`transition-transform ${moreOpen ? 'rotate-180' : ''}`} />
        </button>
        {moreOpen && (
          <ul role="menu" style={{ left: menuPos.left, top: menuPos.top }} className="fixed z-[60] w-80 rounded-2xl bg-white p-2 shadow-[0_8px_30px_rgba(0,0,0,0.5)] ring-1 ring-slate-200">
            {moreItems.map((m) => (
              <li key={m.id} role="none">
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => { setMoreOpen(false); onChange(m.id); }}
                  className="flex w-full cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5 text-left hover:bg-slate-100 focus-visible:bg-slate-100 focus-visible:outline-none"
                >
                  <m.Icon size={20} aria-hidden="true" className="shrink-0 text-slate-500" />
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold text-slate-900">{m.label}</span>
                    <span className="block text-xs text-slate-500">{m.desc}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </nav>
  );
}

/** 폰 하단 탭바 (화면 맨 아래에 고정). 컴퓨터에서는 숨김 */
export function BottomTabBar({ view, onChange, alertBadge, menuOpen, onOpenMenu }) {
  const tabs = TAB_IDS.map((id) => NAV_ITEMS.find((n) => n.id === id));
  const inMore = !TAB_IDS.includes(view);
  const btn = (active) =>
    `relative flex min-w-0 flex-1 cursor-pointer flex-col items-center justify-center gap-0.5 pb-1.5 pt-2 text-[11px] font-semibold transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-blue-600 ${
      active ? 'text-slate-900' : 'text-slate-500'
    }`;
  return (
    <nav aria-label="하단 메뉴" className="fixed inset-x-0 bottom-0 z-[65] border-t border-slate-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur sm:hidden">
      <ul className="mx-auto flex max-w-xl">
        {tabs.map((t) => (
          <li key={t.id} className="flex min-w-0 flex-1">
            <button type="button" onClick={() => onChange(t.id)} aria-current={view === t.id ? 'page' : undefined} className={btn(view === t.id)}>
              <t.Icon size={24} strokeWidth={view === t.id ? 2.4 : 2} aria-hidden="true" fill={t.id === 'watchlist' && view === t.id ? 'currentColor' : 'none'} />
              <span className="truncate">{t.label.replace('내 ', '')}</span>
            </button>
          </li>
        ))}
        <li className="flex min-w-0 flex-1">
          <button type="button" onClick={onOpenMenu} aria-haspopup="dialog" aria-expanded={menuOpen}
                  aria-label={alertBadge > 0 ? `전체 메뉴 열기, 새 알림 ${alertBadge}개` : '전체 메뉴 열기'} className={btn(inMore || menuOpen)}>
            <span className="relative">
              <Menu size={24} strokeWidth={inMore || menuOpen ? 2.4 : 2} aria-hidden="true" />
              {alertBadge > 0 && <span className="absolute -right-1 -top-0.5 h-2.5 w-2.5 rounded-full bg-red-500 ring-2 ring-white" aria-hidden="true" />}
            </span>
            <span>전체</span>
          </button>
        </li>
      </ul>
    </nav>
  );
}

/** 폰 전체 메뉴: 아래에서 올라오는 시트. 하단 탭바의 '전체'를 누르면 열림 */
export function MobileMenu({ view, onChange, alertBadge, open, onClose }) {
  const closeRef = useRef(null);
  const { simple } = useSettings();
  const navItems = simple ? NAV_ITEMS.filter((n) => SIMPLE_IDS.includes(n.id)) : NAV_ITEMS;

  // 열리면 닫기 버튼으로 포커스, Esc로 닫기, 뒤쪽 화면 스크롤 잠금
  useEffect(() => {
    if (!open) return undefined;
    closeRef.current?.focus();
    const onKey = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = prev;
    };
  }, [open, onClose]);

  if (!open) return null;
  const pick = (id) => { onClose(); onChange(id); };
  const row = (active) =>
    `flex w-full cursor-pointer items-center gap-3 rounded-2xl px-3 py-3 text-left transition-colors ${active ? 'bg-slate-100' : 'hover:bg-slate-50'}`;

  return (
    <div className="fixed inset-0 z-[70] sm:hidden">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} aria-hidden="true" />
      <nav role="dialog" aria-modal="true" aria-label="전체 메뉴"
           className="absolute inset-x-0 bottom-0 flex max-h-[88vh] flex-col rounded-t-3xl bg-white pb-[env(safe-area-inset-bottom)] shadow-[0_-8px_30px_rgba(0,0,0,0.5)]">
        <div className="flex items-center justify-between px-5 pb-1 pt-4">
          <p className="text-lg font-bold text-slate-900" translate="no">전체</p>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="메뉴 닫기"
                  className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full text-slate-500 hover:bg-slate-100">
            <X size={22} aria-hidden="true" />
          </button>
        </div>
        <ul className="flex-1 overflow-y-auto px-2 pb-3">
          {navItems.map((it) => (
            <li key={it.id}>
              <button type="button" onClick={() => pick(it.id)} aria-current={view === it.id ? 'page' : undefined} className={row(view === it.id)}>
                <it.Icon size={22} aria-hidden="true" className="shrink-0 text-slate-500" />
                <span className="flex-1 text-base font-semibold text-slate-900">{it.label}</span>
                {it.id === 'alerts' && alertBadge > 0 && (
                  <span className="rounded-full bg-red-500 px-2 text-xs font-bold leading-5 text-white" aria-label={`새 알림 ${alertBadge}개`}>{alertBadge}</span>
                )}
              </button>
            </li>
          ))}
          {!simple && <li role="presentation" className="px-3 pb-1 pt-4 text-xs font-bold text-slate-500">더보기</li>}
          {(simple ? [] : MORE_ITEMS).map((m) => (
            <li key={m.id}>
              <button type="button" onClick={() => pick(m.id)} aria-current={view === m.id ? 'page' : undefined} className={row(view === m.id)}>
                <m.Icon size={22} aria-hidden="true" className="shrink-0 text-slate-500" />
                <span className="min-w-0 flex-1">
                  <span className="block text-base font-semibold text-slate-900">{m.label}</span>
                  <span className="block text-xs text-slate-500">{m.desc}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
