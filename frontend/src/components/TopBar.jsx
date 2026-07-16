import React, { useMemo, useState } from "react";
import {
  AppBar,
  Toolbar,
  Typography,
  Button,
  Stack,
  CircularProgress,
  Backdrop,
  Chip,
  Tooltip,
  IconButton,
  Box,
  alpha,
} from "@mui/material";
import { useStore } from "../store/StoreProvider.jsx";
import { useNavigate } from "react-router-dom";
import HomeRoundedIcon from "@mui/icons-material/HomeRounded";
import FolderOpenRoundedIcon from "@mui/icons-material/FolderOpenRounded";
import AutoAwesomeRoundedIcon from "@mui/icons-material/AutoAwesomeRounded";
import MailOutlineRoundedIcon from "@mui/icons-material/MailOutlineRounded";
import SaveRoundedIcon from "@mui/icons-material/SaveRounded";
import CheckCircleRoundedIcon from "@mui/icons-material/CheckCircleRounded";
import ErrorOutlineRoundedIcon from "@mui/icons-material/ErrorOutlineRounded";
import SyncRoundedIcon from "@mui/icons-material/SyncRounded";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";
import TemplatePickerDialog from "./TemplatePickerDialog.jsx";

function fmtDateTime(value) {
  if (!value) return "";
  try {
    const d = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(d.getTime())) return "";
    return new Intl.DateTimeFormat("en-US", {
      month: "2-digit",
      day: "2-digit",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    }).format(d);
  } catch {
    return "";
  }
}

