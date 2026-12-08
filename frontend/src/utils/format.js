// 숫자·가격 표시 도우미 (값이 없으면 '—')

export function formatPrice(value, market) {
  if (value == null || Number.isNaN(value)) return '—';
  if (market === 'US') {
    return `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
  return `${Math.round(value).toLocaleString('ko-KR')}원`;
}

export function formatChange(rate) {
  if (rate == null || Number.isNaN(rate)) return '—';
  return `${rate > 0 ? '+' : ''}${rate.toFixed(2)}%`;
}

// 국내 관례: 상승 빨강, 하락 파랑
export function changeTone(rate) {
  // 숫자가 아닌 값("조회 불가" 등)·NaN·없음은 '정보 없음'으로 처리
  if (typeof rate !== 'number' || Number.isNaN(rate)) return 'neutral';
  if (rate > 0) return 'up';
  if (rate < 0) return 'down';
  return 'flat';
}

export const TONE_BADGE = {
  up: 'text-up-600 bg-up-50 border-up-200',
  down: 'text-down-600 bg-down-50 border-down-200',
  flat: 'text-slate-600 bg-slate-100 border-slate-200',
  neutral: 'text-slate-600 bg-slate-100 border-slate-200',
};

export const TONE_TEXT = {
  up: 'text-up-600',
  down: 'text-down-600',
  flat: 'text-slate-600',
  neutral: 'text-slate-500',
};

export const TONE_COLOR = {
  up: 'var(--up)',
  down: 'var(--down)',
  flat: 'var(--chart-text)',
  neutral: 'var(--chart-text)',
};

// 이미 가진 종목을 투자 스타일로 볼 때의 표현 ('사볼까?'가 아니라 '이 스타일로 보면 좋은 종목인가?')
export const HOLDING_LABEL = { fit: '좋아 보여요', partial: '보통이에요', no: '안 좋아 보여요', lack: '판단 어려움' };
