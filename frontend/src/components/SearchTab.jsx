import React, { useEffect, useState } from "react";
import { Box, Typography, TextField, Button, Stack, Paper } from "@mui/material";
import { useStore } from "../store/StoreProvider.jsx";
import { findAllSpans } from "../utils/fuzzy.js";

function flattenData(obj, prefix = "") {
  const results = [];

  const helper = (value, path) => {
    if (Array.isArray(value)) {
      value.forEach((v, idx) => helper(v, `${path}[${idx}]`));
    } else if (value && typeof value === "object") {
      Object.entries(value).forEach(([k, v]) => {
        const nextPath = path ? `${path}.${k}` : k;
        helper(v, nextPath);
      });
    } else {
      const text = value == null ? "" : String(value);
      results.push({ path: path || "(root)", value: text });
    }
  };

  helper(obj, prefix);
  return results;
}

export default function SearchTab({ rightRef }) {
  const { data, textIndex, ensurePageIndex, addHighlight } = useStore();
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState([]);
  const [container, setContainer] = useState(null);

  // Attach to the PDF scroll container exposed by RightPanel
  useEffect(() => {
    const interval = setInterval(() => {
      const c = rightRef?.current?.getContainer?.();
      if (c) {
        setContainer(c);
        clearInterval(interval);
      }
    }, 400);
    return () => clearInterval(interval);
  }, [rightRef]);

  const handleSearch = () => {
    if (!data || !query.trim()) {
      setMatches([]);
      return;
    }
    const flat = flattenData(data);
    const q = query.trim().toLowerCase();
    const filtered = flat.filter(
      (entry) => entry.value.toLowerCase().includes(q)
    );
    setMatches(filtered);
  };

  const canvasEls = () => container?.querySelectorAll(".pdf-page canvas");

  const absoluteY = (pageIndex, rectY) => {
    if (!container) return 0;
    const canvases = canvasEls();
    const canvasEl = canvases?.[pageIndex];
    if (!canvasEl) return 0;

    const containerRect = container.getBoundingClientRect();
    const canvasRect = canvasEl.getBoundingClientRect();
    const canvasTop =
      canvasRect.top - containerRect.top + container.scrollTop;

    return canvasTop + rectY;
  };

  const computeAllMatches = async (text) => {
    if (!textIndex || !text) return [];
    const scale = 1.5;
    const results = [];

    for (let p = 0; p < (textIndex.pageCount || 0); p++) {
      const pageRec = await ensurePageIndex(p, scale);
      if (!pageRec || !pageRec.items) continue;
      const spans = findAllSpans(pageRec.items, text);
      spans.forEach((s) => {
        results.push({
          pageIndex: p,
          rectPx: s.rect,
          score: s.score,
        });
      });
    }

    results.sort((a, b) => b.score - a.score);
    return results;
  };

  const scrollToMatch = (m) => {
    if (!container) return;

    const rect = m.rectPx;
    addHighlight(m.pageIndex, rect);

    const yAbs = absoluteY(m.pageIndex, rect[1]);
    const top = Math.max(0, yAbs - 80);

    container.scrollTo({
      top,
      behavior: "smooth",
    });
  };

  const handleJump = async (entry) => {
    if (!container) {
      window.alert("PDF viewer is not ready yet.");
      return;
    }
    const text = entry.value.trim();
    if (!text) {
      window.alert("This value is empty; nothing to locate in the PDF.");
      return;
    }
    const all = await computeAllMatches(text);
    if (!all.length) {
      window.alert("No matching text found in the PDF for this value.");
      return;
    }
    scrollToMatch(all[0]);
  };

  if (!data) {
    return (
      <Box>
        <Typography variant="body2" color="text.secondary">
          Load a PDF and JSON file to enable searching.
        </Typography>
      </Box>
    );
  }

  return (
    <Box>
      <Typography className="section-title">Search &amp; Locate in PDF</Typography>

      <Box sx={{ display: "flex", gap: 1, mb: 2 }}>
        <TextField
          fullWidth
          size="small"
          label="Search JSON values"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") handleSearch();
          }}
        />
        <Button variant="contained" onClick={handleSearch}>
          Search
        </Button>
      </Box>

      {matches.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          Enter text above to find fields and locate them in the PDF.
        </Typography>
      ) : (
        <Stack spacing={1}>
          {matches.map((entry, idx) => (
            <Paper
              key={idx}
              variant="outlined"
              sx={{ p: 1, display: "flex", flexDirection: "column", gap: 0.5 }}
            >
              <Typography variant="caption" color="text.secondary">
                {entry.path}
              </Typography>
              <Typography
                variant="body2"
                sx={{
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                {entry.value}
              </Typography>
              <Box sx={{ mt: 0.5 }}>
                <Button
                  size="small"
                  variant="text"
                  onClick={() => handleJump(entry)}
                >
                  Jump in PDF
                </Button>
              </Box>
            </Paper>
          ))}
        </Stack>
      )}
    </Box>
  );
}
