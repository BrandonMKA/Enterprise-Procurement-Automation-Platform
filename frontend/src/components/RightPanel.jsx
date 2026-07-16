import React, {
  useEffect,
  useRef,
  useState,
  forwardRef,
  useImperativeHandle,
  useMemo,
} from "react";
import { useStore } from "../store/StoreProvider.jsx";
import PdfPage from "./PdfPage.jsx";
import {
  Box,
  Typography,
  Stack,
  IconButton,
  MenuItem,
  Select,
  Tooltip,
  Chip,
  alpha,
} from "@mui/material";
import ZoomOutIcon from "@mui/icons-material/ZoomOut";
import ZoomInIcon from "@mui/icons-material/ZoomIn";
import KeyboardArrowLeftRoundedIcon from "@mui/icons-material/KeyboardArrowLeftRounded";
import KeyboardArrowRightRoundedIcon from "@mui/icons-material/KeyboardArrowRightRounded";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";

const RightPanel = forwardRef((props, ref) => {
  const { pdfDoc, highlights, scrollTargetsRef, pdfScale, setPdfScale } = useStore();
  const containerRef = useRef(null);
  const [pageCount, setPageCount] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);

  useImperativeHandle(
    ref,
    () => ({
      getContainer: () => containerRef.current,
    }),
    []
  );

  useEffect(() => {
    setPageCount(pdfDoc ? pdfDoc.numPages : 0);
    setCurrentPage(1);
  }, [pdfDoc]);

  useEffect(() => {
    if (!pdfDoc || !containerRef.current) return;

    const rootEl = containerRef.current;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .map((e) => Number(e.target.getAttribute("data-page")) || 1)
          .sort((a, b) => a - b);

        if (visible.length) setCurrentPage(visible[0]);
      },
      {
        root: rootEl,
        threshold: 0,
        rootMargin: "-10% 0px -85% 0px",
      }
    );

    const anchors = Object.entries(scrollTargetsRef.current || {});
    anchors.forEach(([idx, el]) => {
      if (el) {
        el.setAttribute("data-page", String(Number(idx) + 1));
        observer.observe(el);
      }
    });

    return () => observer.disconnect();
  }, [pdfDoc, pageCount, scrollTargetsRef]);

  const zoomOptions = useMemo(() => {
    const base = [0.9, 1.0, 1.25, 1.5, 1.75, 2.0];
    const current = Number(pdfScale || 1.5);
    if (!base.some((z) => Math.abs(z - current) < 1e-9)) {
      base.push(current);
      base.sort((a, b) => a - b);
    }
    return base;
  }, [pdfScale]);

  const clampScale = (s) => Math.max(0.6, Math.min(3.0, s));

  const scrollToPage = (pageNum) => {
    const rootEl = containerRef.current;
    if (!rootEl || !pageCount) return;

    const safePage = Math.max(1, Math.min(pageNum, pageCount));
    const anchor = scrollTargetsRef.current?.[safePage - 1];
    if (!anchor) return;

    const rootRect = rootEl.getBoundingClientRect();
    const anchorRect = anchor.getBoundingClientRect();
    const targetTop = rootEl.scrollTop + (anchorRect.top - rootRect.top) - 12;

    rootEl.scrollTo({
      top: Math.max(0, targetTop),
      behavior: "smooth",
    });

    setCurrentPage(safePage);
  };

  const totalHighlights = Array.isArray(highlights) ? highlights.length : 0;

  if (!pdfDoc) {
    return (
      <Box
        sx={{
          height: "100%",
          display: "grid",
          placeItems: "center",
          bgcolor: "#f4f6f8",
          p: 3,
        }}
      >
        <Box
          sx={{
            width: "min(520px, 100%)",
            p: 3,
            borderRadius: 3,
            border: "1px solid",
            borderColor: "divider",
            bgcolor: "#fff",
            boxShadow: "0 8px 24px rgba(0,0,0,0.05)",
          }}
        >
          <Stack spacing={1.5} alignItems="center" textAlign="center">
            <Box
              sx={{
                width: 54,
                height: 54,
                borderRadius: 3,
                display: "grid",
                placeItems: "center",
                bgcolor: alpha("#1976d2", 0.08),
                color: "primary.main",
              }}
            >
              <DescriptionOutlinedIcon sx={{ fontSize: 28 }} />
            </Box>

            <Typography variant="h6" sx={{ fontWeight: 800 }}>
              No PDF loaded
            </Typography>

            <Typography color="text.secondary">
              Open a quote to preview the document, search for extracted values, and review
              highlights here.
            </Typography>
          </Stack>
        </Box>
      </Box>
    );
  }

  return (
    <div className="right-pane-shell">
      <div className="pdf-toolbar-overlay">
        <div className="pdf-toolbar-grid">
          <div className="pdf-toolbar-left">
            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
              <Chip
                size="small"
                variant="outlined"
                label={`Page ${currentPage} of ${pageCount || 0}`}
                sx={{ fontWeight: 700 }}
              />

              {totalHighlights > 0 ? (
                <Chip
                  size="small"
                  color="warning"
                  variant="outlined"
                  icon={<SearchRoundedIcon sx={{ fontSize: 16 }} />}
                  label={`${totalHighlights} highlight${totalHighlights === 1 ? "" : "s"}`}
                  sx={{ fontWeight: 700 }}
                />
              ) : null}
            </Stack>
          </div>

          <div className="pdf-toolbar-center">
            <Stack direction="row" spacing={1} alignItems="center">
              <Tooltip title="Previous page">
                <span>
                  <IconButton
                    size="small"
                    onClick={() => scrollToPage(currentPage - 1)}
                    disabled={currentPage <= 1}
                  >
                    <KeyboardArrowLeftRoundedIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>

              <Tooltip title="Zoom out">
                <span>
                  <IconButton
                    size="small"
                    onClick={() => setPdfScale(clampScale((pdfScale || 1.5) - 0.1))}
                  >
                    <ZoomOutIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>

              <Select
                size="small"
                value={Number(pdfScale || 1.5)}
                onChange={(e) => setPdfScale(Number(e.target.value))}
                sx={{
                  minWidth: 110,
                  bgcolor: "#fff",
                  borderRadius: 2,
                  "& .MuiSelect-select": {
                    fontWeight: 700,
                  },
                }}
                renderValue={(val) => `${Math.round(Number(val) * 100)}%`}
              >
                {zoomOptions.map((z) => (
                  <MenuItem key={z} value={z}>
                    {Math.round(z * 100)}%
                  </MenuItem>
                ))}
              </Select>

              <Tooltip title="Zoom in">
                <span>
                  <IconButton
                    size="small"
                    onClick={() => setPdfScale(clampScale((pdfScale || 1.5) + 0.1))}
                  >
                    <ZoomInIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>

              <Tooltip title="Next page">
                <span>
                  <IconButton
                    size="small"
                    onClick={() => scrollToPage(currentPage + 1)}
                    disabled={currentPage >= pageCount}
                  >
                    <KeyboardArrowRightRoundedIcon fontSize="small" />
                  </IconButton>
                </span>
              </Tooltip>
            </Stack>
          </div>

          <div className="pdf-toolbar-right">
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{ fontWeight: 600, pr: 0.5 }}
            >
              Reviewer Preview
            </Typography>
          </div>
        </div>
      </div>

      <div className="right-pane-scroll" ref={containerRef}>
        <div className="pdf-scroll-stack">
          {Array.from({ length: pageCount }).map((_, i) => (
            <PdfPage
              key={i}
              pageIndex={i}
              pageHighlights={highlights.filter((h) => h.pageIndex === i)}
              registerScrollAnchor={(el) => {
                scrollTargetsRef.current[i] = el;
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
});

export default RightPanel;