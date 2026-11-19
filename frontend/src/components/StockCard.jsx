import React from 'react';

export function StockCard({ stock }) {
  return (
    <div className="bg-white rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 border border-slate-200 p-6 flex flex-col justify-between hover:-translate-y-1">
      <div>
        <div className="flex justify-between items-start gap-3 mb-4">
          <h4 className="text-xl font-bold text-slate-900 tracking-tight">{stock.company_name}</h4>
          {stock.tag && (
            <span className="px-3 py-1 text-xs font-semibold rounded-full bg-slate-100 text-slate-700 border border-slate-200">
              {stock.tag}
            </span>
          )}
        </div>
        <p className="text-slate-600 text-sm leading-relaxed">
          {stock.reason}
        </p>
      </div>
      <div className="mt-6 pt-4 border-t border-slate-100 flex justify-between items-center text-xs text-slate-400">
        <span>AI 수혜 분석</span>
        <span className="font-medium text-blue-600">Geoni's Stock Vibe</span>
      </div>
    </div>
  );
}
