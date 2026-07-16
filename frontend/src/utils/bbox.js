// Utilities for handling normalized bboxes and conversions

/**
 * Convert normalized bbox [x,y,w,h] with all values in [0,1] relative to page width/height
 * to viewport pixel rectangle given page viewport width/height.
 * @param {number[]} norm [x,y,w,h] normalized
 * @param {number} widthPx
 * @param {number} heightPx
 * @returns {[number, number, number, number]} rect in pixels
 */
export function normToPx(norm, widthPx, heightPx) {
  const [nx, ny, nw, nh] = norm;
  return [nx * widthPx, ny * heightPx, nw * widthPx, nh * heightPx];
}

/**
 * Clamp rectangle within page
 */
export function clampRect(rect, widthPx, heightPx) {
  let [x, y, w, h] = rect;
  x = Math.max(0, Math.min(x, widthPx - 1));
  y = Math.max(0, Math.min(y, heightPx - 1));
  w = Math.max(1, Math.min(w, widthPx - x));
  h = Math.max(1, Math.min(h, heightPx - y));
  return [x, y, w, h];
}
