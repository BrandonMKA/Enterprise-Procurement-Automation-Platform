import { useCallback, useMemo, useState } from "react";
import { findAllSpans } from "../../utils/fuzzy.js";

export default function usePdfLocator({
  data,
  textIndex,
  ensurePageIndex,
  addHighlight,
  container,
}) {
  const [selectedFieldId, setSelectedFieldIdRaw] = useState("");
  const [currentValue, setCurrentValue] = useState("");
  const [currentMatchIndex, setCurrentMatchIndex] = useState(0);
  const [matchCache, setMatchCache] = useState({});

  const searchFields = useMemo(() => {
    if (!data) return [];
    const out = [];

    Object.entries(data).forEach(([key, value]) => {
      if (Array.isArray(value)) {
        value.forEach((item, idx) => {
          if (item && typeof item === "object" && !Array.isArray(item)) {
            Object.entries(item).forEach(([col, v]) => {
              if (v !== undefined && v !== null && v !== "") {
                out.push({
                  id: `${key}[${idx}].${col}`,
                  label: `${key} #${idx + 1} – ${col}`,
                  value: String(v),
                });
              }
            });
          } else if (item !== undefined && item !== null && item !== "") {
            out.push({
              id: `${key}[${idx}]`,
              label: `${key} #${idx + 1}`,
              value: String(item),
            });
          }
        });
      } else if (value !== undefined && value !== null && value !== "") {
        out.push({ id: key, label: key, value: String(value) });
      }
    });

    return out;
  }, [data]);

  const selectedField = useMemo(
    () => searchFields.find((f) => f.id === selectedFieldId) || null,
    [searchFields, selectedFieldId]
  );

  const canvasEls = useCallback(
    () => container?.querySelectorAll(".pdf-page canvas") || [],
    [container]
  );

  const absoluteY = useCallback(
    (pageIndex, rectY) => {
      if (!container) return 0;
      const canvases = canvasEls();
      const canvasEl = canvases[pageIndex];
      if (!canvasEl) return 0;

      const contRect = container.getBoundingClientRect();
      const canvasRect = canvasEl.getBoundingClientRect();
      const canvasTop = canvasRect.top - contRect.top + container.scrollTop;

      return canvasTop + rectY;
    },
    [container, canvasEls]
  );

  const computeAllMatches = useCallback(
    async (text) => {
      if (!textIndex || !text) return [];
      const scale = 1.5;
      const results = [];

      for (let p = 0; p < textIndex.pageCount; p++) {
        const pageRec = await ensurePageIndex(p, scale);
        if (!pageRec) continue;

        const spans = findAllSpans(pageRec.items, text);
        for (const s of spans) {
          results.push({
            pageIndex: p,
            rectPx: s.rect,
            score: s.score,
          });
        }
      }

      results.sort((a, b) => b.score - a.score);
      return results;
    },
    [textIndex, ensurePageIndex]
  );

  const scrollToMatch = useCallback(
    (m) => {
      if (!container || !m) return;
      addHighlight(m.pageIndex, m.rectPx);
      const yAbs = absoluteY(m.pageIndex, m.rectPx[1]);
      container.scrollTo({
        top: Math.max(0, yAbs - 80),
        behavior: "smooth",
      });
    },
    [container, addHighlight, absoluteY]
  );

  const ensureMatchesForValue = useCallback(
    async (valueStr) => {
      if (!valueStr) return [];
      if (matchCache[valueStr]) return matchCache[valueStr];

      const matches = await computeAllMatches(valueStr);
      setMatchCache((prev) => ({ ...prev, [valueStr]: matches }));
      return matches;
    },
    [matchCache, computeAllMatches]
  );

  const locateValueDirect = useCallback(
    async ({ id, label, value }) => {
      if (!container) return;
      if (value === undefined || value === null) return;

      const valueStr = String(value).trim();
      if (!valueStr) return;

      const resolvedId = id || label || "";
      if (resolvedId) {
        setSelectedFieldIdRaw(resolvedId);
      }

      const matches = await ensureMatchesForValue(valueStr);
      if (!matches.length) return;

      let nextIndex = 0;
      if (currentValue === valueStr) {
        nextIndex = (currentMatchIndex + 1) % matches.length;
      }

      setCurrentValue(valueStr);
      setCurrentMatchIndex(nextIndex);
      scrollToMatch(matches[nextIndex]);
    },
    [
      container,
      ensureMatchesForValue,
      currentValue,
      currentMatchIndex,
      scrollToMatch,
    ]
  );

  const locateJump = useCallback(async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    setCurrentValue(value);
    setCurrentMatchIndex(0);
    scrollToMatch(matches[0]);
  }, [selectedField, ensureMatchesForValue, scrollToMatch]);

  const locateNext = useCallback(async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    let idx = currentValue === value ? currentMatchIndex : 0;
    idx = (idx + 1) % matches.length;

    setCurrentValue(value);
    setCurrentMatchIndex(idx);
    scrollToMatch(matches[idx]);
  }, [
    selectedField,
    ensureMatchesForValue,
    currentValue,
    currentMatchIndex,
    scrollToMatch,
  ]);

  const locatePrev = useCallback(async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    let idx = currentValue === value ? currentMatchIndex : 0;
    idx = (idx - 1 + matches.length) % matches.length;

    setCurrentValue(value);
    setCurrentMatchIndex(idx);
    scrollToMatch(matches[idx]);
  }, [
    selectedField,
    ensureMatchesForValue,
    currentValue,
    currentMatchIndex,
    scrollToMatch,
  ]);

  const resetLocator = useCallback(() => {
    setMatchCache({});
    setSelectedFieldIdRaw("");
    setCurrentValue("");
    setCurrentMatchIndex(0);
  }, []);

  const setSelectedFieldId = useCallback(
    (id) => {
      setSelectedFieldIdRaw(id);
      const f = searchFields.find((x) => x.id === id);
      setCurrentValue(f?.value ?? "");
      setCurrentMatchIndex(0);
    },
    [searchFields]
  );

  const matchCount = currentValue ? matchCache[currentValue]?.length || 0 : 0;

  return {
    searchFields,
    selectedField,
    selectedFieldId,
    setSelectedFieldId,
    currentValue,
    currentMatchIndex,
    matchCache,
    matchCount,
    setCurrentValue,
    setCurrentMatchIndex,
    setMatchCache,
    locateValueDirect,
    locateJump,
    locateNext,
    locatePrev,
    ensureMatchesForValue,
    resetLocator,
  };
}