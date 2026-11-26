// 스쿼리파이드(squarified) 트리맵 배치 — 블록이 최대한 정사각형에 가깝게 나오도록 배치
// (Bruls, Huizing, van Wijk 2000). 차트 라이브러리 없이 메인 화면 번들을 가볍게 유지하려고 직접 구현.
//
// items: [{ value: number, ...anything }] (value 내림차순 권장)
// 반환: [{ ...item, x, y, w, h }] — 단위는 width/height와 동일(px)

function worst(row, side) {
  const sum = row.reduce((s, r) => s + r.area, 0);
  let max = -Infinity;
  let min = Infinity;
  for (const r of row) {
    if (r.area > max) max = r.area;
    if (r.area < min) min = r.area;
  }
  const s2 = sum * sum;
  const side2 = side * side;
  return Math.max((side2 * max) / s2, s2 / (side2 * min));
}

export function squarify(items, width, height) {
  const total = items.reduce((s, i) => s + i.value, 0);
  if (!total || width <= 0 || height <= 0) return [];

  const scale = (width * height) / total;
  const nodes = items.map((item) => ({ ...item, area: item.value * scale }));
  const rects = [];
  let x = 0;
  let y = 0;
  let w = width;
  let h = height;

  const placeRow = (row) => {
    const sum = row.reduce((s, r) => s + r.area, 0);
    if (w >= h) {
      // 남은 영역이 가로로 길면 왼쪽에 세로 열로 쌓음
      const colW = sum / h;
      let cy = y;
      for (const r of row) {
        const rh = r.area / colW;
        rects.push({ ...r, x, y: cy, w: colW, h: rh });
        cy += rh;
      }
      x += colW;
      w -= colW;
    } else {
      // 세로로 길면 위쪽에 가로 행으로 쌓음
      const rowH = sum / w;
      let cx = x;
      for (const r of row) {
        const rw = r.area / rowH;
        rects.push({ ...r, x: cx, y, w: rw, h: rowH });
        cx += rw;
      }
      y += rowH;
      h -= rowH;
    }
  };

  let row = [];
  for (const node of nodes) {
    const side = Math.min(w, h);
    if (row.length === 0 || worst([...row, node], side) <= worst(row, side)) {
      row.push(node);
    } else {
      placeRow(row);
      row = [node];
    }
  }
  if (row.length) placeRow(row);
  return rects;
}
