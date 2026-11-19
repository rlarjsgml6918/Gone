import React from 'react';

export function StockCard({ stock }) {
  const getChangeStyle = (changeRate) => {
    if (changeRate === null || changeRate === undefined || changeRate === "조회 불가") {
      return "text-slate-400 bg-slate-100";
    }
    if (changeRate > 0) {
      return "text-red-600 bg-red-50 border-red-200";
    }
    if (changeRate < 0) {
      return "text-blue-600 bg-blue-50 border-blue-200";
    }
    return "text-slate-500 bg-slate-100";
  };

  const changeRate = stock.change_rate;
  const priceText = stock.price_text || "조회 불가";
  const changeText = stock.change_text || "조회 불가";
  const ticker = stock.ticker;

  return (
    <div className="bg-white rounded-2xl shadow-md hover:shadow-xl transition-all duration-300 border border-slate-200 p-6 flex flex-col justify-between hover:-translate-y-1">
      <div>
        <div className="flex justify-between items-start gap-3 mb-4">
          <div>
            <h4 className="text-xl font-bold text-slate-900 tracking-tight">{stock.company_name}</h4>
            {ticker && (
              <span className="text-xs text-slate-400 ml-2">{ticker}</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {stock.tag && (
              <span className="px-3 py-1 text-xs font-semibold rounded-full bg-slate-100 text-slate-700 border border-slate-200">
                {stock.tag}
              </span>
            )}
          </div>
        </div>

        {/* 주가 정보 표시 */}
        <div className="flex items-center gap-4 mb-3 p-3 bg-slate-50 rounded-xl">
          <div className="flex flex-col">
            <span className="text-xs text-slate-500">현재가</span>
            <span className="text-lg font-bold text-slate-900">{priceText}</span>
          </div>
          <div className={`flex items-center px-3 py-1.5 rounded-lg border text-sm font-semibold ${getChangeStyle(changeRate)}`}>
            {changeText}
          </div>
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
