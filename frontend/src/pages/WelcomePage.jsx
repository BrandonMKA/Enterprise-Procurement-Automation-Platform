import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  alpha,
  Box,
  Button,
  CircularProgress,
  Paper,
  Stack,
  Typography,
  Chip,
} from "@mui/material";
import UploadFileRoundedIcon from "@mui/icons-material/UploadFileRounded";
import DescriptionRoundedIcon from "@mui/icons-material/DescriptionRounded";
import TrackChangesRoundedIcon from "@mui/icons-material/TrackChangesRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import CancelRoundedIcon from "@mui/icons-material/CancelRounded";
import PendingActionsRoundedIcon from "@mui/icons-material/PendingActionsRounded";
import HourglassBottomRoundedIcon from "@mui/icons-material/HourglassBottomRounded";
import { useStore } from "../store/StoreProvider.jsx";

function normalizeApiBaseUrl(raw) {
  return (raw || "http://localhost:8000")
    .replace("://0.0.0.0:", "://localhost:")
    .replace("0.0.0.0", "localhost");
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
        px: 1.1,
        py: 0.5,
        borderRadius: "999px",
        fontSize: "0.78rem",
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

function HeroActionCard({ title, description, icon, primary = false, buttonLabel, onClick }) {
  return (
    <Paper
      elevation={0}
      onClick={onClick}
      sx={{
        p: 2.25,
        flex: "1 1 300px",
        minHeight: 208,
        borderRadius: 4,
        border: "1px solid",
        borderColor: primary ? alpha("#1976d2", 0.35) : "divider",
        bgcolor: primary ? alpha("#1976d2", 0.03) : "#fff",
        cursor: "pointer",
        transition: "all 0.18s ease",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        "&:hover": {
          transform: "translateY(-3px)",
          boxShadow: "0 12px 26px rgba(0,0,0,0.08)",
          borderColor: primary ? "primary.main" : alpha("#1976d2", 0.3),
        },
      }}
    >
      <Stack spacing={1.5}>
        <Box
          sx={{
            width: 50,
            height: 50,
            borderRadius: 3,
            display: "grid",
            placeItems: "center",
            bgcolor: primary ? "primary.main" : alpha("#1976d2", 0.08),
            color: primary ? "primary.contrastText" : "primary.main",
          }}
        >
          {icon}
        </Box>

        <Box>
          <Typography variant="h6" sx={{ fontWeight: 800, mb: 0.75 }}>
            {title}
          </Typography>
          <Typography color="text.secondary" sx={{ lineHeight: 1.6 }}>
            {description}
          </Typography>
        </Box>
      </Stack>

      <Box sx={{ pt: 2.25 }}>
        <Button
          variant={primary ? "contained" : "outlined"}
          endIcon={<ArrowForwardRoundedIcon />}
          onClick={(e) => {
            e.stopPropagation();
            onClick();
          }}
          sx={{ fontWeight: 700, borderRadius: 2.5 }}
        >
          {buttonLabel}
        </Button>
      </Box>
    </Paper>
  );
}

function StatCard({ label, value }) {
  return (
    <Paper
      elevation={0}
      sx={{
        px: 2,
        py: 1.5,
        minWidth: 140,
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
        bgcolor: "#fff",
      }}
    >
      <Typography variant="body2" color="text.secondary" sx={{ fontWeight: 700 }}>
        {label}
      </Typography>
      <Typography variant="h5" sx={{ fontWeight: 900, mt: 0.2 }}>
        {value}
      </Typography>
    </Paper>
  );
}

function RecentCard({ row, opening, onOpen }) {
  return (
    <Paper
      elevation={0}
      onClick={() => !opening && onOpen(row.id)}
      sx={{
        p: 1.5,
        flex: "1 1 250px",
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
        cursor: opening ? "progress" : "pointer",
        transition: "all 0.18s ease",
        opacity: opening ? 0.78 : 1,
        "&:hover": {
          transform: opening ? "none" : "translateY(-2px)",
          boxShadow: opening ? "none" : "0 10px 22px rgba(0,0,0,0.06)",
          borderColor: opening ? "divider" : alpha("#1976d2", 0.3),
        },
      }}
    >
      <Stack spacing={0.75}>
        <Typography sx={{ fontWeight: 800 }} noWrap>
          {row.supplier || "Unknown Supplier"}
        </Typography>

        <Typography variant="body2" color="text.secondary" noWrap>
          Quote #: {row.quote_number || "—"}
        </Typography>

        <Typography variant="body2" color="text.secondary" noWrap>
          PO #: {row.po_number || "—"}
        </Typography>

        <StageBadge stage={row.tracking_stage} />

        <Button
          variant="contained"
          size="small"
          onClick={(e) => {
            e.stopPropagation();
            if (!opening) onOpen(row.id);
          }}
          disabled={opening}
          sx={{ fontWeight: 700, borderRadius: 2.5, alignSelf: "flex-start", mt: 0.25 }}
        >
          {opening ? "Opening..." : "Open"}
        </Button>
      </Stack>
    </Paper>
  );
}

export default function WelcomePage() {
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

  const [orders, setOrders] = useState({
    loading: true,
    rows: [],
    err: "",
    openingId: null,
  });

  const fetchRecentOrders = async () => {
    setOrders((prev) => ({ ...prev, loading: true, err: "" }));

    try {
      const url = new URL(`${apiBaseUrl}/api/orders`);
      url.searchParams.set("limit", "6");

      const res = await fetch(url.toString());
      const text = await res.text();

      if (!res.ok) {
        throw new Error(text || `Orders failed (${res.status})`);
      }

      const data = JSON.parse(text);
      setOrders((prev) => ({
        ...prev,
        loading: false,
        rows: Array.isArray(data) ? data : [],
        err: "",
      }));
    } catch (e) {
      setOrders((prev) => ({
        ...prev,
        loading: false,
        rows: [],
        err: e?.message || String(e),
      }));
    }
  };

  useEffect(() => {
    fetchRecentOrders();
  }, []);

  const stats = useMemo(() => {
    const rows = orders.rows || [];
    const counts = {
      total: rows.length,
      prepo: 0,
      ongoing: 0,
      done: 0,
      cancelled: 0,
    };

    rows.forEach((r) => {
      const k = getStageKey(r.tracking_stage);
      if (k === "implemented") counts.done += 1;
      else if (k === "ongoing") counts.ongoing += 1;
      else if (k === "cancelled") counts.cancelled += 1;
      else counts.prepo += 1;
    });

    return counts;
  }, [orders.rows]);

  const getLastSavedTime = (row) =>
  new Date(row.updated_at || row.created_at || 0).getTime();

  const recentRows = useMemo(() => {
    return [...(orders.rows || [])]
      .sort((a, b) => {
        const diff = getLastSavedTime(b) - getLastSavedTime(a);
        if (diff !== 0) return diff;
        return Number(b.id || 0) - Number(a.id || 0);
      })
      .slice(0, 3);
  }, [orders.rows]);

  const openOrderInReviewer = async (orderId) => {
    setOrders((prev) => ({ ...prev, openingId: orderId, err: "" }));

    try {
      const wsRes = await fetch(`${apiBaseUrl}/api/orders/${orderId}`);
      const wsText = await wsRes.text();
      if (!wsRes.ok) throw new Error(wsText || `Workspace failed (${wsRes.status})`);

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

      const pdfUrlRes = await fetch(`${apiBaseUrl}/api/orders/${orderId}/pdf-url`);
      const pdfUrlText = await pdfUrlRes.text();

      if (!pdfUrlRes.ok) {
        throw new Error(pdfUrlText || `PDF URL failed (${pdfUrlRes.status})`);
      }

      const pdfUrlPayload = JSON.parse(pdfUrlText);
      const signedPdfUrl = pdfUrlPayload?.url;
      const resolvedPdfFilename = pdfUrlPayload?.filename || pdfFilename;

      if (!signedPdfUrl) {
        throw new Error("Signed PDF URL was not returned");
      }

      const pdfRes = await fetch(signedPdfUrl);
      if (!pdfRes.ok) {
        const t = await pdfRes.text();
        throw new Error(t || `Signed PDF download failed (${pdfRes.status})`);
      }

      const pdfBuf = await pdfRes.arrayBuffer();

      await loadPdfBuffer(pdfBuf, resolvedPdfFilename);

      setPendingEmailDraft(draft);
      clearHistory();
      setOrderId(orderId);
      setEmailId(email?.id ?? null);
      setTrackingStage(trackingStage);
      setData(json || {});

      nav("/reviewer", { state: draft ? { emailDraft: draft } : undefined });
    } catch (e) {
      setOrders((prev) => ({ ...prev, err: e?.message || String(e) }));
    } finally {
      setOrders((prev) => ({ ...prev, openingId: null }));
    }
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
            p: { xs: 2, md: 2.75 },
            borderRadius: 4,
            border: "1px solid",
            borderColor: "divider",
            background:
              "linear-gradient(180deg, rgba(25,118,210,0.06) 0%, rgba(255,255,255,1) 54%)",
            mb: 2.5,
          }}
        >
          <Stack
            direction={{ xs: "column", lg: "row" }}
            alignItems={{ xs: "flex-start", lg: "center" }}
            justifyContent="space-between"
            spacing={2}
          >
            <Box sx={{ maxWidth: { xs: "100%", lg: 1040 } }}>
              <Stack
                direction="row"
                alignItems="center"
                flexWrap="wrap"
                gap={1.25}
                sx={{ mb: 1.25 }}
              >
                <Chip
                  label="TE Connectivity Workspace"
                  color="primary"
                  variant="outlined"
                  sx={{ fontWeight: 700 }}
                />
                <Typography
                  component="span"
                  sx={{
                    fontWeight: 700,
                    letterSpacing: "-0.02em",
                    fontSize: { xs: "0.95rem", sm: "1.05rem" },
                    lineHeight: 1.3,
                    color: "text.primary",
                  }}
                >
                  TE Connectivity - Quote Reviewer
                </Typography>
              </Stack>

              <Typography
                color="text.secondary"
                sx={{ mt: 0.5, maxWidth: { xs: "100%", lg: "none" }, fontSize: "1.04rem" }}
              >
                Extract quotes, review structured data, generate email drafts, and manage saved
                orders from one workspace.
              </Typography>
            </Box>

            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              <Button
                variant="outlined"
                startIcon={<RefreshRoundedIcon />}
                onClick={fetchRecentOrders}
                disabled={orders.loading}
                sx={{ borderRadius: 2.5, fontWeight: 700 }}
              >
                Refresh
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
          <StatCard label="Recent Quotes" value={stats.total} />
          <StatCard label="Pre-PO / Pre-RFQ" value={stats.prepo} />
          <StatCard label="Ongoing" value={stats.ongoing} />
          <StatCard label="Implemented" value={stats.done} />
          <StatCard label="Cancelled" value={stats.cancelled} />
        </Stack>

        <Stack
          direction="row"
          spacing={2}
          sx={{
            mb: 2.5,
            flexWrap: "wrap",
          }}
        >
          <HeroActionCard
            title="Start New Quote"
            description="Open a quote, run extraction, and review the structured data in the reviewer workspace."
            icon={<UploadFileRoundedIcon />}
            primary
            buttonLabel="Go to Reviewer"
            onClick={() => nav("/reviewer")}
          />

          <HeroActionCard
            title="Open Saved Quotes"
            description="Search and reopen previously extracted orders, review changes, and continue email follow-up."
            icon={<DescriptionRoundedIcon />}
            buttonLabel="Open Saved Workspace"
            onClick={() => nav("/open")}
          />

          <HeroActionCard
            title="Tracking Dashboard"
            description="Monitor order stages, keep status updates organized, and move quotes through the process."
            icon={<TrackChangesRoundedIcon />}
            buttonLabel="Go to Tracking"
            onClick={() => nav("/tracking")}
          />
        </Stack>

        <Paper
          elevation={0}
          sx={{
            p: 2,
            borderRadius: 4,
            border: "1px solid",
            borderColor: "divider",
          }}
        >
          <Stack
            direction={{ xs: "column", md: "row" }}
            alignItems={{ xs: "flex-start", md: "center" }}
            justifyContent="space-between"
            spacing={1}
            sx={{ mb: 1.5 }}
          >
            <Box>
              <Typography variant="h6" sx={{ fontWeight: 800 }}>
                Recent Activity
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Quick access to your latest saved quotes.
              </Typography>
            </Box>

            <Button
              variant="text"
              endIcon={<ArrowForwardRoundedIcon />}
              onClick={() => nav("/open")}
              sx={{ fontWeight: 700 }}
            >
              View all saved quotes
            </Button>
          </Stack>

          {orders.err ? (
            <Paper
              elevation={0}
              sx={{
                mb: 2,
                p: 1.5,
                borderRadius: 3,
                bgcolor: alpha("#d32f2f", 0.06),
                border: "1px solid",
                borderColor: alpha("#d32f2f", 0.2),
              }}
            >
              <Typography color="error" sx={{ fontWeight: 700 }}>
                Could not load recent orders
              </Typography>
              <Typography color="text.secondary" sx={{ mt: 0.25 }}>
                {orders.err}
              </Typography>
            </Paper>
          ) : null}

          {orders.loading ? (
            <Stack direction="row" spacing={1} alignItems="center" sx={{ py: 3 }}>
              <CircularProgress size={18} />
              <Typography color="text.secondary">Loading recent quotes...</Typography>
            </Stack>
          ) : recentRows.length > 0 ? (
            <Stack
              direction="row"
              spacing={1.25}
              sx={{
                flexWrap: "wrap",
              }}
            >
              {recentRows.map((r) => (
                <RecentCard
                  key={r.id}
                  row={r}
                  opening={orders.openingId === r.id}
                  onOpen={openOrderInReviewer}
                />
              ))}
            </Stack>
          ) : (
            <Paper
              elevation={0}
              sx={{
                p: 4,
                borderRadius: 4,
                border: "1px dashed",
                borderColor: "divider",
                textAlign: "center",
                bgcolor: "#fcfcfd",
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
                  No saved quotes yet
                </Typography>

                <Typography color="text.secondary" sx={{ maxWidth: 520 }}>
                  Run extraction on a PDF to create your first saved order and start building your
                  quote workspace.
                </Typography>

                <Button
                  variant="contained"
                  onClick={() => nav("/reviewer")}
                  sx={{ mt: 1, borderRadius: 2.5, fontWeight: 700 }}
                >
                  Start New Quote
                </Button>
              </Stack>
            </Paper>
          )}
        </Paper>
      </Box>
    </Box>
  );
}