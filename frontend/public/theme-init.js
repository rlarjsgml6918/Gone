/* 저장된 화면 설정(밝기·색·글자 크기·간편 화면)을 페이지가 그려지기 전에 적용해서 화면이 번쩍이거나 바뀌어 보이지 않게 함. 기본은 다크.
   보안 헤더(CSP)가 인라인 스크립트를 막으므로 index.html 안이 아니라 이 별도 파일로 둠 */
try {
  var saved = JSON.parse(localStorage.getItem('gsv.theme'));
  var t = saved === 'light' ? 'light' : saved === 'system' ? (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark') : 'dark';
  var s = JSON.parse(localStorage.getItem('gsv.settings')) || {};
  var d = document.documentElement.dataset;
  d.theme = t;
  d.color = s.color === 'us' || s.color === 'cb' ? s.color : 'kr';
  d.font = s.font === 'large' || s.font === 'xlarge' ? s.font : 'normal';
  d.simple = s.simple ? 'on' : 'off';
  var m = document.querySelector('meta[name="theme-color"]');
  if (m && t === 'light') m.setAttribute('content', '#f2f4f6');
} catch { document.documentElement.dataset.theme = 'dark'; }
