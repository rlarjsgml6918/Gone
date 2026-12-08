import React from 'react';
import { Star } from 'lucide-react';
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
      className={`inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-full transition-colors hover:bg-slate-100 ${on ? 'text-amber-400' : 'text-slate-300 hover:text-slate-500'} ${className}`}
    >
      <Star size={20} strokeWidth={2} aria-hidden="true" fill={on ? 'currentColor' : 'none'} />
    </button>
  );
}
