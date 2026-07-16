import React, { useEffect, useRef, useState } from "react";
import { Box, Chip, Paper, Stack, Typography, alpha } from "@mui/material";
import { useLocation } from "react-router-dom";
import TopBar from "../components/TopBar.jsx";
import SplitPane from "../components/SplitPane.jsx";
import LeftPanel from "../components/LeftPanel.jsx";
import RightPanel from "../components/RightPanel.jsx";
import BottomTerminal from "../components/BottomTerminal.jsx";
import { useStore } from "../store/StoreProvider.jsx";
import { buildOutlookWebHref } from "../utils/mailto.js";
import "pdfjs-dist/web/pdf_viewer.css";

export default function ReviewerPage() {
  const rightRef = useRef(null);
  const location = useLocation();

  const {
    emailId,
    pendingEmailDraft,
    setPendingEmailDraft,
    apiBaseUrl,
    pdfPath,
    data,
    orderId,
    trackingStage,
  } = useStore();

  const [termOpen, setTermOpen] = useState(false);
  const [termCollapsed, setTermCollapsed] = useState(false);
  const [termStatus, setTermStatus] = useState("idle");
  const [termTitle, setTermTitle] = useState("Terminal");
  const [termBuf, setTermBuf] = useState([]);

  const [termMode, setTermMode] = useState("terminal");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [emailComposeHint, setEmailComposeHint] = useState("");

  const emailAutosaveTimerRef = useRef(null);
  const emailAutosaveSeqRef = useRef(0);

  const hasPdf = !!pdfPath;
  const hasData =
    !!data && typeof data === "object" && Object.keys(data).length > 0;

  const openEmailEditor = (subject, body) => {
    setTermMode("email");
    setTermTitle("Email Editor");
    setTermStatus("done");
    setEmailSubject(subject || "");
    setEmailBody(body || "");
    setTermCollapsed(false);
    setTermOpen(true);
  };

  // Route-based draft
  useEffect(() => {
    const routeDraft = location.state?.emailDraft;
    if (!routeDraft) return;

    const subj = routeDraft?.subject || "";
    const body = routeDraft?.body || "";

    if (subj.trim() || body.trim()) {
      openEmailEditor(subj, body);
    }
  }, [location.state]);

  // Store-based draft
  useEffect(() => {
    if (!pendingEmailDraft) return;

    const subj = pendingEmailDraft?.subject || "";
    const body = pendingEmailDraft?.body || "";

    if (subj.trim() || body.trim()) {
      openEmailEditor(subj, body);
    }

    setPendingEmailDraft(null);
  }, [pendingEmailDraft, setPendingEmailDraft]);

  const handleCopyEmail = async () => {
    const combined = `Subject: ${emailSubject}\n\n${emailBody}`;
    await navigator.clipboard.writeText(combined);
  };

  const handleOpenInMailApp = async () => {
  setEmailComposeHint("");

  const subject = emailSubject ?? "";
  const body = emailBody ?? "";

  const href = buildOutlookWebHref({ subject, body });

  try {
    if (typeof window !== "undefined" && window.api?.openExternalUrl) {
      await window.api.openExternalUrl(href);
    } else {
      window.open(href, "_blank", "noopener,noreferrer");
    }
  } catch (e) {
    setEmailComposeHint(e?.message || "Could not open Outlook Web.");
  }
};

  // ✅ FIXED SAVE
  const handleSaveEmail = async () => {
    if (!emailId) {
      setTermStatus("error");
      setTermTitle("Email Editor — Missing email_id");
      setTermBuf((prev) => [...prev, `[EMAIL SAVE ERROR] Missing email_id\n`]);
      return;
    }

    try {
      setTermStatus("running");
      setTermTitle("Email Editor — Saving...");

      const res = await fetch(`${apiBaseUrl}/api/emails/${emailId}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          subject: emailSubject,
          body: emailBody,
        }),
      });

      const json = await res.json();

      if (!res.ok) {
        throw new Error(json?.detail || `Save failed (${res.status})`);
      }

      setTermStatus("done");
      setTermTitle("Email Editor — Saved");
    } catch (e) {
      setTermStatus("error");
      setTermTitle("Email Editor — Save Error");
      setTermBuf((prev) => [
        ...prev,
        `[EMAIL SAVE ERROR] ${e?.message || String(e)}\n`,
      ]);
    }
  };

  // ✅ FIXED AUTOSAVE
  useEffect(() => {
    if (!termOpen) return;
    if (termMode !== "email") return;
    if (!emailId) return;

    if (emailAutosaveTimerRef.current) {
      clearTimeout(emailAutosaveTimerRef.current);
    }

    emailAutosaveTimerRef.current = setTimeout(async () => {
      const seq = ++emailAutosaveSeqRef.current;

      try {
        setTermStatus("running");
        setTermTitle("Email Editor — Saving...");

        const res = await fetch(`${apiBaseUrl}/api/emails/${emailId}`, {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            subject: emailSubject,
            body: emailBody,
          }),
        });

        const json = await res.json();

        if (!res.ok) {
          throw new Error(json?.detail || `Autosave failed (${res.status})`);
        }

        if (seq !== emailAutosaveSeqRef.current) return;

        setTermStatus("done");
        setTermTitle("Email Editor — Saved");
      } catch (e) {
        if (seq !== emailAutosaveSeqRef.current) return;

        setTermStatus("error");
        setTermTitle("Email Editor — Autosave Error");
        setTermBuf((prev) => [
          ...prev,
          `[EMAIL AUTOSAVE ERROR] ${e?.message || String(e)}\n`,
        ]);
      }
    }, 900);

    return () => {
      if (emailAutosaveTimerRef.current) {
        clearTimeout(emailAutosaveTimerRef.current);
      }
    };
  }, [termOpen, termMode, emailId, emailSubject, emailBody, apiBaseUrl]);

  return (
    <Box
      sx={{
        height: "100vh",
        display: "flex",
        flexDirection: "column",
        bgcolor: "#f6f8fb",
      }}
    >
      <TopBar onGenerateEmail={openEmailEditor} />

      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          p: 1.5,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <Paper
          elevation={0}
          sx={{
            flex: 1,
            minHeight: 0,
            overflow: "hidden",
            borderRadius: 4,
            border: "1px solid",
            borderColor: "divider",
            bgcolor: "#fff",
            boxShadow: "0 10px 30px rgba(0,0,0,0.05)",
            display: "flex",
            flexDirection: "column",
          }}
        >
          <Box
            sx={{
              px: 2,
              py: 1.25,
              borderBottom: "1px solid",
              borderColor: alpha("#000", 0.06),
              bgcolor: "#fff",
            }}
          >
            <Stack
              direction={{ xs: "column", lg: "row" }}
              spacing={1.25}
              alignItems={{ xs: "flex-start", lg: "center" }}
              justifyContent="space-between"
            >
              <Box sx={{ minWidth: 0 }}>
                <Typography
                  variant="h6"
                  sx={{
                    fontWeight: 850,
                    letterSpacing: "-0.02em",
                  }}
                >
                  Review Workspace
                </Typography>

                <Typography variant="body2" color="text.secondary">
                  Review extracted quote data and verify it against the source PDF.
                </Typography>
              </Box>

              <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                <Chip label={hasPdf ? "PDF Loaded" : "No PDF"} size="small" />
                <Chip label={hasData ? "Data Ready" : "No Data"} size="small" />
                {orderId && <Chip label={`Order #${orderId}`} size="small" />}
                {trackingStage && (
                  <Chip label={`Stage: ${trackingStage}`} size="small" />
                )}
              </Stack>
            </Stack>
          </Box>

          <Box sx={{ flex: 1, minHeight: 0 }}>
            <SplitPane
              left={<LeftPanel rightRef={rightRef} />}
              right={<RightPanel ref={rightRef} />}
            />
          </Box>
        </Paper>
      </Box>

      <BottomTerminal
        open={termOpen}
        collapsed={termCollapsed}
        title={termTitle}
        status={termStatus}
        lines={termBuf}
        mode={termMode}
        emailSubject={emailSubject}
        emailBody={emailBody}
        onEmailSubjectChange={setEmailSubject}
        onEmailBodyChange={setEmailBody}
        onCopyEmail={handleCopyEmail}
        onSaveEmail={handleSaveEmail}
        onOpenInMailApp={handleOpenInMailApp}
        composeHint={emailComposeHint}
        onDismissComposeHint={() => setEmailComposeHint("")}
        onToggleCollapse={() => setTermCollapsed((v) => !v)}
        onClose={() => {
          if (emailAutosaveTimerRef.current) {
            clearTimeout(emailAutosaveTimerRef.current);
          }
          setTermOpen(false);
          setTermCollapsed(false);
          setTermStatus("idle");
          setTermTitle("Terminal");
          setTermMode("terminal");
          setTermBuf([]);
          setEmailComposeHint("");
        }}
      />
    </Box>
  );
}