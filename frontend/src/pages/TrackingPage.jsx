import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  alpha,
  Box,
  Button,
  CircularProgress,
  Divider,
  Drawer,
  FormControl,
  IconButton,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  TextField,
  Tooltip,
  Typography,
  Chip,
} from "@mui/material";
import ArrowBackRoundedIcon from "@mui/icons-material/ArrowBackRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import OpenInNewRoundedIcon from "@mui/icons-material/OpenInNewRounded";
import FolderOpenRoundedIcon from "@mui/icons-material/FolderOpenRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import CancelRoundedIcon from "@mui/icons-material/CancelRounded";
import PendingActionsRoundedIcon from "@mui/icons-material/PendingActionsRounded";
import HourglassBottomRoundedIcon from "@mui/icons-material/HourglassBottomRounded";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import ClearRoundedIcon from "@mui/icons-material/ClearRounded";
import AccessTimeRoundedIcon from "@mui/icons-material/AccessTimeRounded";
import BusinessRoundedIcon from "@mui/icons-material/BusinessRounded";
import Inventory2RoundedIcon from "@mui/icons-material/Inventory2Rounded";
import TrendingUpRoundedIcon from "@mui/icons-material/TrendingUpRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import AssignmentRoundedIcon from "@mui/icons-material/AssignmentRounded";
import InsightsRoundedIcon from "@mui/icons-material/InsightsRounded";
import NoteAltRoundedIcon from "@mui/icons-material/NoteAltRounded";
import { useStore } from "../store/StoreProvider.jsx";

const TRACKING_META_STORAGE_KEY = "te_tracking_meta_v1";

function normalizeApiBaseUrl(raw) {
  return (raw || "http://localhost:8000")
    .replace("://0.0.0.0:", "://localhost:")
    .replace("0.0.0.0", "localhost");
}

function fmtDate(value) {
  if (!value) return "—";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return String(value);
  }
}

function toDateKey(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function todayDateKey() {
  return toDateKey(new Date());
}

function daysAgoDateKey(daysAgo) {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - daysAgo);
  return toDateKey(d);
}

