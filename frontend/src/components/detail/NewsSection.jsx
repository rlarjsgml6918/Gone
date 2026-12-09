import React from 'react';
import { SkeletonBlock } from './Skeleton';

export function NewsSummary({ summary, note, hasArticles, loading }) {
  const lines = (summary || '').split('\n').map((l) => l.trim()).filter(Boolean);
  return (
    <section className="rounded-2xl bg-gradient-to-br from-slate-900 to-slate-800 text-white p-5 border border-slate-700">
      <div className="flex items-center gap-2 mb-3">
        <span className="text-xs font-bold px-2 py-0.5 rounded-md bg-blue-500/20 text-violet-300">AI</span>
        <h3 className="font-bold">뉴스 핵심 요약</h3>
      </div>

      {loading && (
        <div className="space-y-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-4 rounded bg-slate-700 animate-pulse" style={{ width: `${92 - i * 6}%` }} />
          ))}
        </div>
      )}

      {!loading && lines.length === 0 && (
        <p className="text-slate-400 text-sm">
          {note || (hasArticles ? '지금은 AI가 요약하지 못했어요. 아래 기사 제목을 직접 확인해 주세요.' : '요약할 최신 기사가 없습니다.')}
        </p>
      )}

      {!loading && lines.length > 0 && (
        <ul className="space-y-2">
          {lines.map((line, i) => (
            <li key={i} className="flex gap-2 text-slate-200 leading-relaxed">
              <span className="text-violet-400 shrink-0">•</span>
              <span>{line}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-[11px] text-slate-500">
        기사 제목을 바탕으로 AI가 작성한 요약으로, 사실과 다를 수 있으며 투자 권유가 아닙니다.
      </p>
    </section>
  );
}

export function ArticleList({ articles, loading }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4">
      <h3 className="font-bold text-slate-900 mb-2">관련 최신 기사</h3>

      {loading && (
        <div className="space-y-2">
          {[0, 1, 2, 3].map((i) => <SkeletonBlock key={i} className="h-12" />)}
        </div>
      )}

      {!loading && (!articles || articles.length === 0) && (
        <p className="text-sm text-slate-500 py-6 text-center">관련 기사를 찾지 못했습니다.</p>
      )}

      {!loading && articles?.length > 0 && (
        <ul className="divide-y divide-slate-100">
          {articles.map((a, i) => (
            <li key={a.url || i}>
              <a
                href={a.url || undefined}
                target="_blank"
                rel="noopener noreferrer"
                className="block py-3 group"
              >
                <div className="font-medium text-slate-800 group-hover:text-violet-400 transition-colors leading-snug">
                  {a.title}
                </div>
                <div className="mt-1 text-xs text-slate-500">
                  {[a.source, a.published_at].filter(Boolean).join(' · ') || '출처 정보 없음'}
                </div>
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
