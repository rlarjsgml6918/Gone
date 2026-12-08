import React from 'react';
import { changeTone, TONE_BADGE } from '../utils/format';
import { SignalBadges } from './SignalBadges';

export function StockCard({ stock, onSelect }) {
  const changeRate = stock.change_rate;
  const priceText = stock.price_text || "조회 불가";
  const changeText = stock.change_text || "조회 불가";
  const ticker = stock.ticker;

  const open = () => onSelect?.({ ticker, name: stock.company_name });

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={open}
      onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), open())}
      aria-label={`${stock.company_name} 상세 보기`}
      className="bg-white rounded-2xl shadow-md hover:shadow-xl transition-[box-shadow,transform,border-color] duration-300 border border-slate-200 p-6 flex flex-col justify-between hover:-translate-y-1 hover:border-blue-300 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
    >
      <div>
        <div className="flex justify-between items-start gap-3 mb-4">
          <div>
            <h4 className="text-xl font-bold text-slate-900 tracking-tight">{stock.company_name}</h4>
            {ticker && (
              <span className="text-xs text-slate-500">{ticker}</span>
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
            <span className="text-lg font-bold text-slate-900 tabular-nums">{priceText}</span>
          </div>
          <div className={`flex items-center px-3 py-1.5 rounded-lg border text-sm font-semibold ${TONE_BADGE[changeTone(changeRate)]}`}>
            {changeText}
          </div>
        </div>

        {/* 차트 신호: 있으면 배지, 없으면 RSI·20일선 위치만 작게 */}
        {stock.chart_signals?.available && (
          <div className="mb-3">
            {stock.chart_signals.signals.length > 0 ? (
              <SignalBadges signals={stock.chart_signals.signals} />
            ) : (
              <p className="text-xs text-slate-500 tabular-nums">
                차트 신호 없음
                {stock.chart_signals.rsi != null && ` · RSI ${stock.chart_signals.rsi}`}
                {` · 20일선 ${stock.chart_signals.above_ma20 ? '위' : '아래'}`}
              </p>
            )}
          </div>
        )}

        <p className="text-slate-600 text-sm leading-relaxed">
          {stock.reason}
        </p>
      </div>
      <div className="mt-6 pt-4 border-t border-slate-100 flex justify-between items-center text-xs text-slate-500">
        <span>AI 수혜 분석</span>
        <span className="font-medium text-violet-400">상세 보기 →</span>
      </div>
    </div>
  );
}