function escapeCsv(value) {
  const str = String(value ?? "");
  if (/[",\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function downloadCsv(filename, rows) {
  const csv = rows.map((row) => row.map(escapeCsv).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function loadTrackingMetaMap() {
  try {
    const raw = localStorage.getItem(TRACKING_META_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function saveTrackingMetaMap(map) {
  try {
    localStorage.setItem(TRACKING_META_STORAGE_KEY, JSON.stringify(map || {}));
  } catch {
    // ignore localStorage failures for now
  }
}

function deriveFyQ(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  const month = d.getMonth() + 1;
  const quarter = Math.ceil(month / 3);
  const fy = d.getFullYear();
  return `FY${String(fy).slice(-2)} Q${quarter}`;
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

function toBackendStage(stageKey) {
  switch (stageKey) {
    case "pre-po":
      return "Pre-PO";
    case "pre-rfq":
      return "Pre-RFQ";
    case "ongoing":
      return "Ongoing";
    case "implemented":
      return "Implemented";
    case "cancelled":
      return "Cancelled";
    default:
      return stageKey;
  }
}

async function updateTrackingStageRequest(apiBaseUrl, orderId, trackingStage) {
  const backendStage = toBackendStage(trackingStage);

  const res = await fetch(`${apiBaseUrl}/api/orders/${orderId}/stage`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stage: backendStage }),
  });

  const text = await res.text();

  if (!res.ok) {
    throw new Error(text || `Update failed (${res.status})`);
  }

  return text ? JSON.parse(text) : {};
}

function FilterChip({ label, active, onClick }) {
  return (
    <Chip
      label={label}
      onClick={onClick}
      clickable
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

function buildDefaultMeta(row) {
  return {
    data_line: "",
    fy_q: deriveFyQ(row?.created_at),
    project_request_date: toDateKey(row?.created_at),
    project_name: row?.pdf_filename ? row.pdf_filename.replace(/\.pdf$/i, "") : "",
    country: "",
    bu: "",
    internal_customer_contact: "",
    current_status: row?.tracking_stage || "",
    competitive_bid_deviation: "",
    suppliers_in_bid: row?.supplier || "",
    deviation_number: "",
    date_rfq_sent: "",
    contact: "",
    confirmation_from_supplier: "",
    po_number: row?.po_number || "",
    quote_number: row?.quote_number || "",
    customer_budget_estimated_cost: "",
    total_spend: "",
    saving_value: "",
    reduction_avoidance: "",
    tebit_number: "",
    lost_opportunity_if_deviated: "",
    comments: "",
  };
}

function mergeRowWithMeta(row, trackingMetaMap) {
  const savedMeta = trackingMetaMap[row.id] || {};
  const defaults = buildDefaultMeta(row);
  const meta = { ...defaults, ...savedMeta };

  return {
    ...row,
    trackingMeta: meta,
    display_status: meta.current_status || row.tracking_stage || "",
  };
}

function StatCard({ icon, label, value, tint = "#1976d2" }) {
  return (
    <Paper
      elevation={0}
      sx={{
        p: 2,
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
        minWidth: 0,
      }}
    >
      <Stack direction="row" spacing={1.25} alignItems="center">
        <Box
          sx={{
            width: 42,
            height: 42,
            borderRadius: 2.5,
            display: "grid",
            placeItems: "center",
            bgcolor: alpha(tint, 0.1),
            color: tint,
            flexShrink: 0,
          }}
        >
          {icon}
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="body2" color="text.secondary">
            {label}
          </Typography>
          <Typography variant="h5" sx={{ fontWeight: 900, lineHeight: 1.1 }}>
            {value}
          </Typography>
        </Box>
      </Stack>
    </Paper>
  );
}

function SectionCard({ icon, title, subtitle, children }) {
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
      <Stack direction="row" spacing={1.25} alignItems="center" sx={{ mb: 1.5 }}>
        <Box
          sx={{
            width: 34,
            height: 34,
            borderRadius: 2,
            display: "grid",
            placeItems: "center",
            bgcolor: alpha("#1976d2", 0.08),
            color: "primary.main",
            flexShrink: 0,
          }}
        >
          {icon}
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontWeight: 800 }}>{title}</Typography>
          {subtitle ? (
            <Typography variant="body2" color="text.secondary">
              {subtitle}
            </Typography>
          ) : null}
        </Box>
      </Stack>
      {children}
    </Paper>
  );
}

function TrackingCard({
  row,
  saving,
  onStageChange,
  onOpen,
  onEdit,
}) {
  const meta = row.trackingMeta || {};
  const commentsPreview = String(meta.comments || "").trim();
  const hasTrackingDetails =
    meta.project_name ||
    meta.country ||
    meta.bu ||
    meta.internal_customer_contact ||
    meta.deviation_number ||
    meta.date_rfq_sent ||
    meta.comments;

  return (
    <Paper
      elevation={0}
      sx={{
        p: 2,
        borderRadius: 3,
        border: "1px solid",
        borderColor: "divider",
        transition: "all 0.18s ease",
        "&:hover": {
          boxShadow: "0 10px 24px rgba(0,0,0,0.07)",
          borderColor: alpha("#1976d2", 0.28),
        },
      }}
    >
      <Stack spacing={1.75}>
        <Stack
          direction={{ xs: "column", xl: "row" }}
          spacing={2}
          alignItems={{ xs: "flex-start", xl: "center" }}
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
              <TrendingUpRoundedIcon />
            </Box>

            <Box sx={{ minWidth: 0, flex: 1 }}>
              <Stack
                direction={{ xs: "column", sm: "row" }}
                spacing={1}
                alignItems={{ xs: "flex-start", sm: "center" }}
                sx={{ mb: 0.75 }}
              >
                <Typography variant="h6" sx={{ fontWeight: 800, lineHeight: 1.2 }} noWrap>
                  {meta.project_name || row.supplier || "Unknown Supplier"}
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
                    Quote #: <strong>{row.quote_number || meta.quote_number || "—"}</strong>
                  </Typography>
                </Stack>

                <Stack direction="row" spacing={0.75} alignItems="center">
                  <BusinessRoundedIcon sx={{ fontSize: 16 }} />
                  <Typography variant="body2">
                    PO #: <strong>{row.po_number || meta.po_number || "—"}</strong>
                  </Typography>
                </Stack>

                <Stack direction="row" spacing={0.75} alignItems="center">
                  <AccessTimeRoundedIcon sx={{ fontSize: 16 }} />
                  <Typography variant="body2">{fmtDate(row.created_at)}</Typography>
                </Stack>
              </Stack>

              <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: commentsPreview ? 1 : 0 }}>
                {meta.fy_q ? (
                  <Chip size="small" label={meta.fy_q} variant="outlined" sx={{ fontWeight: 700 }} />
                ) : null}
                {meta.bu ? (
                  <Chip size="small" label={`BU: ${meta.bu}`} variant="outlined" sx={{ fontWeight: 700 }} />
                ) : null}
                {meta.country ? (
                  <Chip size="small" label={meta.country} variant="outlined" sx={{ fontWeight: 700 }} />
                ) : null}
                {meta.deviation_number ? (
                  <Chip size="small" label={`Deviation: ${meta.deviation_number}`} variant="outlined" sx={{ fontWeight: 700 }} />
                ) : null}
                {meta.confirmation_from_supplier ? (
                  <Chip
                    size="small"
                    label={`Supplier Confirmation: ${meta.confirmation_from_supplier}`}
                    variant="outlined"
                    sx={{ fontWeight: 700 }}
                  />
                ) : null}
              </Stack>

              {commentsPreview ? (
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{
                    display: "-webkit-box",
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: "vertical",
                    overflow: "hidden",
                    mb: 1,
                  }}
                >
                  {commentsPreview}
                </Typography>
              ) : null}

              <Typography variant="body2" color="text.secondary" noWrap>
                {row.pdf_filename || "No filename available"}
              </Typography>
            </Box>
          </Stack>

          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={1}
            alignItems={{ xs: "stretch", sm: "center" }}
            sx={{ flexShrink: 0 }}
          >
            <Select
              size="small"
              value={getStageKey(row.tracking_stage)}
              onChange={(e) => onStageChange(row.id, e.target.value)}
              disabled={saving}
              sx={{
                minWidth: 150,
                borderRadius: 2.5,
                fontWeight: 700,
                bgcolor: "#fff",
              }}
            >
              <MenuItem value="pre-po">Pre-PO</MenuItem>
              <MenuItem value="pre-rfq">Pre-RFQ</MenuItem>
              <MenuItem value="ongoing">Ongoing</MenuItem>
              <MenuItem value="implemented">Implemented</MenuItem>
              <MenuItem value="cancelled">Cancelled</MenuItem>
            </Select>

            <Button
              variant={hasTrackingDetails ? "outlined" : "contained"}
              size="medium"
              startIcon={<EditRoundedIcon />}
              onClick={() => onEdit(row)}
              sx={{
                minWidth: 140,
                fontWeight: 700,
                borderRadius: 2.5,
              }}
            >
              Edit Details
            </Button>

            <Button
              variant="contained"
              size="medium"
              startIcon={saving ? <CircularProgress size={16} color="inherit" /> : <FolderOpenRoundedIcon />}
              endIcon={!saving ? <OpenInNewRoundedIcon /> : null}
              onClick={() => onOpen(row.id)}
              disabled={saving}
              sx={{
                minWidth: 150,
                fontWeight: 700,
                borderRadius: 2.5,
              }}
            >
              {saving ? "Saving..." : "Open Quote"}
            </Button>
          </Stack>
        </Stack>
      </Stack>
    </Paper>
  );
}

function TrackingDetailsDrawer({
  open,
  row,
  form,
  onClose,
  onChange,
  onSave,
  saving,
}) {
  if (!row || !form) return null;

  const setField = (key, value) => onChange((prev) => ({ ...prev, [key]: value }));

  return (
    <Drawer anchor="right" open={open} onClose={onClose}>
      <Box
        sx={{
          width: { xs: "100vw", sm: 520, md: 620 },
          maxWidth: "100vw",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          bgcolor: "#f8fafc",
        }}
      >
        <Box
          sx={{
            px: 2.5,
            py: 2,
            borderBottom: "1px solid",
            borderColor: "divider",
            bgcolor: "#fff",
          }}
        >
          <Stack direction="row" alignItems="flex-start" justifyContent="space-between" spacing={2}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="h5" sx={{ fontWeight: 900, lineHeight: 1.1 }}>
                Tracking Details
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75 }}>
                Fill business and lifecycle fields that are not extracted from the PDF.
              </Typography>
              <Typography variant="body2" sx={{ mt: 1, fontWeight: 700 }}>
                {form.project_name || row.supplier || "Untitled Project"}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Quote #{row.quote_number || "—"} • PO #{row.po_number || "—"}
              </Typography>
            </Box>

            <Button onClick={onClose} sx={{ fontWeight: 700 }}>
              Close
            </Button>
          </Stack>
        </Box>

        <Box
          sx={{
            flex: 1,
            minHeight: 0,
            overflowY: "auto",
            p: 2,
            display: "flex",
            flexDirection: "column",
            gap: 2,
          }}
        >
          <SectionCard
            icon={<AssignmentRoundedIcon sx={{ fontSize: 18 }} />}
            title="Project Information"
            subtitle="Top-level fields used for tracking and export."
          >
            <Stack spacing={1.5}>
              <TextField
                label="Data Line"
                value={form.data_line}
                onChange={(e) => setField("data_line", e.target.value)}
                fullWidth
              />

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="FY & Q"
                  value={form.fy_q}
                  onChange={(e) => setField("fy_q", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="Project Request Date"
                  type="date"
                  value={form.project_request_date}
                  onChange={(e) => setField("project_request_date", e.target.value)}
                  fullWidth
                  InputLabelProps={{ shrink: true }}
                />
              </Stack>

              <TextField
                label="Project Name"
                value={form.project_name}
                onChange={(e) => setField("project_name", e.target.value)}
                fullWidth
              />

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="Country"
                  value={form.country}
                  onChange={(e) => setField("country", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="BU"
                  value={form.bu}
                  onChange={(e) => setField("bu", e.target.value)}
                  fullWidth
                />
              </Stack>

              <TextField
                label="Internal Customer Contact"
                value={form.internal_customer_contact}
                onChange={(e) => setField("internal_customer_contact", e.target.value)}
                fullWidth
              />

              <TextField
                label="Current Status"
                value={form.current_status}
                onChange={(e) => setField("current_status", e.target.value)}
                fullWidth
                placeholder="Ex: Waiting for RFQ response"
              />
            </Stack>
          </SectionCard>

          <SectionCard
            icon={<InsightsRoundedIcon sx={{ fontSize: 18 }} />}
            title="Bid / RFQ"
            subtitle="Supplier-side and deviation-related details."
          >
            <Stack spacing={1.5}>
              <TextField
                label="Competitive Bid / Deviation"
                value={form.competitive_bid_deviation}
                onChange={(e) => setField("competitive_bid_deviation", e.target.value)}
                fullWidth
              />

              <TextField
                label="Suppliers in BID"
                value={form.suppliers_in_bid}
                onChange={(e) => setField("suppliers_in_bid", e.target.value)}
                fullWidth
              />

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="Deviation #"
                  value={form.deviation_number}
                  onChange={(e) => setField("deviation_number", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="Date RFQ Sent"
                  type="date"
                  value={form.date_rfq_sent}
                  onChange={(e) => setField("date_rfq_sent", e.target.value)}
                  fullWidth
                  InputLabelProps={{ shrink: true }}
                />
              </Stack>

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="Contact"
                  value={form.contact}
                  onChange={(e) => setField("contact", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="Confirmation from Supplier"
                  value={form.confirmation_from_supplier}
                  onChange={(e) => setField("confirmation_from_supplier", e.target.value)}
                  fullWidth
                  placeholder="Yes / No / Pending"
                />
              </Stack>
            </Stack>
          </SectionCard>

          <SectionCard
            icon={<NoteAltRoundedIcon sx={{ fontSize: 18 }} />}
            title="Financial / Outcome"
            subtitle="Optional values for reporting and export."
          >
            <Stack spacing={1.5}>
              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="PO Number"
                  value={form.po_number}
                  onChange={(e) => setField("po_number", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="Quote Number"
                  value={form.quote_number}
                  onChange={(e) => setField("quote_number", e.target.value)}
                  fullWidth
                />
              </Stack>

              <TextField
                label="Customer Budget or Estimated Cost"
                value={form.customer_budget_estimated_cost}
                onChange={(e) => setField("customer_budget_estimated_cost", e.target.value)}
                fullWidth
              />

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="Total Spend ($)"
                  value={form.total_spend}
                  onChange={(e) => setField("total_spend", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="Saving Value ($)"
                  value={form.saving_value}
                  onChange={(e) => setField("saving_value", e.target.value)}
                  fullWidth
                />
              </Stack>

              <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                <TextField
                  label="Reduction / Avoidance"
                  value={form.reduction_avoidance}
                  onChange={(e) => setField("reduction_avoidance", e.target.value)}
                  fullWidth
                />
                <TextField
                  label="TEBIT Number"
                  value={form.tebit_number}
                  onChange={(e) => setField("tebit_number", e.target.value)}
                  fullWidth
                />
              </Stack>

              <TextField
                label="Lost Opportunity if Deviated $"
                value={form.lost_opportunity_if_deviated}
                onChange={(e) => setField("lost_opportunity_if_deviated", e.target.value)}
                fullWidth
              />

              <TextField
                label="Comments"
                value={form.comments}
                onChange={(e) => setField("comments", e.target.value)}
                fullWidth
                multiline
                minRows={4}
              />
            </Stack>
          </SectionCard>
        </Box>

        <Box
          sx={{
            px: 2.5,
            py: 2,
            borderTop: "1px solid",
            borderColor: "divider",
            bgcolor: "#fff",
          }}
        >
          <Stack direction="row" spacing={1} justifyContent="flex-end">
            <Button onClick={onClose} sx={{ fontWeight: 700 }}>
              Cancel
            </Button>
            <Button
              variant="contained"
              onClick={onSave}
              disabled={saving}
              startIcon={saving ? <CircularProgress size={16} color="inherit" /> : null}
              sx={{ fontWeight: 700, borderRadius: 2.5 }}
            >
              {saving ? "Saving..." : "Save Details"}
            </Button>
          </Stack>
        </Box>
      </Box>
    </Drawer>
  );
}

export default function TrackingPage() {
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
  const [trackingMetaMap, setTrackingMetaMap] = useState(() => loadTrackingMetaMap());
  const [loading, setLoading] = useState(true);
  const [openingId, setOpeningId] = useState(null);
  const [savingId, setSavingId] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [editedFromDate, setEditedFromDate] = useState(daysAgoDateKey(7));
  const [editedToDate, setEditedToDate] = useState(todayDateKey());
  const [quickRange, setQuickRange] = useState("7");

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeRow, setActiveRow] = useState(null);
  const [drawerForm, setDrawerForm] = useState(null);
  const [savingDrawer, setSavingDrawer] = useState(false);

  useEffect(() => {
    saveTrackingMetaMap(trackingMetaMap);
  }, [trackingMetaMap]);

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

  const mergedRows = useMemo(
    () => rows.map((row) => mergeRowWithMeta(row, trackingMetaMap)),
    [rows, trackingMetaMap]
  );

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();

    return mergedRows.filter((r) => {
      const stageKey = getStageKey(r?.tracking_stage);
      const matchesStage = stageFilter ? stageKey === stageFilter : true;

      const editedValue = r?.updated_at || r?.modified_at || r?.edited_at || r?.created_at;
      const editedKey = toDateKey(editedValue);

      const matchesFrom = editedFromDate ? editedKey >= editedFromDate : true;
      const matchesTo = editedToDate ? editedKey <= editedToDate : true;

      if (!matchesStage || !matchesFrom || !matchesTo) return false;
      if (!q) return true;

      const meta = r?.trackingMeta || {};

      const haystack = [
        r?.id,
        r?.supplier,
        r?.po_number,
        r?.quote_number,
        r?.tracking_stage,
        r?.pdf_filename,
        r?.created_at,
        r?.updated_at,
        r?.modified_at,
        r?.edited_at,
        meta?.data_line,
        meta?.fy_q,
        meta?.project_name,
        meta?.country,
        meta?.bu,
        meta?.internal_customer_contact,
        meta?.current_status,
        meta?.competitive_bid_deviation,
        meta?.suppliers_in_bid,
        meta?.deviation_number,
        meta?.date_rfq_sent,
        meta?.contact,
        meta?.confirmation_from_supplier,
        meta?.customer_budget_estimated_cost,
        meta?.total_spend,
        meta?.saving_value,
        meta?.reduction_avoidance,
        meta?.tebit_number,
        meta?.lost_opportunity_if_deviated,
        meta?.comments,
      ]
        .map((v) => String(v || "").toLowerCase())
        .join(" ");

      return haystack.includes(q);
    });
  }, [mergedRows, search, stageFilter, editedFromDate, editedToDate]);

  const stageCounts = useMemo(() => {
    return mergedRows.reduce(
      (acc, row) => {
        const key = getStageKey(row.tracking_stage);
        acc[key] = (acc[key] || 0) + 1;
        return acc;
      },
      {
        "pre-po": 0,
        "pre-rfq": 0,
        ongoing: 0,
        implemented: 0,
        cancelled: 0,
      }
    );
  }, [mergedRows]);

  const openOrderInReviewer = async (orderId) => {
    setOpeningId(orderId);
    setError("");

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

  const handleStageChange = async (orderId, stageKey) => {
    setSavingId(orderId);
    setError("");

    try {
      await updateTrackingStageRequest(apiBaseUrl, orderId, stageKey);

      setRows((prev) =>
        prev.map((r) =>
          r.id === orderId
            ? {
                ...r,
                tracking_stage: toBackendStage(stageKey),
              }
            : r
        )
      );

      setTrackingMetaMap((prev) => {
        const existing = prev[orderId] || {};
        return {
          ...prev,
          [orderId]: {
            ...existing,
            current_status: toBackendStage(stageKey),
          },
        };
      });
    } catch (e) {
      setError(e?.message || String(e));
    } finally {
      setSavingId(null);
    }
  };

  const applyPastDays = (days) => {
    setEditedFromDate(daysAgoDateKey(days));
    setEditedToDate(todayDateKey());
    setQuickRange(String(days));
  };

  const handleFromDateChange = (value) => {
    setEditedFromDate(value);
    setQuickRange("");
  };

  const handleToDateChange = (value) => {
    setEditedToDate(value);
    setQuickRange("");
  };

  const clearFilters = () => {
    setSearch("");
    setStageFilter("");
    setEditedFromDate(daysAgoDateKey(7));
    setEditedToDate(todayDateKey());
    setQuickRange("7");
  };

  const openEditDrawer = (row) => {
    setActiveRow(row);
    setDrawerForm({ ...(row?.trackingMeta || buildDefaultMeta(row)) });
    setDrawerOpen(true);
  };

  const closeEditDrawer = () => {
    if (savingDrawer) return;
    setDrawerOpen(false);
    setActiveRow(null);
    setDrawerForm(null);
  };

  const saveDrawerDetails = async () => {
    if (!activeRow || !drawerForm) return;
    setSavingDrawer(true);

    try {
      setTrackingMetaMap((prev) => ({
        ...prev,
        [activeRow.id]: {
          ...drawerForm,
          current_status: drawerForm.current_status || activeRow.tracking_stage || "",
        },
      }));
      closeEditDrawer();
    } finally {
      setSavingDrawer(false);
    }
  };

  const exportFilteredCsv = () => {
    const header = [
      "Order ID",
      "Data Line",
      "FY & Q",
      "Project Request Date",
      "Project Name",
      "Country",
      "BU",
      "Internal Customer Contact",
      "Current Status",
      "Tracking Stage",
      "Competitive Bid / Deviation",
      "Suppliers in BID",
      "Deviation #",
      "Date RFQ Sent",
      "Contact",
      "Confirmation from Supplier",
      "PO Number",
      "Quote Number",
      "Supplier",
      "PDF Filename",
      "Customer Budget or Estimated Cost",
      "Total Spend($)",
      "Saving Value($)",
      "Reduction/Avoidance",
      "TEBIT Number",
      "Lost Opportunity if Deviated $",
      "Comments",
      "Created At",
      "Updated At",
    ];

    const body = filteredRows.map((row) => {
      const meta = row.trackingMeta || {};
      return [
        row.id || "",
        meta.data_line || "",
        meta.fy_q || "",
        meta.project_request_date || "",
        meta.project_name || "",
        meta.country || "",
        meta.bu || "",
        meta.internal_customer_contact || "",
        meta.current_status || "",
        row.tracking_stage || "",
        meta.competitive_bid_deviation || "",
        meta.suppliers_in_bid || "",
        meta.deviation_number || "",
        meta.date_rfq_sent || "",
        meta.contact || "",
        meta.confirmation_from_supplier || "",
        meta.po_number || row.po_number || "",
        meta.quote_number || row.quote_number || "",
        row.supplier || "",
        row.pdf_filename || "",
        meta.customer_budget_estimated_cost || "",
        meta.total_spend || "",
        meta.saving_value || "",
        meta.reduction_avoidance || "",
        meta.tebit_number || "",
        meta.lost_opportunity_if_deviated || "",
        meta.comments || "",
        row.created_at || "",
        row.updated_at || row.modified_at || row.edited_at || "",
      ];
    });

    const stamp = new Date().toISOString().slice(0, 10);
    downloadCsv(`tracking-export-${stamp}.csv`, [header, ...body]);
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
            <Box sx={{ maxWidth: 840 }}>
              <Chip
                label="Status Workspace"
                color="primary"
                variant="outlined"
                sx={{ fontWeight: 700, mb: 1.25 }}
              />

              <Typography
                variant="h2"
                sx={{
                  fontWeight: 900,
                  letterSpacing: "-0.03em",
                  fontSize: { xs: "2rem", md: "3rem" },
                  lineHeight: 1.05,
                }}
              >
                Tracking Dashboard
              </Typography>

              <Typography
                color="text.secondary"
                sx={{ mt: 1.25, maxWidth: 720, fontSize: "1.04rem" }}
              >
                Review quote status, fill business tracking fields, export the filtered list, and jump
                directly into the reviewer when an order needs attention.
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
                startIcon={<DownloadRoundedIcon />}
                onClick={exportFilteredCsv}
                disabled={loading || filteredRows.length === 0}
                sx={{ borderRadius: 2.5, fontWeight: 700 }}
              >
                Export CSV
              </Button>
            </Stack>
          </Stack>
        </Paper>

        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", sm: "repeat(2, 1fr)", xl: "repeat(5, 1fr)" },
            gap: 1.5,
            mb: 2.5,
          }}
        >
          <StatCard
            icon={<TrendingUpRoundedIcon sx={{ fontSize: 22 }} />}
            label="Tracked Orders"
            value={mergedRows.length}
          />
          <StatCard
            icon={<HourglassBottomRoundedIcon sx={{ fontSize: 22 }} />}
            label="Pre-PO / Pre-RFQ"
            value={stageCounts["pre-po"] + stageCounts["pre-rfq"]}
            tint="#ed6c02"
          />
          <StatCard
            icon={<PendingActionsRoundedIcon sx={{ fontSize: 22 }} />}
            label="Ongoing"
            value={stageCounts.ongoing}
            tint="#0288d1"
          />
          <StatCard
            icon={<CheckCircleRoundedIcon sx={{ fontSize: 22 }} />}
            label="Implemented"
            value={stageCounts.implemented}
            tint="#2e7d32"
          />
          <StatCard
            icon={<CancelRoundedIcon sx={{ fontSize: 22 }} />}
            label="Cancelled"
            value={stageCounts.cancelled}
            tint="#d32f2f"
          />
        </Box>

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
              placeholder="Search by supplier, project, BU, quote number, PO, comments, deviation, file name, or id..."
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

            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              <FilterChip
                label="Pre-PO"
                active={stageFilter === "pre-po"}
                onClick={() => setStageFilter(stageFilter === "pre-po" ? "" : "pre-po")}
              />
              <FilterChip
                label="Pre-RFQ"
                active={stageFilter === "pre-rfq"}
                onClick={() => setStageFilter(stageFilter === "pre-rfq" ? "" : "pre-rfq")}
              />
              <FilterChip
                label="Ongoing"
                active={stageFilter === "ongoing"}
                onClick={() => setStageFilter(stageFilter === "ongoing" ? "" : "ongoing")}
              />
              <FilterChip
                label="Implemented"
                active={stageFilter === "implemented"}
                onClick={() => setStageFilter(stageFilter === "implemented" ? "" : "implemented")}
              />
              <FilterChip
                label="Cancelled"
                active={stageFilter === "cancelled"}
                onClick={() => setStageFilter(stageFilter === "cancelled" ? "" : "cancelled")}
              />
            </Stack>
          </Stack>

          <Stack
            direction={{ xs: "column", md: "row" }}
            spacing={1.5}
            alignItems={{ xs: "stretch", md: "center" }}
            sx={{ mt: 1.5, flexWrap: "wrap" }}
            useFlexGap
          >
            <TextField
              label="Last Edited From"
              type="date"
              size="small"
              value={editedFromDate}
              onChange={(e) => handleFromDateChange(e.target.value)}
              InputLabelProps={{ shrink: true }}
              sx={{
                minWidth: 180,
                "& .MuiOutlinedInput-root": {
                  borderRadius: 2.5,
                },
              }}
            />

            <TextField
              label="Last Edited To"
              type="date"
              size="small"
              value={editedToDate}
              onChange={(e) => handleToDateChange(e.target.value)}
              InputLabelProps={{ shrink: true }}
              sx={{
                minWidth: 180,
                "& .MuiOutlinedInput-root": {
                  borderRadius: 2.5,
                },
              }}
            />

            <Button
              variant={quickRange === "7" ? "contained" : "outlined"}
              onClick={() => applyPastDays(7)}
              sx={{ borderRadius: 2.5, fontWeight: 700 }}
            >
              Past 7 Days
            </Button>

            <Button
              variant={quickRange === "14" ? "contained" : "outlined"}
              onClick={() => applyPastDays(14)}
              sx={{ borderRadius: 2.5, fontWeight: 700 }}
            >
              Past 14 Days
            </Button>

            <Stack
              direction={{ xs: "column", sm: "row" }}
              alignItems={{ xs: "flex-start", sm: "center" }}
              justifyContent="space-between"
              spacing={1}
              sx={{ flex: 1 }}
            >
              <Stack direction="row" spacing={1} alignItems="center">
                <TuneRoundedIcon sx={{ fontSize: 18, color: "text.secondary" }} />
                <Typography variant="body2" color="text.secondary">
                  Showing <strong>{filteredRows.length}</strong> tracked order
                  {filteredRows.length === 1 ? "" : "s"}.
                </Typography>
              </Stack>

              {(search ||
                editedFromDate !== daysAgoDateKey(7) ||
                editedToDate !== todayDateKey() ||
                stageFilter) && (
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
            <Paper
              elevation={0}
              sx={{
                py: 4,
                borderRadius: 4,
                border: "1px solid",
                borderColor: "divider",
              }}
            >
              <Stack direction="row" spacing={1} alignItems="center" justifyContent="center">
                <CircularProgress size={18} />
                <Typography color="text.secondary">Loading tracked orders...</Typography>
              </Stack>
            </Paper>
          ) : filteredRows.length > 0 ? (
            filteredRows.map((r) => (
              <TrackingCard
                key={r.id}
                row={r}
                saving={savingId === r.id || openingId === r.id}
                onStageChange={handleStageChange}
                onOpen={openOrderInReviewer}
                onEdit={openEditDrawer}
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
                  <TrendingUpRoundedIcon sx={{ fontSize: 30 }} />
                </Box>

                <Typography variant="h6" sx={{ fontWeight: 800 }}>
                  No tracked orders found
                </Typography>

                <Typography color="text.secondary" sx={{ maxWidth: 520 }}>
                  Try changing the search, stage filters, or edited date range.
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
              Update a stage from the dropdown, edit business tracking details from the drawer, or
              export the current filtered list to CSV.
            </Typography>
          </>
        )}
      </Box>

      <TrackingDetailsDrawer
        open={drawerOpen}
        row={activeRow}
        form={drawerForm}
        onClose={closeEditDrawer}
        onChange={setDrawerForm}
        onSave={saveDrawerDetails}
        saving={savingDrawer}
      />
    </Box>
  );
}