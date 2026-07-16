import React, { useEffect, useRef, useState } from "react";
import { useStore } from "../store/StoreProvider.jsx";

async function renderTextLayerManual({ container, textContent, viewport }) {
  const pdfjs = await import("pdfjs-dist/build/pdf.mjs");
  const { Util } = pdfjs;

  container.innerHTML = "";
  container.style.position = "absolute";
  container.style.left = "0";
  container.style.top = "0";
  container.style.width = `${Math.floor(viewport.width)}px`;
  container.style.height = `${Math.floor(viewport.height)}px`;
  container.classList.add("textLayer");

  const styles = textContent.styles || {};

  for (const item of textContent.items || []) {
    const span = document.createElement("span");
    span.textContent = item.str || "";

    const tx = Util.transform(viewport.transform, item.transform);
    const fontHeight = Math.hypot(tx[2], tx[3]) || 1;

    const style = styles[item.fontName] || {};
    const ascent = typeof style.ascent === "number" ? style.ascent : 0.8;
    const fontAscent = fontHeight * ascent;

    const left = tx[4];
    const top = tx[5] - fontAscent;

    span.style.position = "absolute";
    span.style.left = `${left}px`;
    span.style.top = `${top}px`;
    span.style.fontSize = `${fontHeight}px`;
    span.style.fontFamily = style.fontFamily || "sans-serif";
    span.style.whiteSpace = "pre";
    span.style.color = "transparent";
    span.style.webkitTextFillColor = "transparent";

    container.appendChild(span);
  }
}

export default function PdfPage({ pageIndex, pageHighlights = [], registerScrollAnchor }) {
  const { pdfDoc, pdfScale } = useStore();
  const canvasRef = useRef(null);
  const textLayerRef = useRef(null);
  const anchorRef = useRef(null);

  const [viewportSize, setViewportSize] = useState({ w: 0, h: 0 });

  const renderTaskRef = useRef(null);
  const genRef = useRef(0);

  useEffect(() => {
    if (registerScrollAnchor) registerScrollAnchor(anchorRef.current);
  }, [registerScrollAnchor]);

  useEffect(() => {
    let cancelled = false;
    const myGen = ++genRef.current;

    const render = async () => {
      if (!pdfDoc) return;

      const prevTask = renderTaskRef.current;
      if (prevTask?.cancel) {
        try {
          prevTask.cancel();
        } catch {}
      }
      renderTaskRef.current = null;

      const page = await pdfDoc.getPage(pageIndex + 1);
      if (cancelled || genRef.current !== myGen) return;

      const scale = pdfScale || 1.5;
      const viewport = page.getViewport({ scale });

      const canvas = canvasRef.current;
      if (!canvas) return;

      const ctx = canvas.getContext("2d", { alpha: false });
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);
      setViewportSize({ w: canvas.width, h: canvas.height });

      const task = page.render({ canvasContext: ctx, viewport });
      renderTaskRef.current = task;

      try {
        await task.promise;
      } catch {
        return;
      }

      if (cancelled || genRef.current !== myGen) return;

      const container = textLayerRef.current;
      if (!container) return;
      container.innerHTML = "";

      const textContent = await page.getTextContent({ includeMarkedContent: false });
      if (cancelled || genRef.current !== myGen) return;

      if (!textContent.items || textContent.items.length === 0) return;

      await renderTextLayerManual({ container, textContent, viewport });
    };

    render();

    return () => {
      cancelled = true;

      const task = renderTaskRef.current;
      if (task?.cancel) {
        try {
          task.cancel();
        } catch {}
      }
      renderTaskRef.current = null;

      if (textLayerRef.current) textLayerRef.current.innerHTML = "";
    };
  }, [pdfDoc, pageIndex, pdfScale]);

  return (
    <div className="pdf-page" style={{ width: viewportSize.w }}>
      <div
        ref={(el) => {
          anchorRef.current = el;
          if (el) el.setAttribute("data-page", String(pageIndex + 1));
          if (registerScrollAnchor) registerScrollAnchor(el);
        }}
        className="scroll-anchor"
      />

      <div className="pdf-page-header">
        <div className="pdf-page-label">Page {pageIndex + 1}</div>
        <div className="pdf-page-divider" />
      </div>

      <div className="pdf-page-surface">
        <canvas ref={canvasRef} className="pdf-canvas" />

        <div
          ref={textLayerRef}
          className="pdf-text-layer"
          style={{ width: viewportSize.w, height: viewportSize.h }}
        />

        <div
          className="pdf-highlight-layer"
          style={{ width: viewportSize.w, height: viewportSize.h }}
        >
          {pageHighlights.map((h) => {
            const ratio = (pdfScale || 1.5) / 1.5;
            return (
              <div
                key={h.id}
                className="highlight-rect"
                style={{
                  left: h.x * ratio,
                  top: h.y * ratio,
                  width: h.w * ratio,
                  height: h.h * ratio,
                }}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
}