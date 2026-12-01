import React from 'react';
import { toggleWatch, useWatchlist } from '../utils/watchlist';

/** 관심목록 추가·제거 별 버튼 (item: { ticker, name, market }) */
export function StarButton({ item, className = '' }) {
  const list = useWatchlist();
  const on = list.some((w) => w.ticker === item.ticker);
  return (
    <button
      type="button"
      onClick={(e) => { e.stopPropagation(); toggleWatch(item); }}
      aria-pressed={on}
      aria-label={on ? `${item.name} 관심목록에서 빼기` : `${item.name} 관심목록에 추가`}
      title={on ? '관심목록에서 빼기' : '관심목록에 추가'}
      className={`inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-full text-lg leading-none transition-colors hover:bg-amber-50 ${on ? 'text-amber-500' : 'text-slate-400 hover:text-amber-500'} ${className}`}
    >
      <span aria-hidden="true">{on ? '★' : '☆'}</span>
    </button>
  );
}
