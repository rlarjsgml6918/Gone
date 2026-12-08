import React from 'react';

/** 앱 로고: 보라색 바탕 위에 캔들 차트 두 개 (낮은 캔들 → 높은 캔들). favicon.svg와 같은 그림 */
export function Logo({ size = 32, className = '' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className={className}>
      <rect width="32" height="32" rx="8" fill="#6f63c2" />
      <g fill="#fff">
        <rect x="9.25" y="7.5" width="1.5" height="17" rx="0.75" />
        <rect x="7" y="13" width="6" height="8" rx="1.2" />
        <rect x="21.25" y="4.5" width="1.5" height="19" rx="0.75" />
        <rect x="19" y="8" width="6" height="11" rx="1.2" />
      </g>
    </svg>
  );
}
