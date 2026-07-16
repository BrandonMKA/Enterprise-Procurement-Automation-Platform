import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import * as pdfjsLib from "pdfjs-dist";
import PdfWorker from "pdfjs-dist/build/pdf.worker.min.mjs?worker";

pdfjsLib.GlobalWorkerOptions.workerPort = new PdfWorker();

const StoreContext = createContext(null);
export const useStore = () => useContext(StoreContext);

function normalizeApiBaseUrl(raw) {
  return (raw || "http://localhost:8000")
    .replace("://0.0.0.0:", "://localhost:")
    .replace("0.0.0.0", "localhost");
}

export function StoreProvider({ children }) {
  const [pdfDoc, setPdfDoc] = useState(null);
  const [pdfPath, setPdfPath] = useState(null);
  const [jsonPath, setJsonPath] = useState(null);
  const [data, setData] = useState(null);

  // ✅ DB workflow ids
  const [orderId, setOrderId] = useState(null);
  const [emailId, setEmailId] = useState(null);

  const [textIndex, setTextIndex] = useState(null);
  const [highlights, setHighlights] = useState([]);

  // PDF zoom (render scale)
  const DEFAULT_PDF_SCALE = 1.0;
  const [pdfScale, setPdfScale] = useState(DEFAULT_PDF_SCALE);

  // (Optional) tracking info to show in the header
  const [trackingStage, setTrackingStage] = useState(null);
  const [pendingEmailDraft, setPendingEmailDraft] = useState(null);

  const pdfBufferRef = useRef(null);
  const scrollTargetsRef = useRef({});

  // undo history for `data` edits
  const historyRef = useRef([]);
  const ignoreNextPushRef = useRef(false);
  const [canUndo, setCanUndo] = useState(false);
  const redoRef = useRef([]);
  const [canRedo, setCanRedo] = useState(false);

  // ----------------------------
  // Autosave (Option A) — JSON
  // ----------------------------
  const rawApiBaseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
  const apiBaseUrl = useMemo(() => normalizeApiBaseUrl(rawApiBaseUrl), [rawApiBaseUrl]);

  const autosaveTimerRef = useRef(null);
  const autosaveSeqRef = useRef(0);
  const [jsonAutosaveStatus, setJsonAutosaveStatus] = useState("idle"); // idle|saving|saved|error
  const [jsonAutosaveError, setJsonAutosaveError] = useState("");
  const [jsonLastSavedAt, setJsonLastSavedAt] = useState(null);

  const cloneToUint8Array = (buf) => {
    if (!buf) return null;
    if (buf instanceof ArrayBuffer) return new Uint8Array(buf.slice(0));
    if (ArrayBuffer.isView(buf)) {
      return new Uint8Array(
        buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength)
      );
    }
    if (buf?.data && Array.isArray(buf.data)) {
      return new Uint8Array(buf.data);
    }
    return null;
  };

  const deepClone = (v) => {
    try {
      if (typeof structuredClone === "function") return structuredClone(v);
    } catch (e) {}
    try {
      return JSON.parse(JSON.stringify(v));
    } catch (e) {
      return v;
    }
  };

  const addHighlight = (pageIndex, rectPx) => {
    const id = Math.random().toString(36).slice(2);
    const [x, y, w, h] = rectPx;

    // store the scale that these pixel coords were computed at
    setHighlights((prev) => [
      ...prev,
      { id, pageIndex, x, y, w, h, baseScale: DEFAULT_PDF_SCALE },
    ]);

    setTimeout(() => {
      setHighlights((prev) => prev.filter((r) => r.id !== id));
    }, 1600);
  };

  const loadPdfBuffer = async (buffer, path) => {
    const baseBytes = cloneToUint8Array(buffer);
    if (!baseBytes) throw new Error("Invalid PDF buffer.");

    // Keep a dedicated copy for API uploads so it won't be detached by pdf.js workers.
    pdfBufferRef.current = new Uint8Array(baseBytes);

    // Give pdf.js its own copy to avoid detaching the upload buffer.
    const pdfjsBytes = new Uint8Array(baseBytes);
    const loadingTask = pdfjsLib.getDocument({ data: pdfjsBytes });
    const doc = await loadingTask.promise;

    setPdfDoc(doc);
    setPdfPath(path);
    setTextIndex({ pageCount: doc.numPages, pages: {} });

    // New PDF resets workflow
    setOrderId(null);
    setEmailId(null);

    // clear any prior edit history when a new PDF is loaded
    historyRef.current = [];
    redoRef.current = [];
    setCanUndo(false);
    setCanRedo(false);

    // autosave status reset
    setJsonAutosaveStatus("idle");
    setJsonAutosaveError("");
    setJsonLastSavedAt(null);
  };

  /**
   * Per-page text index with padding & clamping so highlights feel "right".
   */
  const ensurePageIndex = async (pageIndex, scale = pdfScale) => {
    if (!pdfDoc) return null;
    const cached = textIndex?.pages?.[pageIndex];
    if (cached) return cached;

    const page = await pdfDoc.getPage(pageIndex + 1);
    const viewport = page.getViewport({ scale });
    const content = await page.getTextContent();

    const clamp = (r) => {
      let [x, y, w, h] = r;
      x = Math.max(0, Math.min(x, viewport.width - 1));
      y = Math.max(0, Math.min(y, viewport.height - 1));
      w = Math.max(1, Math.min(w, viewport.width - x));
      h = Math.max(1, Math.min(h, viewport.height - y));
      return [x, y, w, h];
    };

    const items = content.items.map((it) => {
      const [a, b, c, d, e, f] = it.transform;
      const width = it.width;
      const heightPdf = Math.hypot(b, d);

      const [vx1, vy1, vx2, vy2] = viewport.convertToViewportRectangle([
        e,
        f,
        e + width,
        f + heightPdf,
      ]);

      let rect = [
        Math.min(vx1, vx2),
        Math.min(vy1, vy2),
        Math.abs(vx2 - vx1),
        Math.abs(vy2 - vy1),
      ];

      const PAD_X = 2;
      const PAD_W = 4;
      const PAD_Y = 1;
      const FACTOR_H = 1.25;

      rect = [rect[0] - PAD_X, rect[1] - PAD_Y, rect[2] + PAD_W, rect[3] * FACTOR_H];
      rect = clamp(rect);

      return { str: it.str, bboxPx: rect };
    });

    const concat = items.map((i) => i.str).join(" ");
    const record = {
      viewportScale: scale,
      widthPx: viewport.width,
      heightPx: viewport.height,
      items,
      concat,
    };

    setTextIndex((prev) => ({
      pageCount: pdfDoc.numPages,
      pages: { ...(prev?.pages ?? {}), [pageIndex]: record },
    }));

    return record;
  };

  // history helpers for `data`
  const pushHistory = (prev) => {
    try {
      historyRef.current.push(deepClone(prev));
      // cap history
      if (historyRef.current.length > 50) historyRef.current.shift();
      // new edit clears redo
      redoRef.current = [];
      setCanRedo(false);
      setCanUndo(historyRef.current.length > 0);
    } catch (e) {}
  };

  const clearHistory = () => {
    historyRef.current = [];
    redoRef.current = [];
    setCanUndo(false);
    setCanRedo(false);
  };

  const [dataState, setDataState] = [data, setData];

  const undo = () => {
    if (!historyRef.current.length) return;
    try {
      redoRef.current.push(deepClone(dataState));
      if (redoRef.current.length > 50) redoRef.current.shift();
    } catch (e) {}

    const last = historyRef.current.pop();
    ignoreNextPushRef.current = true;
    setDataState(last);
    setCanUndo(historyRef.current.length > 0);
    setCanRedo(redoRef.current.length > 0);
  };

  const redo = () => {
    if (!redoRef.current.length) return;
    try {
      historyRef.current.push(deepClone(dataState));
      if (historyRef.current.length > 50) historyRef.current.shift();
    } catch (e) {}

    const next = redoRef.current.pop();
    ignoreNextPushRef.current = true;
    setDataState(next);
    setCanUndo(historyRef.current.length > 0);
    setCanRedo(redoRef.current.length > 0);
  };

  // wrap setData so we capture history for undo
  const setDataWrapped = (valOrFn) => {
    setDataState((prev) => {
      if (!ignoreNextPushRef.current) pushHistory(prev);
      else ignoreNextPushRef.current = false;

      return typeof valOrFn === "function" ? valOrFn(prev) : valOrFn;
    });
  };

  // ✅ Autosave JSON to DB (debounced)
  useEffect(() => {
    // Only autosave when we have a DB-backed order and JSON exists
    if (!orderId) return;
    if (!dataState || typeof dataState !== "object") return;

    // Debounce
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);

    autosaveTimerRef.current = setTimeout(async () => {
      const seq = ++autosaveSeqRef.current;
      setJsonAutosaveStatus("saving");
      setJsonAutosaveError("");

      try {
        const res = await fetch(`${apiBaseUrl}/api/orders/${orderId}/json`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(dataState),
        });

        const txt = await res.text();
        if (!res.ok) throw new Error(txt || `Autosave failed (${res.status})`);

        // ignore stale saves
        if (seq !== autosaveSeqRef.current) return;

        setJsonAutosaveStatus("saved");
        setJsonLastSavedAt(new Date().toISOString());
      } catch (e) {
        if (seq !== autosaveSeqRef.current) return;
        setJsonAutosaveStatus("error");
        setJsonAutosaveError(e?.message || String(e));
      }
    }, 900);

    return () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, [orderId, dataState, apiBaseUrl]);

  const value = useMemo(
    () => ({
      pdfDoc,
      pdfPath,
      jsonPath,
      data: dataState,
      setData: setDataWrapped,
      setJsonPath,
      loadPdfBuffer,
      setPdfDoc,
      pdfBufferRef,
      pdfScale,
      setPdfScale,
      trackingStage,
      setTrackingStage,

      // ✅ ids for DB-backed workflow
      orderId,
      setOrderId,
      emailId,
      setEmailId,

      textIndex,
      ensurePageIndex,
      highlights,
      addHighlight,
      scrollTargetsRef,

      // undo
      undo,
      redo,
      canUndo,
      canRedo,
      clearHistory,

      pendingEmailDraft,
      setPendingEmailDraft,

      // autosave status (optional UI use)
      jsonAutosaveStatus,
      jsonAutosaveError,
      jsonLastSavedAt,
      apiBaseUrl,
    }),
    [
      pdfDoc,
      pdfPath,
      jsonPath,
      dataState,
      orderId,
      emailId,
      pendingEmailDraft,
      textIndex,
      highlights,
      canUndo,
      canRedo,
      pdfScale,
      trackingStage,
      jsonAutosaveStatus,
      jsonAutosaveError,
      jsonLastSavedAt,
      apiBaseUrl,
    ]
  );

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}