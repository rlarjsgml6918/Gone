// 추천 종목 가격대 (1주 가격, 원). 미국 종목은 서버에서 원·달러 환율로 환산한 price_krw로 비교
export const PRICE_BANDS = [
  { key: 'all', label: '전체', min: null, max: null },
  { key: 'u1', label: '1만원 미만', min: null, max: 10000 },
  { key: '1-5', label: '1~5만원', min: 10000, max: 50000 },
  { key: '5-20', label: '5~20만원', min: 50000, max: 200000 },
  { key: '20+', label: '20만원 이상', min: 200000, max: null },
];

export const inBand = (priceKrw, band) =>
  !band || (band.min == null && band.max == null) ||
  (priceKrw != null && (band.min == null || priceKrw >= band.min) && (band.max == null || priceKrw <= band.max));
