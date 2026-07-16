/**
 * Fuzzy matching that returns ALL plausible spans (sorted by score, then compactness).
 * Strategy:
 *  - Case-insensitive exact substring first (fast path, may yield multiple hits).
 *  - Fuzzy scan on sliding windows to capture broken-up spans.
 *  - Deduplicate/merge near-duplicates by rectangle overlap.
 */

export function tokenize(s) {
  return (s || '')
    .toLowerCase()
    .normalize('NFKC')
    .replace(/[^a-z0-9]+/gi, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

export function dice(aTokens, bTokens) {
  if (!aTokens.length || !bTokens.length) return 0;
  const aSet = new Set(aTokens);
  const bSet = new Set(bTokens);
  let inter = 0;
  for (const t of aSet) if (bSet.has(t)) inter++;
  return (2 * inter) / (aSet.size + bSet.size);
}

function rectUnion(rects) {
  let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
  for (const [x, y, w, h] of rects) {
    x1 = Math.min(x1, x);
    y1 = Math.min(y1, y);
    x2 = Math.max(x2, x + w);
    y2 = Math.max(y2, y + h);
  }
  return [x1, y1, Math.max(1, x2 - x1), Math.max(1, y2 - y1)];
}

function rectIoU(a, b) {
  const [x1, y1, w1, h1] = a, [x2, y2, w2, h2] = b;
  const xa = Math.max(x1, x2);
  const ya = Math.max(y1, y2);
  const xb = Math.min(x1 + w1, x2 + w2);
  const yb = Math.min(y1 + h1, y2 + h2);
  const inter = Math.max(0, xb - xa) * Math.max(0, yb - ya);
  const union = w1 * h1 + w2 * h2 - inter;
  if (union <= 0) return 0;
  return inter / union;
}

/**
 * Find all candidate spans matching `target` on a page.
 * Returns array of { start, end, score, rect, compactness } sorted best-first.
 */
export function findAllSpans(items, target) {
  const tgtTokens = tokenize(target);
  if (!tgtTokens.length) return [];

  const results = [];

  // --- (A) Exact substring matches (case-insensitive) on concatenated string
  // Build mapping from character offsets back to item indices to slice exact spans.
  const pieces = [];
  const idxMap = []; // char offset -> item index
  for (let i = 0; i < items.length; i++) {
    const s = items[i].str || '';
    if (i > 0) {
      pieces.push(' ');
      idxMap.push(idxMap.length ? idxMap[idxMap.length - 1] : i - 1);
    }
    pieces.push(s);
    for (let k = 0; k < s.length; k++) idxMap.push(i);
  }
  const joined = pieces.join('').toLowerCase();
  const needle = target.toLowerCase();

  let pos = 0;
  while (true) {
    const at = joined.indexOf(needle, pos);
    if (at < 0) break;
    const startItem = idxMap[at];
    const endItem = idxMap[Math.min(joined.length - 1, at + needle.length - 1)];
    const rect = rectUnion(items.slice(startItem, endItem + 1).map(i => i.bboxPx));
    const compactness = rect[2] * rect[3];
    results.push({ start: startItem, end: endItem, score: 1, rect, compactness });
    pos = at + needle.length;
  }

  // --- (B) Fuzzy matches via sliding windows
  const maxWin = 12;
  for (let i = 0; i < items.length; i++) {
    let accTokens = [];
    for (let j = i; j < Math.min(items.length, i + maxWin); j++) {
      accTokens.push(...tokenize(items[j].str));
      const score = dice(accTokens, tgtTokens);
      if (score >= 0.3) {
        const rect = rectUnion(items.slice(i, j + 1).map(it => it.bboxPx));
        const compactness = rect[2] * rect[3];
        results.push({ start: i, end: j, score, rect, compactness });
      }
      if (score === 1) break;
    }
  }

  // --- (C) Deduplicate overlapping rectangles (NMS-like)
  results.sort((a, b) => (b.score - a.score) || (a.compactness - b.compactness));
  const final = [];
  for (const r of results) {
    if (!final.some(f => rectIoU(f.rect, r.rect) > 0.6)) final.push(r);
  }

  return final;
}
