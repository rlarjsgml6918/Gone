import React, { useEffect, useMemo, useState } from 'react';
import { fetchNews } from '../../api';
import { PageHeader } from './PageHeader';

const TONE = {
  positive: { label: '호재 표현', cls: 'bg-red-50 text-red-700 border-red-200' },
  negative: { label: '악재 표현', cls: 'bg-blue-50 text-blue-700 border-blue-200' },
};
const FILTERS = [['all', '전체'], ['positive', '호재 표현'], ['negative', '악재 표현']];

// published_at은 서버가 한국 시간 문자열('2026-12-01 09:12')로 줌
function ago(s) {
  if (!s) return '';
  const t = new Date(`${s.replace(' ', 'T')}+09:00`).getTime();
  if (Number.isNaN(t)) return s.slice(5, 16);
  const min = Math.max(0, Math.round((Date.now() - t) / 60000));
  if (min < 60) return `${min}분 전`;
  if (min < 24 * 60) return `${Math.floor(min / 60)}시간 전`;
  return `${Math.floor(min / 1440)}일 전`;
}

/** 최근 48시간 시장 뉴스. 호재·악재 표시는 제목 속 단어만 보고 붙인 것이라 참고용이에요 */
export function NewsPage() {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const [filter, setFilter] = useState('all');
  const [text, setText] = useState('');

  useEffect(() => {
    const ctrl = new AbortController();
    fetchNews(ctrl.signal)
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((e) => e.name !== 'AbortError' && setState({ data: null, loading: false, error: e.message }));
    return () => ctrl.abort();
  }, []);

  const all = state.data?.articles;
  const shown = useMemo(
    () => (all ?? []).filter((a) => (filter === 'all' || a.tone === filter) && (!text.trim() || a.title.includes(text.trim()))),
    [all, filter, text],
  );

  return (
    <section aria-labelledby="news-title" aria-busy={state.loading}>
      <PageHeader title={<span id="news-title">뉴스</span>} desc="최근 48시간 동안 나온 한국·미국 시장 뉴스예요.">
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="뉴스 분류" className="flex gap-1">
            {FILTERS.map(([k, l]) => (
              <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)}
                      className={`cursor-pointer rounded-full border px-3 py-1 text-sm font-semibold ${filter === k ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'}`}>{l}</button>
            ))}
          </div>
          <label htmlFor="news-q" className="sr-only">뉴스 제목 검색</label>
          <input id="news-q" value={text} onChange={(e) => setText(e.target.value)} placeholder="제목에서 찾기"
                 className="w-40 rounded-lg border border-slate-300 bg-white px-3 py-1 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200" />
        </div>
      </PageHeader>

      {state.loading && <div className="space-y-2" aria-hidden="true">{[0, 1, 2, 3, 4].map((i) => <div key={i} className="h-16 animate-pulse rounded-xl bg-slate-100" />)}</div>}
      {!state.loading && (state.error || state.data?.error) && <p role="alert" className="py-10 text-center text-sm text-slate-600">{state.error || state.data.error}</p>}
      {!state.loading && !state.error && !state.data?.error && shown.length === 0 && <p className="py-10 text-center text-sm text-slate-600">조건에 맞는 뉴스가 없어요.</p>}

      {shown.length > 0 && (
        <ul className="divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white">
          {shown.map((a) => (
            <li key={a.id}>
              <a href={a.url} target="_blank" rel="noopener noreferrer" className="group block px-4 py-3 hover:bg-slate-50">
                <span className="block text-[15px] font-semibold leading-snug text-slate-900 group-hover:text-blue-700">
                  {a.title}<span aria-hidden="true"> ↗</span><span className="sr-only"> (새 탭에서 열기)</span>
                </span>
                <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                  {TONE[a.tone] && <span className={`rounded border px-1.5 py-0.5 font-bold ${TONE[a.tone].cls}`}>{TONE[a.tone].label}</span>}
                  {a.source && <span>{a.source}</span>}
                  <span className="tabular-nums">{ago(a.published_at)}</span>
                </span>
              </a>
            </li>
          ))}
        </ul>
      )}
      {state.data?.updated_at && (
        <p className="mt-2 text-xs text-slate-500">{state.data.updated_at.slice(11, 16)} 기준 · 10분마다 새로 불러와요{state.data.stale && ' (갱신 지연 중)'}</p>
      )}
    </section>
  );
}
