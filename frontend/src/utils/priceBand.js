// 추천 종목 가격대 (1주 가격, 원). 미국 종목은 서버에서 원·달러 환율로 환산한 price_krw로 비교
export const PRICE_BANDS = [
  { key: 'all', label: '전체', min: null, max: null },
  { key: 'u1', label: '1만원 미만', min: null, max: 10000 },
  { key: '1-5', label: '1~5만원', min: 10000, max: 50000 },
  { key: '5-20', label: '5~20만원', min: 50000, max: 200000 },
  { key: '20+', label: '20만원 이상', min: 200000, max: null },
];

// 주식 카테고리 · 미국 주식: 1주 가격(달러)
export const US_PRICE_BANDS = [
  { key: 'all', label: '전체', min: null, max: null },
  { key: 'u10', label: '$10 미만', min: null, max: 10 },
  { key: '10-50', label: '$10~50', min: 10, max: 50 },
  { key: '50-200', label: '$50~200', min: 50, max: 200 },
  { key: '200+', label: '$200 이상', min: 200, max: null },
];

// 거래소 이름과 가격 글자 (미국 종목은 서버가 '$12.34'를 price_text로 줌)
export const EX_LABEL = { KOSPI: '코스피', KOSDAQ: '코스닥', NASDAQ: '나스닥', NYSE: '뉴욕' };
export const priceText = (it) => it.price_text ?? `${Math.round(it.price).toLocaleString('ko-KR')}원`;

export const inBand = (priceKrw, band) =>
  !band || (band.min == null && band.max == null) ||
  (priceKrw != null && (band.min == null || priceKrw >= band.min) && (band.max == null || priceKrw <= band.max));
