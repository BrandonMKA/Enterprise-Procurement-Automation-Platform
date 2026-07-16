import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  alpha,
  Box,
  Button,
  CircularProgress,
  Paper,
  Stack,
  TextField,
  Typography,
  Chip,
  IconButton,
  Tooltip,
  Divider,
} from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import FolderOpenRoundedIcon from "@mui/icons-material/FolderOpenRounded";
import DescriptionRoundedIcon from "@mui/icons-material/DescriptionRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import CancelRoundedIcon from "@mui/icons-material/CancelRounded";
import PendingActionsRoundedIcon from "@mui/icons-material/PendingActionsRounded";
import HourglassBottomRoundedIcon from "@mui/icons-material/HourglassBottomRounded";
import UploadFileRoundedIcon from "@mui/icons-material/UploadFileRounded";
import AccessTimeRoundedIcon from "@mui/icons-material/AccessTimeRounded";
import BusinessRoundedIcon from "@mui/icons-material/BusinessRounded";
import Inventory2RoundedIcon from "@mui/icons-material/Inventory2Rounded";
import ClearRoundedIcon from "@mui/icons-material/ClearRounded";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import { useStore } from "../store/StoreProvider.jsx";

function normalizeApiBaseUrl(raw) {
  return (raw || "http://localhost:8000")
    .replace("://0.0.0.0:", "://localhost:")
    .replace("0.0.0.0", "localhost");
}

function fmtDate(s) {
  if (!s) return "—";
  try {
    return new Date(s).toLocaleString();
  } catch {
    return String(s);
  }
}

function getStageKey(stage) {
  const value = String(stage || "").trim().toLowerCase();
  if (value === "implemented") return "implemented";
  if (value === "cancelled" || value === "canceled") return "cancelled";
  if (value === "ongoing" || value === "in progress") return "ongoing";
  if (value === "pre-rfq") return "pre-rfq";
  return "pre-po";
}

function getStageMeta(stage) {
  const key = getStageKey(stage);

  if (key === "implemented") {
    return {
      key,
      label: "Implemented",
      color: "success",
      icon: <CheckCircleRoundedIcon sx={{ fontSize: 16 }} />,
    };
  }

  if (key === "cancelled") {
    return {
      key,
      label: "Cancelled",
      color: "error",
      icon: <CancelRoundedIcon sx={{ fontSize: 16 }} />,
    };
  }

  if (key === "ongoing") {
    return {
      key,
      label: "Ongoing",
      color: "info",
      icon: <PendingActionsRoundedIcon sx={{ fontSize: 16 }} />,
    };
  }

  if (key === "pre-rfq") {
    return {
      key,
      label: "Pre-RFQ",
      color: "secondary",
      icon: <HourglassBottomRoundedIcon sx={{ fontSize: 16 }} />,
    };
  }

  return {
    key,
    label: "Pre-PO",
    color: "warning",
    icon: <HourglassBottomRoundedIcon sx={{ fontSize: 16 }} />,
  };
}

function StageBadge({ stage }) {
  const meta = getStageMeta(stage);

  return (
    <Box
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 0.75,
        px: 1.2,
        py: 0.55,
        borderRadius: "999px",
        fontSize: "0.8rem",
        fontWeight: 700,
        lineHeight: 1,
        border: "1px solid",
        ...(meta.color === "success" && {
          color: "success.dark",
          bgcolor: alpha("#2e7d32", 0.1),
          borderColor: alpha("#2e7d32", 0.2),
        }),
        ...(meta.color === "error" && {
          color: "error.dark",
          bgcolor: alpha("#d32f2f", 0.1),
          borderColor: alpha("#d32f2f", 0.2),
        }),
        ...(meta.color === "info" && {
          color: "info.dark",
          bgcolor: alpha("#0288d1", 0.1),
          borderColor: alpha("#0288d1", 0.2),
        }),
        ...(meta.color === "secondary" && {
          color: "secondary.dark",
          bgcolor: alpha("#9c27b0", 0.1),
          borderColor: alpha("#9c27b0", 0.2),
        }),
        ...(meta.color === "warning" && {
          color: "#8a6100",
          bgcolor: alpha("#ed6c02", 0.1),
          borderColor: alpha("#ed6c02", 0.2),
        }),
      }}
    >
      {meta.icon}
      {meta.label}
    </Box>
  );
}

