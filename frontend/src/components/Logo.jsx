import React from 'react';

/** 앱 로고: 보라색 바탕 위에 ㄱ과 오르내리다 화살표로 치솟는 차트 선. favicon.svg와 같은 그림 */
export function Logo({ size = 32, className = '' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className={className}>
      <rect width="64" height="64" rx="16" fill="#6f63c2" />
      <g fill="none" stroke="#fff" strokeWidth="3.1" strokeLinecap="round" strokeLinejoin="round">
        <path d="M11.8 27.2L21.5 23.6Q24.1 22.6 24.1 25.4V44" />
        <path d="M28.2 37.4L32.8 29.8L35.6 43.2Q36.4 45 37.8 43.8L51.6 18.8" />
        <path d="M43.3 23.5L51.8 18.5L53 28.3" />
      </g>
    </svg>
  );
}
