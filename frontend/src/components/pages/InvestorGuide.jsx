import React, { useEffect, useMemo, useState } from 'react';
import { ChevronDown, Star } from 'lucide-react';
import { fetchInvestorProfiles } from '../../api';
import { toggleFavInvestor, toggleStyle, useEnabledStyles, useFavInvestors } from '../../utils/watchlist';

const chip = (on) =>
  `shrink-0 cursor-pointer whitespace-nowrap rounded-full border px-3 py-1.5 text-sm font-semibold transition-colors ${
    on ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'}`;

function RuleSwitch({ on, onChange, label }) {
  return (
    <button type="button" role="switch" aria-checked={on} aria-label={label} onClick={onChange}
            className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition-colors ${on ? 'bg-blue-600' : 'bg-slate-300'}`}>
      <span className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${on ? 'translate-x-6' : 'translate-x-1'}`} aria-hidden="true" />
    </button>
  );
}

function InvestorCard({ p, open, onToggle, fav, ruleOn }) {
  const panelId = `inv-${p.id}`;
  return (
    <li className={`rounded-xl border bg-white transition-colors ${open ? 'border-blue-300' : 'border-slate-200'}`}>
      <div className="flex items-stretch">
        <button type="button" aria-expanded={open} aria-controls={panelId} onClick={onToggle}
                className="flex min-w-0 flex-1 cursor-pointer items-start gap-2 p-3.5 text-left sm:p-4">
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-baseline gap-x-2">
              <span className="text-base font-bold text-slate-900">{p.name}</span>
              <span className="text-xs text-slate-500">{p.en}</span>
            </span>
            <span className="mt-0.5 block text-sm leading-snug text-slate-700">{p.tagline}</span>
          </span>
          <ChevronDown size={18} aria-hidden="true" className={`mt-1 shrink-0 text-slate-500 transition-transform ${open ? 'rotate-180' : ''}`} />
        </button>
        <button type="button" onClick={() => toggleFavInvestor(p.id)} aria-pressed={fav}
                aria-label={`${p.name} ${fav ? '담기 해제' : '내 목록에 담기'}`}
                className="flex w-12 shrink-0 cursor-pointer items-center justify-center rounded-r-xl text-slate-400 hover:text-amber-500">
          <Star size={20} aria-hidden="true" className={fav ? 'fill-amber-400 text-amber-500' : ''} />
        </button>
      </div>

      {open && (
        <div id={panelId} className="space-y-3 border-t border-slate-100 px-3.5 pb-4 pt-3 text-sm leading-relaxed text-slate-700 sm:px-4">
          <p>{p.known_for}</p>
          <div>
            <p className="text-xs font-bold text-slate-500">이런 방식이에요</p>
            <ul className="mt-1 list-disc space-y-1 pl-5">{p.ideas.map((t) => <li key={t}>{t}</li>)}</ul>
          </div>
          {p.book && <p><span className="text-xs font-bold text-slate-500">참고할 책 </span>{p.book}</p>}
          <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700"><b className="text-slate-900">따라 하기 전에 </b>{p.watch}</p>
          {p.style_id && (
            <div className="flex items-center justify-between gap-3 rounded-lg border border-blue-200 bg-blue-50/50 p-3">
              <p className="text-xs text-slate-800"><b>이 방식으로 내 관심 종목 점검하기</b><br />숫자 기준으로 단순화한 규칙이에요. 켜면 내 관심목록에 반영돼요.</p>
              <RuleSwitch on={ruleOn} onChange={() => toggleStyle(p.style_id)} label={`${p.name} 점검 규칙 ${ruleOn ? '끄기' : '켜기'}`} />
            </div>
          )}
        </div>
      )}
    </li>
  );
}

/** 투자 대가 도감: 분야별 7명씩, 한 줄 설명을 보고 눌러서 자세히. ★로 내 목록에 담아 두고 모아 볼 수 있어요 */
export function InvestorGuide() {
  const [state, setState] = useState({ data: null, error: null });
  const [cat, setCat] = useState('all');
  const [openId, setOpenId] = useState(null);
  const favs = useFavInvestors();
  const enabled = useEnabledStyles();

  useEffect(() => {
    const ctrl = new AbortController();
    fetchInvestorProfiles(ctrl.signal)
      .then((data) => (Array.isArray(data?.investors) && data.investors.length
        ? setState({ data, error: null })
        : setState({ data: null, error: '도감을 불러오지 못했어요. 서버가 옛 버전이면 서버를 껐다가 다시 켜 주세요.' })))
      .catch((e) => e.name !== 'AbortError' && setState({ data: null, error: e.message }));
    return () => ctrl.abort();
  }, []);

  const { categories = [], investors = [] } = state.data ?? {};
  const favCount = investors.filter((p) => favs.includes(p.id)).length;
  const sections = useMemo(() => {
    const keep = (p) => (cat === 'fav' ? favs.includes(p.id) : cat === 'all' || p.category === cat);
    return categories.map((c) => ({ ...c, list: investors.filter((p) => p.category === c.id && keep(p)) })).filter((s) => s.list.length);
  }, [categories, investors, cat, favs]);

  if (state.error) return <p role="alert" className="mt-4 text-sm text-slate-600">{state.error}</p>;
  if (!state.data) return <div className="mt-4 space-y-3" aria-hidden="true">{[0, 1, 2, 3].map((i) => <div key={i} className="h-20 animate-pulse rounded-xl bg-slate-100" />)}</div>;

  return (
    <div className="mt-4">
      <div role="group" aria-label="분야 고르기" className="-mx-1 flex gap-2 overflow-x-auto overflow-y-hidden px-1 pb-2 [scrollbar-width:none]">
        <button type="button" aria-pressed={cat === 'all'} onClick={() => setCat('all')} className={chip(cat === 'all')}>전체</button>
        <button type="button" aria-pressed={cat === 'fav'} onClick={() => setCat('fav')} className={chip(cat === 'fav')}>★ 내가 담은 {favCount}</button>
        {categories.map((c) => <button key={c.id} type="button" aria-pressed={cat === c.id} onClick={() => setCat(c.id)} className={chip(cat === c.id)}>{c.name}</button>)}
      </div>

      {cat === 'fav' && !sections.length && (
        <p className="mt-3 rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-600">
          아직 담은 투자자가 없어요. 카드 오른쪽의 ★를 눌러 마음에 드는 분들을 모아 보세요.
        </p>
      )}

      <div className="mt-2 space-y-6">
        {sections.map((s) => (
          <section key={s.id} aria-labelledby={`cat-${s.id}`}>
            <h3 id={`cat-${s.id}`} className="text-lg font-bold text-slate-900">{s.name}</h3>
            <p className="mb-2 text-sm text-slate-600">{s.desc}</p>
            <ul className="space-y-2">
              {s.list.map((p) => (
                <InvestorCard key={p.id} p={p} open={openId === p.id} onToggle={() => setOpenId(openId === p.id ? null : p.id)}
                              fav={favs.includes(p.id)} ruleOn={p.style_id ? enabled.includes(p.style_id) : false} />
              ))}
            </ul>
          </section>
        ))}
      </div>

      <p className="mt-6 text-xs leading-relaxed text-slate-500">
        공개된 책·인터뷰·언론 보도에서 널리 알려진 내용을 쉽게 요약한 소개예요. 실제 인물의 말이나 현재 투자 의견이 아니고, 일부는 단순화했어요.
        특정 종목을 사고팔라는 뜻이 아니며, 투자 판단과 책임은 본인에게 있어요.
      </p>
    </div>
  );
}