function SummaryCard({ label, value, active = false, onClick }) {
  return (
    <Paper
      elevation={0}
      onClick={onClick}
      sx={{
        px: 2,
        py: 1.5,
        minWidth: 132,
        borderRadius: 3,
        border: "1px solid",
        borderColor: active ? "primary.main" : "divider",
        bgcolor: active ? alpha("#1976d2", 0.06) : "#fff",
        cursor: "pointer",
        transition: "all 0.18s ease",
        "&:hover": {
          transform: "translateY(-2px)",
          boxShadow: "0 8px 20px rgba(0,0,0,0.06)",
          borderColor: active ? "primary.main" : alpha("#1976d2", 0.3),
        },
      }}
    >
      <Typography variant="body2" color="text.secondary" sx={{ fontWeight: 700 }}>
        {label}
      </Typography>
      <Typography variant="h5" sx={{ fontWeight: 900, mt: 0.25 }}>
        {value}
      </Typography>
    </Paper>
  );
}

function FilterChip({ label, active, onClick }) {
  return (
    <Chip
      label={label}
      clickable
      onClick={onClick}
      color={active ? "primary" : "default"}
      variant={active ? "filled" : "outlined"}
      sx={{
        height: 34,
        borderRadius: "999px",
        fontWeight: 700,
      }}
    />
  );
}

