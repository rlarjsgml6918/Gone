import React from 'react';

export function LoadingSpinner() {
  return (
    <div className="flex flex-col items-center justify-center py-20">
      <div className="relative w-16 h-16">
        <div className="absolute top-0 left-0 w-full h-full border-4 border-blue-200 rounded-full animate-pulse"></div>
        <div className="absolute top-0 left-0 w-full h-full border-4 border-blue-600 rounded-full animate-spin border-t-transparent"></div>
      </div>
      <p className="mt-6 text-lg font-medium text-slate-600 animate-pulse">
        AI가 실시간 뉴스를 분석하고 수혜주를 발굴하는 중입니다...
      </p>
    </div>
  );
}
