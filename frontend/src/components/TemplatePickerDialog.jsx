import React, { useEffect, useMemo, useState } from "react";
import {
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  TextField,
  Typography,
  Chip,
  Paper,
} from "@mui/material";
import UploadFileRoundedIcon from "@mui/icons-material/UploadFileRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import DeleteRoundedIcon from "@mui/icons-material/DeleteRounded";

function normalizeApiBaseUrl(raw) {
  return (raw || "http://localhost:8000")
    .replace("://0.0.0.0:", "://localhost:")
    .replace("0.0.0.0", "localhost");
}

export default function TemplatePickerDialog({
  open,
  onClose,
  onGenerate,
  defaultTemplateId = "none",
  orderId,
}) {
  const rawApiBaseUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
  const apiBaseUrl = useMemo(
    () => normalizeApiBaseUrl(rawApiBaseUrl),
    [rawApiBaseUrl]
  );

  const [templates, setTemplates] = useState([]);
  const [loadingTemplates, setLoadingTemplates] = useState(false);
  const [selectedTemplateId, setSelectedTemplateId] = useState(
    String(defaultTemplateId ?? "none")
  );

  const [generating, setGenerating] = useState(false);

  const [uploadFile, setUploadFile] = useState(null);
  const [uploadName, setUploadName] = useState("");
  const [uploading, setUploading] = useState(false);

  const [localTemplatePreview, setLocalTemplatePreview] = useState(null);
  const [parsingLocalTemplate, setParsingLocalTemplate] = useState(false);

  const [err, setErr] = useState("");
  const [info, setInfo] = useState("");

  const busy =
    uploading ||
    generating ||
    loadingTemplates ||
    parsingLocalTemplate;

  const fetchTemplates = async () => {
    setLoadingTemplates(true);
    setErr("");

    try {
      const res = await fetch(`${apiBaseUrl}/api/templates`);
      const text = await res.text();
      if (!res.ok) throw new Error(text || `Failed (${res.status})`);

      const data = JSON.parse(text);
      const normalized = Array.isArray(data) ? data : (data.templates || []);

      setTemplates(normalized);
      return normalized;
    } catch (e) {
      setTemplates([]);
      setErr(e?.message || String(e));
      return [];
    } finally {
      setLoadingTemplates(false);
    }
  };

  useEffect(() => {
    if (!open) return;

    setErr("");
    setInfo("");
    setUploadFile(null);
    setUploadName("");
    setLocalTemplatePreview(null);

    const safeDefault =
      defaultTemplateId == null ? "none" : String(defaultTemplateId);
    setSelectedTemplateId(safeDefault || "none");

    fetchTemplates();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const selectedTemplate =
    selectedTemplateId === "none"
      ? null
      : templates.find((t) => String(t.id) === String(selectedTemplateId)) || null;

  const previewLocalTemplateFile = async (file) => {
    if (!file) {
      setLocalTemplatePreview(null);
      return;
    }

    if (!orderId) {
      setErr("Missing order id for local template preview.");
      setLocalTemplatePreview(null);
      return;
    }

    setParsingLocalTemplate(true);
    setErr("");
    setInfo("");
    setLocalTemplatePreview(null);

    try {
      const form = new FormData();
      form.append("file", file, file.name);
      form.append("order_id", String(orderId));

      const res = await fetch(`${apiBaseUrl}/api/template-file-preview`, {
        method: "POST",
        body: form,
      });

      const text = await res.text();
      if (!res.ok) throw new Error(text || `Template preview failed (${res.status})`);

      const out = JSON.parse(text);
      setLocalTemplatePreview(out);
      setInfo("Local template preview loaded.");
    } catch (e) {
      setLocalTemplatePreview(null);
      setErr(e?.message || String(e));
    } finally {
      setParsingLocalTemplate(false);
    }
  };

  const handlePickFile = async (e) => {
    setErr("");
    setInfo("");

    const file = e.target.files?.[0] || null;
    setUploadFile(file);

    if (!file) {
      setLocalTemplatePreview(null);
      return;
    }

    const n = (file.name || "").toLowerCase();
    if (!n.endsWith(".docx") && !n.endsWith(".doc") && !n.endsWith(".pdf")) {
      setErr("Only .docx, .doc, or .pdf is supported.");
      setLocalTemplatePreview(null);
      return;
    }

    await previewLocalTemplateFile(file);
  };

  const handleUpload = async () => {
    if (!uploadFile) {
      setErr("Pick a .docx, .doc, or .pdf first.");
      return;
    }

    const n = (uploadFile.name || "").toLowerCase();
    if (!n.endsWith(".docx") && !n.endsWith(".doc") && !n.endsWith(".pdf")) {
      setErr("Only .docx, .doc, or .pdf is supported.");
      return;
    }

    setUploading(true);
    setErr("");
    setInfo("");

    try {
      const form = new FormData();
      form.append("file", uploadFile, uploadFile.name);

      if (uploadName.trim()) form.append("name", uploadName.trim());

      const res = await fetch(`${apiBaseUrl}/api/templates/upload`, {
        method: "POST",
        body: form,
      });

      const text = await res.text();
      if (!res.ok) throw new Error(text || `Upload failed (${res.status})`);

      const out = JSON.parse(text);

      setInfo("Template uploaded.");
      setUploadFile(null);
      setUploadName("");
      setLocalTemplatePreview(null);

      const refreshed = await fetchTemplates();

      const newId = out?.id ?? out?.template_id ?? null;
      if (newId != null) {
        setSelectedTemplateId(String(newId));
      } else if (out?.name) {
        const found = refreshed.find((t) => t.name === out.name);
        if (found?.id != null) {
          setSelectedTemplateId(String(found.id));
        }
      }

      const input = document.getElementById("template-upload-input");
      if (input) input.value = "";
    } catch (e) {
      setErr(e?.message || String(e));
    } finally {
      setUploading(false);
    }
  };

  const deleteTemplate = async (id) => {
    if (selectedTemplateId === "none") return;

    const t = templates.find((x) => String(x.id) === String(id));
    const label = t?.name ? `"${t.name}"` : "this template";

    // eslint-disable-next-line no-restricted-globals
    if (!confirm(`Delete ${label}? This cannot be undone.`)) return;

    setErr("");
    setInfo("");

    try {
      const res = await fetch(`${apiBaseUrl}/api/templates/${id}`, {
        method: "DELETE",
      });

      const text = await res.text();
      if (!res.ok) throw new Error(text || `Delete failed (${res.status})`);

      await fetchTemplates();

      if (String(selectedTemplateId) === String(id)) {
        setSelectedTemplateId("none");
      }

      setInfo("Template deleted.");
    } catch (e) {
      setErr(e?.message || String(e));
    }
  };

  const handleGenerate = async () => {
    setGenerating(true);
    setErr("");
    setInfo("");

    try {
      const tid =
        selectedTemplateId === "none" || selectedTemplateId === ""
          ? null
          : Number(selectedTemplateId);

      await onGenerate?.(Number.isFinite(tid) ? tid : null);
      onClose?.();
    } catch (e) {
      setErr(e?.message || String(e));
    } finally {
      setGenerating(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={() => {
        if (busy) return;
        onClose?.();
      }}
      maxWidth="md"
      fullWidth
    >
      <DialogTitle>Email Template</DialogTitle>

      <DialogContent>
        <Stack spacing={2}>
          <Typography color="text.secondary">
            Select a saved template, or choose a local file to preview it before uploading.
          </Typography>

          <Stack direction="row" spacing={1} alignItems="center">
            <FormControl fullWidth>
              <InputLabel id="template-select-label">Saved Template</InputLabel>
              <Select
                labelId="template-select-label"
                label="Saved Template"
                value={selectedTemplateId || "none"}
                onChange={(e) => {
                  setSelectedTemplateId(String(e.target.value || "none"));
                }}
                disabled={busy}
              >
                <MenuItem value="none">(Default Template)</MenuItem>

                {templates.map((t) => (
                  <MenuItem key={t.id} value={String(t.id)}>
                    {t.name || `Template ${t.id}`}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <Button
              variant="outlined"
              startIcon={<RefreshRoundedIcon />}
              onClick={fetchTemplates}
              disabled={busy}
            >
              Refresh
            </Button>
          </Stack>

          {selectedTemplate?.description ? (
            <Typography variant="body2" color="text.secondary">
              {selectedTemplate.description}
            </Typography>
          ) : null}

          {loadingTemplates && (
            <Stack direction="row" spacing={1} alignItems="center">
              <CircularProgress size={18} />
              <Typography color="text.secondary">Loading templates…</Typography>
            </Stack>
          )}

          {selectedTemplateId !== "none" && selectedTemplate ? (
            <Box>
              <Button
                color="error"
                variant="outlined"
                startIcon={<DeleteRoundedIcon />}
                onClick={() => deleteTemplate(selectedTemplate.id)}
                disabled={busy}
              >
                Delete selected template
              </Button>
            </Box>
          ) : null}

          <Divider />

          <Typography sx={{ fontWeight: 800 }}>Local Template File Preview</Typography>

          <Box>
            <input
              id="template-upload-input"
              type="file"
              accept=".doc,.docx,.pdf"
              onChange={handlePickFile}
              disabled={busy}
            />
            <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
              {uploadFile ? `Selected: ${uploadFile.name}` : "No file selected"}
            </Typography>
          </Box>

          <TextField
            label="Template name (optional)"
            value={uploadName}
            onChange={(e) => setUploadName(e.target.value)}
            placeholder="e.g., RFQ Follow-up"
            disabled={busy}
            fullWidth
          />

          {parsingLocalTemplate && (
            <Stack direction="row" spacing={1} alignItems="center">
              <CircularProgress size={18} />
              <Typography color="text.secondary">Parsing selected file…</Typography>
            </Stack>
          )}

          {!!localTemplatePreview && (
            <>
              <Divider />
              <Typography sx={{ fontWeight: 800 }}>Preview</Typography>

              <Stack spacing={1}>
                <Typography variant="body2" color="text.secondary">
                  Template: {localTemplatePreview.template_name || "(Unknown)"}
                </Typography>

                <Box>
                  <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
                    Missing Placeholders
                  </Typography>
                  <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                    {(localTemplatePreview.missing_placeholders || []).length > 0 ? (
                      localTemplatePreview.missing_placeholders.map((p) => (
                        <Chip key={p} label={p} color="warning" variant="outlined" />
                      ))
                    ) : (
                      <Chip label="None" color="success" variant="outlined" />
                    )}
                  </Stack>
                </Box>

                <Box>
                  <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
                    Placeholders Used
                  </Typography>
                  <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                    {(localTemplatePreview.placeholders || []).length > 0 ? (
                      localTemplatePreview.placeholders.map((p) => (
                        <Chip key={p} label={p} variant="outlined" />
                      ))
                    ) : (
                      <Chip label="None detected" variant="outlined" />
                    )}
                  </Stack>
                </Box>

                <Box>
                  <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
                    Available Fields
                  </Typography>
                  <Paper variant="outlined" sx={{ p: 1.5, maxHeight: 140, overflow: "auto" }}>
                    <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap">
                      {(localTemplatePreview.available_fields || []).map((f) => (
                        <Chip key={f} label={f} size="small" />
                      ))}
                    </Stack>
                  </Paper>
                </Box>

                <TextField
                  label="Rendered Subject"
                  value={localTemplatePreview.rendered_subject || ""}
                  InputProps={{ readOnly: true }}
                  fullWidth
                />

                <TextField
                  label="Rendered Body"
                  value={localTemplatePreview.rendered_body || ""}
                  InputProps={{ readOnly: true }}
                  multiline
                  minRows={12}
                  fullWidth
                />
              </Stack>
            </>
          )}

          <Stack direction="row" spacing={1}>
            <Button
              variant="outlined"
              startIcon={<UploadFileRoundedIcon />}
              onClick={handleUpload}
              disabled={busy || !uploadFile || !localTemplatePreview}
            >
              {uploading ? <CircularProgress size={18} /> : "Upload"}
            </Button>
          </Stack>

          {!!err && (
            <Typography color="error" sx={{ whiteSpace: "pre-wrap" }}>
              {err}
            </Typography>
          )}

          {!!info && <Typography color="success.main">{info}</Typography>}
        </Stack>
      </DialogContent>

      <DialogActions>
        <Button
          onClick={() => {
            if (busy) return;
            onClose?.();
          }}
          disabled={busy}
        >
          Cancel
        </Button>

        <Button variant="contained" onClick={handleGenerate} disabled={busy}>
          {generating ? <CircularProgress size={18} /> : "Generate Email"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}