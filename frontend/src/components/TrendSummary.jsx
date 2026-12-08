import React from 'react';

export function TrendSummary({ summary }) {
  const summaries = Array.isArray(summary) ? summary : (summary ? [summary] : []);

  if (summaries.length === 0) return null;

  return (
    <div className="bg-gradient-to-br from-slate-900 to-slate-800 text-white rounded-2xl shadow-xl p-6 mb-10 border border-slate-700">
      <div className="flex items-center gap-3 mb-4">
        <div className="p-2 bg-blue-500/20 text-violet-400 rounded-lg">
          <svg aria-hidden="true" className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
          </svg>
        </div>
        <h3 className="text-xl font-bold tracking-tight">시장 트렌드 요약</h3>
      </div>
      <div className="space-y-3 pl-2">
        {summaries.map((item, index) => (
          <p key={index} className="text-slate-300 text-lg leading-relaxed flex gap-2">
            <span className="text-violet-400 font-medium" aria-hidden="true">●</span>
            <span>{item}</span>
          </p>
        ))}
      </div>
    </div>
  );
}