export default function TopBar({ onGenerateEmail }) {
  const {
    loadPdfBuffer,
    setData,
    setJsonPath,
    data,
    pdfPath,
    pdfBufferRef,
    orderId,
    setOrderId,
    setEmailId,
    setTrackingStage,
    setPendingEmailDraft,
    clearHistory,
    jsonAutosaveStatus,
    jsonAutosaveError,
    jsonLastSavedAt,
  } = useStore();

  const [isExtracting, setIsExtracting] = useState(false);
  const [savingEmail, setSavingEmail] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  const [templateDialogOpen, setTemplateDialogOpen] = useState(false);

  const rawApiBaseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
  const apiBaseUrl = useMemo(
    () =>
      rawApiBaseUrl
        .replace("://0.0.0.0:", "://localhost:")
        .replace("0.0.0.0", "localhost"),
    [rawApiBaseUrl]
  );

  const toUint8Array = (buf) => {
    if (!buf) return null;
    if (buf instanceof ArrayBuffer) return new Uint8Array(buf);
    if (ArrayBuffer.isView(buf)) {
      return new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
    }
    if (buf?.data && Array.isArray(buf.data)) return new Uint8Array(buf.data);
    return null;
  };

  const hasLoadedQuote = !!pdfPath || !!orderId;
  const hasData = !!data && typeof data === "object" && Object.keys(data).length > 0;

  const saveMeta = useMemo(() => {
    if (!orderId) {
      return {
        label: hasData ? "Ready" : "No Data",
        color: "default",
        icon: <DescriptionOutlinedIcon sx={{ fontSize: 16 }} />,
        detail: hasData ? "Extracted data loaded" : "Open a quote or run extraction",
      };
    }

    if (jsonAutosaveStatus === "saving") {
      return {
        label: "Saving…",
        color: "info",
        icon: <SyncRoundedIcon sx={{ fontSize: 16 }} />,
        detail: "Saving reviewer changes",
      };
    }

    if (jsonAutosaveStatus === "saved") {
      return {
        label: "Saved",
        color: "success",
        icon: <CheckCircleRoundedIcon sx={{ fontSize: 16 }} />,
        detail: jsonLastSavedAt
          ? `Last saved ${fmtDateTime(jsonLastSavedAt)}`
          : "Changes saved",
      };
    }

    if (jsonAutosaveStatus === "error") {
      return {
        label: "Save Error",
        color: "error",
        icon: <ErrorOutlineRoundedIcon sx={{ fontSize: 16 }} />,
        detail: jsonAutosaveError || "Could not save changes",
      };
    }

    return {
      label: "Ready",
      color: "default",
      icon: <SaveRoundedIcon sx={{ fontSize: 16 }} />,
      detail: jsonLastSavedAt ? `Last saved ${fmtDateTime(jsonLastSavedAt)}` : "Ready",
    };
  }, [orderId, hasData, jsonAutosaveStatus, jsonAutosaveError, jsonLastSavedAt]);

  const handleOpenPdf = async () => {
    try {
      setError("");

      const res = await window.api.openPdf();
      if (!res) return;

      clearHistory();
      setData(null);
      setJsonPath(null);
      setOrderId(null);
      setEmailId(null);
      setTrackingStage?.(null);
      setPendingEmailDraft?.(null);

      await loadPdfBuffer(res.buffer, res.path);
    } catch (e) {
      console.error(e);
      setError(e?.message || String(e));
    }
  };

  const handleGenerateEmail = async (templateId) => {
    if (!orderId) {
      console.error("Missing orderId");
      return;
    }
  
    try {
      const res = await fetch(`/api/orders/${orderId}/email/generate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          template_id: templateId,
        }),
      });
  
      const data = await res.json();
  
      if (!res.ok) {
        console.error("Email generation failed:", data);
        return;
      }
  
      console.log("Generated email:", data);
  
      // OPTIONAL: update your UI state here if needed
      // setEmail(data)
  
    } catch (err) {
      console.error("Error generating email:", err);
    }
  };

  const handleRunExtraction = async () => {
    if (!pdfPath) {
      setError("Open a PDF first.");
      return;
    }

    setIsExtracting(true);
    setError("");

    try {
      const buffer = pdfBufferRef?.current;
      const bytes = toUint8Array(buffer);
      if (!bytes) throw new Error("No PDF buffer available.");

      const filename = (pdfPath || "upload.pdf").split(/[/\\]/).pop();
      const blob = new Blob([bytes], { type: "application/pdf" });

      const form = new FormData();
      form.append("file", blob, filename);

      const res = await fetch(`${apiBaseUrl}/api/extract`, {
        method: "POST",
        body: form,
      });

      const text = await res.text();
      if (!res.ok) throw new Error(text || `Extract failed (${res.status})`);

      const out = JSON.parse(text);

      setData(out.data || {});
      setJsonPath(null);
      setOrderId(out.order_id ?? null);
      setEmailId(null);
      setTrackingStage?.(null);
      setPendingEmailDraft?.(null);
      clearHistory();
    } catch (e) {
      console.error(e);
      setError(e?.message || String(e));
    } finally {
      setIsExtracting(false);
    }
  };

  const handleGenerateEmailClick = () => {
    if (!data) {
      setError("No JSON loaded yet. Run extraction first.");
      return;
    }
    if (!orderId) {
      setError("No order_id. Run extraction first so email can be saved to database.");
      return;
    }
    setTemplateDialogOpen(true);
  };

  const generateEmailWithTemplate = async (templateIdOrNull) => {
    if (!data) throw new Error("No JSON loaded.");
    if (!orderId) throw new Error("No order_id. Run extraction first.");

    setSavingEmail(true);
    setError("");

    try {
      const res = await fetch(`${apiBaseUrl}/api/orders/${orderId}/email/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          data,
          template_id: templateIdOrNull ?? null,
        }),
      });

      const text = await res.text();
      if (!res.ok) throw new Error(text || `Generate email failed (${res.status})`);

      const out = JSON.parse(text);

      const subject = out?.subject ?? "";
      const body = out?.body ?? "";

      if (out?.email_id) setEmailId(out.email_id);

      onGenerateEmail?.(subject, body);
    } catch (e) {
      console.error(e);
      setError(e?.message || String(e));
    } finally {
      setSavingEmail(false);
    }
  };

  const isBusy = isExtracting || savingEmail;

  return (
    <>
      <AppBar
        position="static"
        elevation={0}
        color="inherit"
        sx={{
          borderBottom: "1px solid",
          borderColor: "divider",
          bgcolor: "#fff",
        }}
      >
        <Toolbar
          sx={{
            minHeight: 78,
            px: { xs: 2, md: 3 },
            py: 1,
            gap: 2,
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <Stack
            direction="row"
            spacing={2}
            alignItems="center"
            sx={{ minWidth: 0, flex: 1 }}
          >
            <Box sx={{ minWidth: 0 }}>
              <Typography
                variant="h4"
                sx={{
                  fontWeight: 900,
                  letterSpacing: "-0.03em",
                  lineHeight: 1.02,
                }}
              >
                PDF Reviewer
              </Typography>

              <Stack
                direction="row"
                spacing={1.25}
                alignItems="center"
                flexWrap="wrap"
                useFlexGap
                sx={{ mt: 0.75 }}
              >
                <Chip
                  size="small"
                  label={hasLoadedQuote ? "Quote Loaded" : "No Quote Open"}
                  color={hasLoadedQuote ? "primary" : "default"}
                  variant={hasLoadedQuote ? "filled" : "outlined"}
                  sx={{ fontWeight: 700, height: 26 }}
                />

                {pdfPath ? (
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{
                      maxWidth: 380,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                    title={pdfPath}
                  >
                    {pdfPath.split(/[/\\]/).pop()}
                  </Typography>
                ) : null}
              </Stack>
            </Box>
          </Stack>

          <Stack
            direction="row"
            spacing={1}
            alignItems="center"
            sx={{ flexShrink: 0, flexWrap: "wrap", justifyContent: "flex-end" }}
            useFlexGap
          >
            <Tooltip title={saveMeta.detail}>
              <Chip
                icon={saveMeta.icon}
                label={saveMeta.label}
                color={saveMeta.color}
                variant={saveMeta.color === "default" ? "outlined" : "filled"}
                sx={{
                  fontWeight: 700,
                  borderRadius: 999,
                  height: 36,
                  "& .MuiChip-icon": { ml: 1 },
                }}
              />
            </Tooltip>

            <Button
              variant="outlined"
              startIcon={<FolderOpenRoundedIcon />}
              onClick={handleOpenPdf}
              disabled={isBusy}
              sx={{ minHeight: 42, borderRadius: 2.5, fontWeight: 700 }}
            >
              Open Quote
            </Button>

            <Button
              variant="contained"
              startIcon={<AutoAwesomeRoundedIcon />}
              onClick={handleRunExtraction}
              disabled={!pdfPath || isBusy}
              sx={{
                minHeight: 42,
                borderRadius: 2.5,
                fontWeight: 700,
                boxShadow: !pdfPath || isBusy ? "none" : "0 6px 16px rgba(25,118,210,0.22)",
              }}
            >
              {isExtracting ? "Extracting..." : "Run Extraction"}
            </Button>

            <Button
              variant={hasData && orderId ? "contained" : "outlined"}
              startIcon={savingEmail ? <CircularProgress size={18} /> : <MailOutlineRoundedIcon />}
              onClick={handleGenerateEmailClick}
              disabled={!data || !orderId || isBusy}
              sx={{
                minHeight: 42,
                borderRadius: 2.5,
                fontWeight: 700,
                color: hasData && orderId ? "#8e24aa" : undefined,
                borderColor: hasData && orderId ? alpha("#8e24aa", 0.4) : undefined,
                backgroundColor: hasData && orderId ? alpha("#8e24aa", 0.08) : undefined,
                "&:hover": hasData && orderId
                  ? {
                      backgroundColor: alpha("#8e24aa", 0.14),
                      borderColor: alpha("#8e24aa", 0.5),
                    }
                  : undefined,
              }}
              title={!orderId ? "Run extraction first to create an order_id" : ""}
            >
              Generate Email
            </Button>

            <Tooltip title="Home">
              <IconButton
                onClick={() => navigate("/")}
                size="small"
                sx={{ ml: 0.5 }}
                aria-label="home"
                disabled={isBusy}
              >
                <HomeRoundedIcon />
              </IconButton>
            </Tooltip>
          </Stack>
        </Toolbar>

        {error && (
          <Box sx={{ px: 3, pb: 1.25, color: "error.main", fontSize: 13, fontWeight: 600 }}>
            {error}
          </Box>
        )}
      </AppBar>

      <TemplatePickerDialog
        open={templateDialogOpen}
        onClose={() => setTemplateDialogOpen(false)}
        onGenerate={generateEmailWithTemplate}
        orderId={orderId}
      />

      <Backdrop
        open={isExtracting}
        sx={{
          color: "#fff",
          zIndex: (theme) => theme.zIndex.modal + 1,
          backgroundColor: "rgba(0,0,0,0.35)",
        }}
      >
        <CircularProgress color="inherit" />
      </Backdrop>
    </>
  );
}