function QuoteCard({ row, opening, onOpen }) {
  const stage = getStageMeta(row.tracking_stage);

  return (
    <Paper
      elevation={0}
      onClick={() => !opening && onOpen(row.id)}
      sx={{
        p: 2,
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
        cursor: opening ? "progress" : "pointer",
        transition: "all 0.18s ease",
        opacity: opening ? 0.78 : 1,
        "&:hover": {
          transform: opening ? "none" : "translateY(-2px)",
          boxShadow: opening ? "none" : "0 10px 24px rgba(0,0,0,0.07)",
          borderColor: opening ? "divider" : alpha("#1976d2", 0.35),
        },
      }}
    >
      <Stack
        direction={{ xs: "column", md: "row" }}
        spacing={2}
        alignItems={{ xs: "flex-start", md: "center" }}
        justifyContent="space-between"
      >
        <Stack direction="row" spacing={1.5} alignItems="flex-start" sx={{ minWidth: 0, flex: 1 }}>
          <Box
            sx={{
              width: 46,
              height: 46,
              borderRadius: 2.5,
              display: "grid",
              placeItems: "center",
              bgcolor: alpha("#1976d2", 0.08),
              color: "primary.main",
              flexShrink: 0,
            }}
          >
            <DescriptionRoundedIcon />
          </Box>

          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Stack
              direction={{ xs: "column", sm: "row" }}
              spacing={1}
              alignItems={{ xs: "flex-start", sm: "center" }}
              sx={{ mb: 0.75 }}
            >
              <Typography
                variant="h6"
                sx={{
                  fontWeight: 800,
                  lineHeight: 1.2,
                  wordBreak: "break-word",
                }}
              >
                {row.supplier || "Unknown Supplier"}
              </Typography>

              <StageBadge stage={row.tracking_stage} />
            </Stack>

            <Stack
              direction="row"
              spacing={2}
              flexWrap="wrap"
              useFlexGap
              sx={{ color: "text.secondary", mb: 1 }}
            >
              <Stack direction="row" spacing={0.75} alignItems="center">
                <Inventory2RoundedIcon sx={{ fontSize: 16 }} />
                <Typography variant="body2">
                  Quote #: <strong>{row.quote_number || "—"}</strong>
                </Typography>
              </Stack>

              <Stack direction="row" spacing={0.75} alignItems="center">
                <BusinessRoundedIcon sx={{ fontSize: 16 }} />
                <Typography variant="body2">
                  PO #: <strong>{row.po_number || "—"}</strong>
                </Typography>
              </Stack>

              <Stack direction="row" spacing={0.75} alignItems="center">
                <AccessTimeRoundedIcon sx={{ fontSize: 16 }} />
                <Typography variant="body2">{fmtDate(row.created_at)}</Typography>
              </Stack>
            </Stack>

            <Typography
              variant="body2"
              color="text.secondary"
              sx={{
                wordBreak: "break-word",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
            >
              {row.pdf_filename || "No filename available"}
            </Typography>
          </Box>
        </Stack>

        <Stack
          direction={{ xs: "row", md: "column" }}
          spacing={1}
          alignItems={{ xs: "center", md: "flex-end" }}
          sx={{ flexShrink: 0, width: { xs: "100%", md: "auto" } }}
        >
          <Button
            variant="contained"
            size="medium"
            startIcon={
              opening ? (
                <CircularProgress size={16} color="inherit" />
              ) : (
                <FolderOpenRoundedIcon />
              )
            }
            endIcon={!opening ? <OpenInNewRoundedIcon /> : null}
            onClick={(e) => {
              e.stopPropagation();
              if (!opening) onOpen(row.id);
            }}
            disabled={opening}
            sx={{
              minWidth: 150,
              fontWeight: 700,
              borderRadius: 2.5,
            }}
          >
            {opening ? "Opening..." : "Open Quote"}
          </Button>

          <Typography variant="caption" color="text.secondary">
            Order ID: {row.id}
          </Typography>
        </Stack>
      </Stack>
    </Paper>
  );
}

function LoadingCard() {
  return (
    <Paper
      elevation={0}
      sx={{
        p: 2,
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
      }}
    >
      <Stack direction="row" spacing={1.5}>
        <Box
          sx={{
            width: 46,
            height: 46,
            borderRadius: 2.5,
            bgcolor: alpha("#000", 0.06),
            flexShrink: 0,
          }}
        />
        <Box sx={{ flex: 1 }}>
          <Box
            sx={{
              height: 16,
              width: "34%",
              borderRadius: 999,
              bgcolor: alpha("#000", 0.06),
              mb: 1,
            }}
          />
          <Box
            sx={{
              height: 12,
              width: "64%",
              borderRadius: 999,
              bgcolor: alpha("#000", 0.05),
              mb: 0.75,
            }}
          />
          <Box
            sx={{
              height: 12,
              width: "52%",
              borderRadius: 999,
              bgcolor: alpha("#000", 0.04),
            }}
          />
        </Box>
      </Stack>
    </Paper>
  );
}

export default function OpenOldQuotePage() {
  const nav = useNavigate();

  const {
    loadPdfBuffer,
    setData,
    setOrderId,
    setEmailId,
    setTrackingStage,
    clearHistory,
    setPendingEmailDraft,
  } = useStore();

  const rawApiBaseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
  const apiBaseUrl = useMemo(() => normalizeApiBaseUrl(rawApiBaseUrl), [rawApiBaseUrl]);

  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [openingId, setOpeningId] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("all");

  const fetchOrders = async () => {
    setLoading(true);
    setError("");

    try {
      const res = await fetch(`${apiBaseUrl}/api/orders`);
      const text = await res.text();

      if (!res.ok) {
        throw new Error(text || `Failed to load orders (${res.status})`);
      }

      const data = JSON.parse(text);
      setRows(Array.isArray(data) ? data : []);
    } catch (e) {
      setRows([]);
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, []);

  const stats = useMemo(() => {
    const counts = {
      total: rows.length,
      "pre-po": 0,
      "pre-rfq": 0,
      ongoing: 0,
      implemented: 0,
      cancelled: 0,
    };

    rows.forEach((r) => {
      counts[getStageKey(r.tracking_stage)] += 1;
    });

    return counts;
  }, [rows]);

  const getLastSavedTime = (row) =>
    new Date(row.updated_at || row.created_at || 0).getTime();

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();

    return rows
      .filter((r) => {
        const stageKey = getStageKey(r?.tracking_stage);
        const matchesStage = stageFilter === "all" ? true : stageKey === stageFilter;

        if (!matchesStage) return false;
        if (!q) return true;

        const haystack = [
          r?.id,
          r?.supplier,
          r?.po_number,
          r?.quote_number,
          r?.tracking_stage,
          r?.pdf_filename,
          r?.created_at,
          r?.updated_at,
        ]
          .map((v) => String(v || "").toLowerCase())
          .join(" ");

        return haystack.includes(q);
      })
      .sort((a, b) => {
        const diff = getLastSavedTime(b) - getLastSavedTime(a);
        if (diff !== 0) return diff;
        return Number(b.id || 0) - Number(a.id || 0);
      });
  }, [rows, search, stageFilter]);

  const recentRows = useMemo(() => {
    return [...rows]
      .sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))
      .slice(0, 3);
  }, [rows]);

  const openOrderInReviewer = async (orderId) => {
    setOpeningId(orderId);
    setError("");

    try {
      const wsRes = await fetch(`${apiBaseUrl}/api/orders/${orderId}`);
      const wsText = await wsRes.text();

      if (!wsRes.ok) {
        throw new Error(wsText || `Workspace failed (${wsRes.status})`);
      }

      const ws = JSON.parse(wsText);
      const order = ws?.order ?? {};
      const json = ws?.json ?? order?.edited_json ?? order?.extracted_json ?? {};
      const email = ws?.email ?? null;

      const editedSubject = email?.edited_email_subject || "";
      const editedBody = email?.edited_email_body || "";
      const genSubject = email?.generated_email_subject || "";
      const genBody = email?.generated_email_body || "";

      let draft = null;
      if (editedSubject.trim() || editedBody.trim()) {
        draft = { subject: editedSubject, body: editedBody };
      } else if (genSubject.trim() || genBody.trim()) {
        draft = { subject: genSubject, body: genBody };
      }

      const trackingStage = order?.tracking_stage ?? null;
      const pdfFilename = order?.pdf_filename || `order-${orderId}.pdf`;

      const pdfRes = await fetch(`${apiBaseUrl}/api/orders/${orderId}/pdf`);
      if (!pdfRes.ok) {
        const t = await pdfRes.text();
        throw new Error(t || `PDF download failed (${pdfRes.status})`);
      }

      const pdfBuf = await pdfRes.arrayBuffer();

      clearHistory();
      await loadPdfBuffer(pdfBuf, pdfFilename);
      setPendingEmailDraft(draft);
      setOrderId(orderId);
      setEmailId(email?.id ?? null);
      setTrackingStage(trackingStage);
      setData(json || {});

      nav("/reviewer", {
        state: draft ? { emailDraft: draft } : undefined,
      });
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setOpeningId(null);
    }
  };

  const clearFilters = () => {
    setSearch("");
    setStageFilter("all");
  };

  return (
    <Box
      sx={{
        minHeight: "100vh",
        bgcolor: "#f6f8fb",
        p: { xs: 2, md: 3 },
      }}
    >
      <Box sx={{ maxWidth: 1320, mx: "auto" }}>
        <Paper
          elevation={0}
          sx={{
            p: { xs: 2, md: 2.5 },
            borderRadius: 4,
            border: "1px solid",
            borderColor: "divider",
            background:
              "linear-gradient(180deg, rgba(25,118,210,0.05) 0%, rgba(255,255,255,1) 48%)",
            mb: 2.5,
          }}
        >
          <Stack
            direction={{ xs: "column", lg: "row" }}
            alignItems={{ xs: "flex-start", lg: "center" }}
            justifyContent="space-between"
            spacing={2}
          >
            <Box>
              <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
                <Chip
                  label="Saved Orders Workspace"
                  color="primary"
                  variant="outlined"
                  sx={{ fontWeight: 700 }}
                />
              </Stack>

              <Typography
                variant="h3"
                sx={{
                  fontWeight: 900,
                  letterSpacing: "-0.03em",
                  fontSize: { xs: "2rem", md: "2.6rem" },
                  lineHeight: 1.05,
                }}
              >
                Saved Quotes
              </Typography>

              <Typography color="text.secondary" sx={{ mt: 1, maxWidth: 760 }}>
                Search, filter, and reopen extracted orders in the reviewer. This page is your
                workspace for continuing quote review and email follow-up.
              </Typography>
            </Box>

            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              <Button
                variant="outlined"
                startIcon={<ArrowBackRoundedIcon />}
                onClick={() => nav("/")}
                sx={{ borderRadius: 2.5, fontWeight: 700 }}
              >
                Back
              </Button>

              <Button
                variant="outlined"
                startIcon={<RefreshRoundedIcon />}
                onClick={fetchOrders}
                disabled={loading}
                sx={{ borderRadius: 2.5, fontWeight: 700 }}
              >
                Refresh
              </Button>

              <Button
                variant="contained"
                startIcon={<UploadFileRoundedIcon />}
                onClick={() => nav("/reviewer")}
                sx={{ borderRadius: 2.5, fontWeight: 700 }}
              >
                New Extraction
              </Button>
            </Stack>
          </Stack>
        </Paper>

        <Stack
          direction="row"
          spacing={1.5}
          sx={{
            overflowX: "auto",
            pb: 0.5,
            mb: 2.5,
          }}
        >
          <SummaryCard
            label="Total Quotes"
            value={stats.total}
            active={stageFilter === "all"}
            onClick={() => setStageFilter("all")}
          />
          <SummaryCard
            label="Pre-PO"
            value={stats["pre-po"]}
            active={stageFilter === "pre-po"}
            onClick={() => setStageFilter("pre-po")}
          />
          <SummaryCard
            label="Pre-RFQ"
            value={stats["pre-rfq"]}
            active={stageFilter === "pre-rfq"}
            onClick={() => setStageFilter("pre-rfq")}
          />
          <SummaryCard
            label="Ongoing"
            value={stats.ongoing}
            active={stageFilter === "ongoing"}
            onClick={() => setStageFilter("ongoing")}
          />
          <SummaryCard
            label="Implemented"
            value={stats.implemented}
            active={stageFilter === "implemented"}
            onClick={() => setStageFilter("implemented")}
          />
          <SummaryCard
            label="Cancelled"
            value={stats.cancelled}
            active={stageFilter === "cancelled"}
            onClick={() => setStageFilter("cancelled")}
          />
        </Stack>
        <Paper
          elevation={0}
          sx={{
            p: 2,
            borderRadius: 4,
            border: "1px solid",
            borderColor: "divider",
            mb: 2.5,
          }}
        >
          <Stack
            direction={{ xs: "column", lg: "row" }}
            spacing={1.5}
            alignItems={{ xs: "stretch", lg: "center" }}
            justifyContent="space-between"
          >
            <TextField
              fullWidth
              placeholder="Search by supplier, PO, quote number, stage, file name, or id..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              InputProps={{
                startAdornment: <SearchRoundedIcon color="action" sx={{ mr: 1 }} />,
                endAdornment: search ? (
                  <Tooltip title="Clear search">
                    <IconButton size="small" onClick={() => setSearch("")}>
                      <ClearRoundedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                ) : null,
              }}
              sx={{
                "& .MuiOutlinedInput-root": {
                  borderRadius: 3,
                },
              }}
            />
          </Stack>

          <Stack
            direction={{ xs: "column", sm: "row" }}
            alignItems={{ xs: "flex-start", sm: "center" }}
            justifyContent="space-between"
            spacing={1}
            sx={{ mt: 1.5 }}
          >
            <Stack direction="row" spacing={1} alignItems="center">
              <TuneRoundedIcon sx={{ fontSize: 18, color: "text.secondary" }} />
              <Typography variant="body2" color="text.secondary">
                Showing <strong>{filteredRows.length}</strong> of <strong>{rows.length}</strong>{" "}
                saved quote{rows.length === 1 ? "" : "s"}.
              </Typography>
            </Stack>

            {(search || stageFilter !== "all") && (
              <Button
                size="small"
                startIcon={<ClearRoundedIcon />}
                onClick={clearFilters}
                sx={{ fontWeight: 700 }}
              >
                Clear Filters
              </Button>
            )}
          </Stack>
        </Paper>

        {error ? (
          <Paper
            elevation={0}
            sx={{
              mb: 2.5,
              p: 1.5,
              borderRadius: 3,
              bgcolor: alpha("#d32f2f", 0.06),
              border: "1px solid",
              borderColor: alpha("#d32f2f", 0.2),
            }}
          >
            <Typography color="error" sx={{ fontWeight: 700 }}>
              Could not complete the request
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.25 }}>
              {error}
            </Typography>
          </Paper>
        ) : null}

        <Stack spacing={1.5}>
          {loading ? (
            <>
              <LoadingCard />
              <LoadingCard />
              <LoadingCard />
            </>
          ) : filteredRows.length > 0 ? (
            filteredRows.map((r) => (
              <QuoteCard
                key={r.id}
                row={r}
                opening={openingId === r.id}
                onOpen={openOrderInReviewer}
              />
            ))
          ) : (
            <Paper
              elevation={0}
              sx={{
                p: 4,
                borderRadius: 4,
                border: "1px solid",
                borderColor: "divider",
                textAlign: "center",
              }}
            >
              <Stack spacing={1.25} alignItems="center">
                <Box
                  sx={{
                    width: 58,
                    height: 58,
                    borderRadius: 3,
                    display: "grid",
                    placeItems: "center",
                    bgcolor: alpha("#1976d2", 0.08),
                    color: "primary.main",
                  }}
                >
                  <DescriptionRoundedIcon sx={{ fontSize: 30 }} />
                </Box>

                <Typography variant="h6" sx={{ fontWeight: 800 }}>
                  No saved quotes found
                </Typography>

                <Typography color="text.secondary" sx={{ maxWidth: 520 }}>
                  Try changing the search or filters, or start a new extraction to create your
                  first saved order.
                </Typography>

                <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
                  <Button variant="outlined" onClick={fetchOrders}>
                    Refresh
                  </Button>
                  <Button variant="contained" onClick={() => nav("/reviewer")}>
                    Open Reviewer
                  </Button>
                </Stack>
              </Stack>
            </Paper>
          )}
        </Stack>

        {!loading && filteredRows.length > 0 && (
          <>
            <Divider sx={{ my: 2.5 }} />
            <Typography variant="body2" color="text.secondary" align="center">
              Click any card to open it in the reviewer and continue editing the extracted quote.
            </Typography>
          </>
        )}
      </Box>
    </Box>
  );
}