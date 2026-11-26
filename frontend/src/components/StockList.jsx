import React, { useState } from 'react';
import { StockCard } from './StockCard';

export function StockList({ categories, onSelectStock }) {
  const [activeCategory, setActiveCategory] = useState('all');

  if (!categories || categories.length === 0) return null;

  const totalCount = categories.reduce((acc, cat) => acc + cat.stocks.length, 0);
  const filteredCategories = activeCategory === 'all'
    ? categories
    : categories.filter(cat => cat.category_name === activeCategory);

  return (
    <div>
      {/* Category Tabs */}
      <div className="mb-6">
        <h3 className="text-2xl font-bold text-slate-900 mb-4 flex flex-wrap items-center gap-2">
          <span><span aria-hidden="true">💡 </span>관련 수혜 예상 종목</span>
          <span className="text-sm font-normal text-slate-500 bg-slate-200 px-3 py-0.5 rounded-full">
            총 {totalCount}개 발굴
          </span>
        </h3>
        <div className="flex flex-wrap gap-2 mb-6" role="group" aria-label="카테고리 필터">
          <button
            type="button"
            aria-pressed={activeCategory === 'all'}
            onClick={() => setActiveCategory('all')}
            className={`px-4 py-2 rounded-lg font-medium transition-colors ${
              activeCategory === 'all'
                ? 'bg-blue-600 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            전체 보기 ({totalCount})
          </button>
          {categories.map((category, index) => (
            <button
              key={category.category_name || index}
              type="button"
              aria-pressed={activeCategory === category.category_name}
              onClick={() => setActiveCategory(category.category_name)}
              className={`px-4 py-2 rounded-lg font-medium transition-colors text-sm ${
                activeCategory === category.category_name
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {category.category_name} ({category.stocks.length}개)
            </button>
          ))}
        </div>
      </div>

      {/* Category Sections */}
      {filteredCategories.map((category, index) => (
        <section key={category.category_name || index} className="mb-8" aria-labelledby={`category-${index}`}>
          <h4 id={`category-${index}`} className="text-xl font-bold text-slate-900 mb-2">{category.category_name}</h4>
          <p className="text-slate-600 mb-4">{category.category_desc}</p>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {category.stocks.map((stock, stockIndex) => (
              <StockCard key={stock.ticker || stock.company_name || stockIndex} stock={stock} onSelect={onSelectStock} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
