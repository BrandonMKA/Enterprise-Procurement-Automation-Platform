import React, { useState, useEffect, useMemo, useRef } from "react";
import {
  Box,
  Typography,
  Button,
  TextField,
  Stack,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Divider,
  Chip,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Tooltip,
  IconButton,
  Paper,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import NavigateNextRoundedIcon from "@mui/icons-material/NavigateNextRounded";
import NavigateBeforeRoundedIcon from "@mui/icons-material/NavigateBeforeRounded";
import OpenWithRoundedIcon from "@mui/icons-material/OpenWithRounded";
import MyLocationRoundedIcon from "@mui/icons-material/MyLocationRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import ViewColumnRoundedIcon from "@mui/icons-material/ViewColumnRounded";
import PlaylistAddRoundedIcon from "@mui/icons-material/PlaylistAddRounded";
import LabelImportantOutlinedIcon from "@mui/icons-material/LabelImportantOutlined";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import BusinessOutlinedIcon from "@mui/icons-material/BusinessOutlined";
import Inventory2OutlinedIcon from "@mui/icons-material/Inventory2Outlined";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";
import { alpha } from "@mui/material/styles";
import { useStore } from "../store/StoreProvider.jsx";
import { findAllSpans } from "../utils/fuzzy.js";

/* Natural auto-resize for all multiline text fields */
const autoResize = (el) => {
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${el.scrollHeight}px`;
};

const fmtDateTime = (d) => {
  if (!d) return "—";
  const dt = d instanceof Date ? d : new Date(d);
  if (Number.isNaN(dt.getTime())) return "—";
  return new Intl.DateTimeFormat("en-US", {
    month: "2-digit",
    day: "2-digit",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).format(dt);
};

const lower = (s) => String(s || "").toLowerCase();

const sectionHeaderSx = {
  fontWeight: 700,
  fontSize: "0.98rem",
};

const softCardSx = {
  borderRadius: 3,
  border: "1px solid",
  borderColor: "divider",
  backgroundColor: "#fff",
};

function SectionTitle({ icon, title, subtitle }) {
  return (
    <Stack direction="row" spacing={1.25} alignItems="center" sx={{ mb: subtitle ? 0.5 : 1 }}>
      <Box
        sx={{
          width: 30,
          height: 30,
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
        <Typography sx={sectionHeaderSx}>{title}</Typography>
        {subtitle ? (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        ) : null}
      </Box>
    </Stack>
  );
}

function AutoTextarea({
  value,
  onChange,
  placeholder = "",
  readOnly = false,
  minRows = 1,
  ...props
}) {
  return (
    <textarea
      value={value ?? ""}
      onChange={(e) => {
        onChange?.(e);
        autoResize(e.target);
      }}
      ref={(el) => {
        if (el) {
          autoResize(el);
          const lineHeight = 20;
          el.style.minHeight = `${Math.max(minRows, 1) * lineHeight + 12}px`;
        }
      }}
      readOnly={readOnly}
      placeholder={placeholder}
      style={{
        width: "100%",
        fontSize: 14,
        fontFamily: "inherit",
        padding: "9px 11px",
        borderRadius: 10,
        border: "1px solid #d0d7de",
        resize: "none",
        overflow: "hidden",
        background: readOnly ? "#fafafa" : "#fff",
        color: "#111827",
        lineHeight: 1.45,
        boxSizing: "border-box",
      }}
      {...props}
    />
  );
}

export default function LeftPanel({ rightRef }) {
  const {
    data,
    setData,
    textIndex,
    ensurePageIndex,
    addHighlight,
    orderId,
    jsonAutosaveStatus,
    jsonAutosaveError,
    jsonLastSavedAt,
  } = useStore();

  const panelRef = useRef(null);

  const [container, setContainer] = useState(null);
  const [selectedFieldId, setSelectedFieldId] = useState("");
  const [currentValue, setCurrentValue] = useState("");
  const [currentMatchIndex, setCurrentMatchIndex] = useState(0);
  const [matchCache, setMatchCache] = useState({});

  const [lastSavedAt, setLastSavedAt] = useState(null);
  const [justSaved, setJustSaved] = useState(false);

  const [renameKey, setRenameKey] = useState(null);
  const [renameValue, setRenameValue] = useState("");

  const [addingColumnFor, setAddingColumnFor] = useState(null);
  const [newColumnName, setNewColumnName] = useState("");

  const [renamingColumn, setRenamingColumn] = useState(null);
  const [renamingColumnName, setRenamingColumnName] = useState("");

  useEffect(() => {
    const handler = (e) => {
      try {
        const payload = e?.detail;
        const extracted = payload?.data ?? payload;
        if (!extracted || typeof extracted !== "object") return;

        setData(extracted);
        setLastSavedAt(new Date());
        setMatchCache({});
        setSelectedFieldId("");
        setCurrentValue("");
        setCurrentMatchIndex(0);
      } catch (err) {
        console.error("Failed handling te:extract:done", err);
      }
    };

    window.addEventListener("te:extract:done", handler);
    return () => window.removeEventListener("te:extract:done", handler);
  }, [setData]);

  useEffect(() => {
    const handler = (e) => {
      const iso = e?.detail?.savedAt;
      const dateObj = iso ? new Date(iso) : new Date();
      setLastSavedAt(dateObj);
    };

    window.addEventListener("te:save:done", handler);
    return () => window.removeEventListener("te:save:done", handler);
  }, []);

  useEffect(() => {
    const interval = setInterval(() => {
      const c = rightRef?.current?.getContainer?.();
      if (c) {
        setContainer(c);
        clearInterval(interval);
      }
    }, 300);
    return () => clearInterval(interval);
  }, [rightRef]);

  useEffect(() => {
    if (!orderId) return;
    if (jsonAutosaveStatus !== "saved") return;

    setJustSaved(true);
    const t = setTimeout(() => setJustSaved(false), 2000);
    return () => clearTimeout(t);
  }, [orderId, jsonAutosaveStatus, jsonLastSavedAt]);

  const searchFields = useMemo(() => {
    if (!data) return [];
    const out = [];

    Object.entries(data).forEach(([key, value]) => {
      if (Array.isArray(value)) {
        value.forEach((item, idx) => {
          if (item && typeof item === "object" && !Array.isArray(item)) {
            Object.entries(item).forEach(([col, v]) => {
              if (v !== undefined && v !== null && v !== "") {
                out.push({
                  id: `${key}[${idx}].${col}`,
                  label: `${key} #${idx + 1} – ${col}`,
                  value: String(v),
                });
              }
            });
          } else if (item !== undefined && item !== null && item !== "") {
            out.push({
              id: `${key}[${idx}]`,
              label: `${key} #${idx + 1}`,
              value: String(item),
            });
          }
        });
      } else if (value !== undefined && value !== null && value !== "") {
        out.push({ id: key, label: key, value: String(value) });
      }
    });

    return out;
  }, [data]);

  useEffect(() => {
    if (!searchFields.length) {
      setSelectedFieldId("");
      setCurrentValue("");
      return;
    }
    if (!selectedFieldId || !searchFields.some((f) => f.id === selectedFieldId)) {
      setSelectedFieldId(searchFields[0].id);
      setCurrentValue(searchFields[0].value);
      setCurrentMatchIndex(0);
    }
  }, [searchFields, selectedFieldId]);

  const selectedField = searchFields.find((f) => f.id === selectedFieldId) || null;

  const canvasEls = () => container?.querySelectorAll(".pdf-page canvas") || [];

  const absoluteY = (pageIndex, rectY) => {
    if (!container) return 0;
    const canvases = canvasEls();
    const canvasEl = canvases[pageIndex];
    if (!canvasEl) return 0;

    const contRect = container.getBoundingClientRect();
    const canvasRect = canvasEl.getBoundingClientRect();
    const canvasTop = canvasRect.top - contRect.top + container.scrollTop;

    return canvasTop + rectY;
  };

  const computeAllMatches = async (text) => {
    if (!textIndex || !text) return [];
    const scale = 1.5;
    const results = [];

    for (let p = 0; p < textIndex.pageCount; p++) {
      const pageRec = await ensurePageIndex(p, scale);
      if (!pageRec) continue;
      const spans = findAllSpans(pageRec.items, text);
      for (const s of spans) {
        results.push({ pageIndex: p, rectPx: s.rect, score: s.score });
      }
    }

    results.sort((a, b) => b.score - a.score);
    return results;
  };

  const scrollToMatch = (m) => {
    if (!container || !m) return;
    addHighlight(m.pageIndex, m.rectPx);
    const yAbs = absoluteY(m.pageIndex, m.rectPx[1]);
    container.scrollTo({ top: Math.max(0, yAbs - 80), behavior: "smooth" });
  };

  const ensureMatchesForValue = async (valueStr) => {
    if (!valueStr) return [];
    if (matchCache[valueStr]) return matchCache[valueStr];

    const matches = await computeAllMatches(valueStr);
    setMatchCache((prev) => ({ ...prev, [valueStr]: matches }));
    return matches;
  };

  const locateValueDirect = async ({ id, label, value }) => {
    if (!container) return;
    if (value === undefined || value === null) return;

    const valueStr = String(value).trim();
    if (!valueStr) return;

    const resolvedId = id || label || "";
    if (resolvedId) {
      setSelectedFieldId(resolvedId);
    }

    const matches = await ensureMatchesForValue(valueStr);
    if (!matches.length) return;

    let nextIndex = 0;
    if (currentValue === valueStr) {
      nextIndex = (currentMatchIndex + 1) % matches.length;
    }

    setCurrentValue(valueStr);
    setCurrentMatchIndex(nextIndex);
    scrollToMatch(matches[nextIndex]);
  };

  const locateJump = async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    setCurrentValue(value);
    setCurrentMatchIndex(0);
    scrollToMatch(matches[0]);
  };

  const locateNext = async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    let idx = currentValue === value ? currentMatchIndex : 0;
    idx = (idx + 1) % matches.length;
    setCurrentValue(value);
    setCurrentMatchIndex(idx);
    scrollToMatch(matches[idx]);
  };

  const locatePrev = async () => {
    if (!selectedField) return;
    const value = String(selectedField.value ?? "").trim();
    if (!value) return;

    const matches = await ensureMatchesForValue(value);
    if (!matches.length) return;

    let idx = currentValue === value ? currentMatchIndex : 0;
    idx = (idx - 1 + matches.length) % matches.length;
    setCurrentValue(value);
    setCurrentMatchIndex(idx);
    scrollToMatch(matches[idx]);
  };

  const makeArrayFieldId = (arrayName, idx, col) => `${arrayName}[${idx}].${col}`;

  const getAllFocusableFields = () => {
    if (!panelRef.current) return [];
    return Array.from(panelRef.current.querySelectorAll("textarea[data-field-id]"));
  };

  const focusNextField = () => {
    const fields = getAllFocusableFields();
    const active = document.activeElement;
    const index = fields.findIndex((el) => el === active);

    if (index >= 0 && index < fields.length - 1) {
      fields[index + 1].focus();
      return;
    }

    if (index === -1 && fields.length) {
      fields[0].focus();
    }
  };

  const focusPrevField = () => {
    const fields = getAllFocusableFields();
    const active = document.activeElement;
    const index = fields.findIndex((el) => el === active);

    if (index > 0) {
      fields[index - 1].focus();
      return;
    }

    if (index === -1 && fields.length) {
      fields[fields.length - 1].focus();
    }
  };

  const blurActiveField = () => {
    const active = document.activeElement;
    if (active && panelRef.current?.contains(active)) {
      active.blur();
    }
  };

  const triggerManualSave = () => {
    window.dispatchEvent(
      new CustomEvent("te:save:request", {
        detail: { source: "keyboard-shortcut" },
      })
    );
  };

  useEffect(() => {
    const handleKeyDown = (e) => {
      const active = document.activeElement;
      const isTextInput =
        active &&
        (active.tagName === "INPUT" || active.tagName === "TEXTAREA" || active.isContentEditable);

      const isInsidePanel = active ? panelRef.current?.contains(active) : false;

      if ((e.metaKey || e.ctrlKey) && lower(e.key) === "s") {
        e.preventDefault();
        triggerManualSave();
        return;
      }

      if (e.key === "Escape") {
        if (isInsidePanel) {
          e.preventDefault();
          blurActiveField();
        }
        return;
      }

      if (e.key === "Tab") {
        if (!isInsidePanel) return;
        e.preventDefault();
        if (e.shiftKey) {
          focusPrevField();
        } else {
          focusNextField();
        }
        return;
      }

      if (e.key === "Enter") {
        if (isTextInput) return;
        if (!selectedField?.value) return;

        e.preventDefault();
        if (e.shiftKey) {
          locatePrev();
        } else {
          locateNext();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [selectedField, currentValue, currentMatchIndex, matchCache, container]);

  const topFields = useMemo(
    () => (data ? Object.entries(data).filter(([, v]) => !Array.isArray(v)) : []),
    [data]
  );

  const arrays = useMemo(
    () => (data ? Object.entries(data).filter(([, v]) => Array.isArray(v)) : []),
    [data]
  );

  const startRename = (key) => {
    setRenameKey(key);
    setRenameValue(key);
  };

  const applyRename = () => {
    if (!renameKey || !renameValue.trim()) {
      setRenameKey(null);
      return;
    }

    setData((prev) => {
      if (!prev) return prev;
      if (prev[renameValue] && renameValue !== renameKey) {
        return prev;
      }
      const entries = Object.entries(prev).map(([k, v]) =>
        k === renameKey ? [renameValue, v] : [k, v]
      );
      return Object.fromEntries(entries);
    });

    setRenameKey(null);
    setRenameValue("");
  };

  const updateField = (key, value) =>
    setData((prev) => ({ ...(prev || {}), [key]: value }));

  const removeField = (key) => {
    setData((prev) => {
      if (!prev) return prev;
      const { [key]: _, ...rest } = prev;
      return rest;
    });
  };

  const addField = () => {
    setData((prev) => {
      const base = prev || {};
      let name = "New_Field";
      let i = 1;
      while (base[name]) name = `New_Field_${i++}`;
      return { ...base, [name]: "" };
    });
  };

  const addListField = () => {
    setData((prev) => {
      const base = prev || {};
      let name = "New_List";
      let i = 1;
      while (base[name]) name = `New_List_${i++}`;
      return { ...base, [name]: [] };
    });
  };

  const updateArrayItem = (arrayName, idx, key, value) => {
    setData((prev) => {
      const arr = [...prev[arrayName]];
      const old = arr[idx];

      let row;
      if (!old || typeof old !== "object" || Array.isArray(old)) {
        row = { Value: String(old ?? "") };
      } else {
        row = { ...old };
      }
      row[key] = value;

      arr[idx] = row;
      return { ...prev, [arrayName]: arr };
    });
  };

  const removeArrayItem = (arrayName, idx) => {
    setData((prev) => {
      const arr = [...prev[arrayName]];
      arr.splice(idx, 1);
      return { ...prev, [arrayName]: arr };
    });
  };

  const addArrayItem = (arrayName) => {
    setData((prev) => {
      const arr = [...prev[arrayName]];

      if (arr.length === 0) {
        return { ...prev, [arrayName]: [{ New_Column: "" }] };
      }

      const first = arr[0];
      if (!first || typeof first !== "object" || Array.isArray(first)) {
        const converted = arr.map((v) => ({ Value: String(v ?? "") }));
        converted.push({ Value: "" });
        return { ...prev, [arrayName]: converted };
      }

      const newRow = {};
      Object.keys(first).forEach((k) => {
        newRow[k] = "";
      });
      arr.push(newRow);

      return { ...prev, [arrayName]: arr };
    });
  };

  const getArrayColumns = (arr) => {
    if (!arr || arr.length === 0) return [];
    const cols = new Set();

    arr.forEach((row) => {
      if (row && typeof row === "object" && !Array.isArray(row)) {
        Object.keys(row).forEach((k) => cols.add(k));
      }
    });

    if (cols.size === 0) return ["Value"];
    return Array.from(cols);
  };

  const performAddColumn = (arrayName, newCol) => {
    setData((prev) => {
      const arr = [...prev[arrayName]];
      const cols = getArrayColumns(arr);

      const updated = arr.map((row) => {
        if (!row || typeof row !== "object" || Array.isArray(row)) {
          const obj = {};
          cols.forEach((k) => {
            obj[k] = k === "Value" ? String(row ?? "") : "";
          });
          obj[newCol] = "";
          return obj;
        }
        return { ...row, [newCol]: "" };
      });

      return { ...prev, [arrayName]: updated };
    });
  };

  const performRenameColumn = (arrayName, oldKey, newKey) => {
    setData((prev) => {
      const arr = [...prev[arrayName]];

      const updated = arr.map((row) => {
        if (!row || typeof row !== "object" || Array.isArray(row)) return row;
        const copy = { ...row };
        copy[newKey] = copy[oldKey];
        delete copy[oldKey];
        return copy;
      });

      return { ...prev, [arrayName]: updated };
    });
  };

  const deleteArrayColumn = (arrayName, colKey) => {
    if (!window.confirm(`Delete column "${colKey}" from all rows?`)) return;
    setData((prev) => {
      const arr = [...prev[arrayName]];
      const updated = arr.map((row) => {
        if (!row || typeof row !== "object" || Array.isArray(row)) return row;
        const copy = { ...row };
        delete copy[colKey];
        return copy;
      });
      return { ...prev, [arrayName]: updated };
    });
  };

  const grouped = useMemo(() => {
    const meta = [];
    const parties = [];
    const shipping = [];
    const shippingTerms = [];
    const other = [];

    for (const [k, v] of topFields) {
      const kk = lower(k);

      if (
        kk.includes("buyer") ||
        kk.includes("seller") ||
        kk.includes("vendor") ||
        kk.includes("supplier") ||
        kk.includes("requester") ||
        kk.includes("customer")
      ) {
        parties.push([k, v]);
      } else if (
        kk.includes("ship") ||
        kk.includes("bill") ||
        kk.includes("address") ||
        kk.includes("deliver")
      ) {
        shipping.push([k, v]);
      } else if (
        kk.includes("incoterm") ||
        kk.includes("terms") ||
        kk.includes("fob") ||
        kk.includes("freight")
      ) {
        shippingTerms.push([k, v]);
      } else if (
        kk.includes("po") ||
        kk.includes("quote") ||
        kk.includes("date") ||
        kk.includes("currency") ||
        kk.includes("project") ||
        kk.includes("bu") ||
        kk.includes("site") ||
        kk.includes("cost")
      ) {
        meta.push([k, v]);
      } else {
        other.push([k, v]);
      }
    }

    const lineItemArrays = arrays.filter(([name]) => {
      const n = lower(name);
      return n.includes("line") || n.includes("item") || n.includes("parts") || n.includes("lines");
    });

    const lineItemNames = new Set(lineItemArrays.map(([n]) => n));
    const otherArrays = arrays.filter(([name]) => !lineItemNames.has(name));

    return {
      meta,
      parties,
      shipping,
      shippingTerms,
      lineItemArrays,
      other,
      otherArrays,
    };
  }, [topFields, arrays]);

  const effectiveSavedAt = jsonLastSavedAt ? new Date(jsonLastSavedAt) : lastSavedAt;

  const activePreviewValue = selectedField?.value ?? currentValue ?? "";
  const matchCount = activePreviewValue ? matchCache[activePreviewValue]?.length || 0 : 0;

  const statusMeta = useMemo(() => {
    if (!orderId) {
      return {
        icon: <DescriptionOutlinedIcon sx={{ fontSize: 18 }} />,
        label: "Ready",
        color: "default",
      };
    }

    if (jsonAutosaveStatus === "saving") {
      return {
        icon: <InfoOutlinedIcon sx={{ fontSize: 18 }} />,
        label: "Saving…",
        color: "info",
      };
    }

    if (jsonAutosaveStatus === "saved") {
      return {
        icon: <CheckCircleIcon sx={{ fontSize: 18 }} />,
        label: justSaved ? "Saved just now" : "Saved",
        color: "success",
      };
    }

    if (jsonAutosaveStatus === "error") {
      return {
        icon: <ErrorOutlineIcon sx={{ fontSize: 18 }} />,
        label: "Save error",
        color: "error",
      };
    }

    return {
      icon: <DescriptionOutlinedIcon sx={{ fontSize: 18 }} />,
      label: "Ready",
      color: "default",
    };
  }, [orderId, jsonAutosaveStatus, justSaved]);

  const renderTopFieldRow = (key, value) => {
    const valueString = key === "Incoterms" ? value?.Code ?? value?.code ?? "" : value ?? "";
    const isMissing = valueString === "";
    const canLocate = !!container && !!String(valueString ?? "").trim();

    return (
      <Box
        key={key}
        onClick={() =>
          canLocate &&
          locateValueDirect({
            id: key,
            label: key,
            value: valueString,
          })
        }
        sx={{
          p: 1.25,
          borderRadius: 2.5,
          border: "1px solid",
          borderColor: isMissing ? alpha("#ed6c02", 0.28) : "divider",
          backgroundColor: isMissing ? alpha("#ed6c02", 0.04) : "#fff",
          mb: 1.25,
          cursor: canLocate ? "pointer" : "default",
          transition: "all 0.15s ease",
          "&:hover": canLocate
            ? {
                borderColor: "primary.main",
                boxShadow: "0 0 0 2px rgba(25,118,210,0.08)",
                backgroundColor: "rgba(25,118,210,0.02)",
              }
            : {},
        }}
      >
        {renameKey === key ? (
          <Stack spacing={1.25}>
            <Typography variant="body2" sx={{ fontWeight: 700 }}>
              Rename field
            </Typography>

            <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
              <TextField
                size="small"
                value={renameValue}
                onClick={(e) => e.stopPropagation()}
                onMouseDown={(e) => e.stopPropagation()}
                onChange={(e) => setRenameValue(e.target.value)}
                fullWidth
              />
              <Button
                variant="contained"
                size="small"
                onClick={(e) => {
                  e.stopPropagation();
                  applyRename();
                }}
              >
                Save
              </Button>
              <Button
                size="small"
                onClick={(e) => {
                  e.stopPropagation();
                  setRenameKey(null);
                }}
              >
                Cancel
              </Button>
            </Stack>
          </Stack>
        ) : (
          <Stack spacing={1}>
            <Stack
              direction="row"
              alignItems="center"
              justifyContent="space-between"
              spacing={1}
            >
              <Stack direction="row" spacing={1} alignItems="center" sx={{ minWidth: 0 }}>
                <Typography
                  variant="body2"
                  sx={{
                    fontWeight: 700,
                    color: canLocate ? "primary.main" : "text.primary",
                    wordBreak: "break-word",
                  }}
                >
                  {key}
                </Typography>

                <Chip
                  size="small"
                  label={isMissing ? "Missing" : "Detected"}
                  color={isMissing ? "warning" : "default"}
                  variant={isMissing ? "filled" : "outlined"}
                  sx={{ height: 22, fontWeight: 700 }}
                />
              </Stack>

              <Stack
                direction="row"
                spacing={0.25}
                onClick={(e) => e.stopPropagation()}
                onMouseDown={(e) => e.stopPropagation()}
              >
                <Tooltip title="Locate in PDF">
                  <span>
                    <IconButton
                      size="small"
                      color="primary"
                      onClick={() =>
                        locateValueDirect({
                          id: key,
                          label: key,
                          value: valueString,
                        })
                      }
                      disabled={!canLocate}
                    >
                      <MyLocationRoundedIcon fontSize="small" />
                    </IconButton>
                  </span>
                </Tooltip>

                <Tooltip title="Rename field">
                  <IconButton size="small" onClick={() => startRename(key)}>
                    <EditRoundedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>

                <Tooltip title="Delete field">
                  <IconButton size="small" color="error" onClick={() => removeField(key)}>
                    <DeleteOutlineRoundedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              </Stack>
            </Stack>

            {canLocate ? (
              <Typography
                variant="caption"
                sx={{ color: "text.secondary", display: "block", mb: 0.25 }}
              >
                Click field to locate in PDF
              </Typography>
            ) : null}

            <AutoTextarea
              data-field-id={key}
              value={valueString}
              onClick={(e) => e.stopPropagation()}
              onMouseDown={(e) => e.stopPropagation()}
              onChange={(e) => updateField(key, e.target.value)}
              placeholder="No value detected"
              minRows={1}
            />
          </Stack>
        )}
      </Box>
    );
  };

  const renderArrayEditor = (name, arr) => {
    const cols = getArrayColumns(arr);

    return (
      <Paper
        key={name}
        elevation={0}
        sx={{
          ...softCardSx,
          p: 1.5,
          mt: 1.5,
          backgroundColor: alpha("#1976d2", 0.015),
        }}
      >
        <Stack spacing={1.25}>
          <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1}>
            {renameKey === name ? (
              <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ width: "100%" }}>
                <TextField
                  size="small"
                  label="Rename list"
                  value={renameValue}
                  onClick={(e) => e.stopPropagation()}
                  onMouseDown={(e) => e.stopPropagation()}
                  onChange={(e) => setRenameValue(e.target.value)}
                  sx={{ flex: 1 }}
                />
                <Button
                  variant="contained"
                  size="small"
                  onClick={(e) => {
                    e.stopPropagation();
                    applyRename();
                  }}
                >
                  Save
                </Button>
                <Button
                  size="small"
                  onClick={(e) => {
                    e.stopPropagation();
                    setRenameKey(null);
                  }}
                >
                  Cancel
                </Button>
              </Stack>
            ) : (
              <>
                <Stack direction="row" spacing={1} alignItems="center" sx={{ minWidth: 0 }}>
                  <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
                    {name}
                  </Typography>
                  <Chip
                    size="small"
                    label={`${arr.length} row${arr.length === 1 ? "" : "s"}`}
                    variant="outlined"
                    sx={{ height: 22, fontWeight: 700 }}
                  />
                </Stack>

                <Stack direction="row" spacing={0.25}>
                  <Tooltip title="Rename list">
                    <IconButton size="small" onClick={() => startRename(name)}>
                      <EditRoundedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                  <Tooltip title="Delete list">
                    <IconButton size="small" color="error" onClick={() => removeField(name)}>
                      <DeleteOutlineRoundedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                </Stack>
              </>
            )}
          </Stack>

          {addingColumnFor === name && (
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
              <TextField
                size="small"
                label="New column"
                value={newColumnName}
                onChange={(e) => setNewColumnName(e.target.value)}
                autoFocus
              />
              <Button
                variant="contained"
                size="small"
                onClick={() => {
                  if (!newColumnName.trim()) return;
                  performAddColumn(name, newColumnName);
                  setAddingColumnFor(null);
                  setNewColumnName("");
                }}
              >
                Save
              </Button>
              <Button
                variant="outlined"
                size="small"
                onClick={() => {
                  setAddingColumnFor(null);
                  setNewColumnName("");
                }}
              >
                Cancel
              </Button>
            </Stack>
          )}

          {arr.length === 0 ? (
            <Box
              sx={{
                p: 1.5,
                borderRadius: 2,
                border: "1px dashed",
                borderColor: "divider",
                bgcolor: "#fff",
              }}
            >
              <Typography variant="body2" color="text.secondary">
                This list is empty.
              </Typography>
            </Box>
          ) : (
            <Box
              sx={{
                width: "100%",
                overflowX: "hidden",
                border: "1px solid",
                borderColor: "divider",
                borderRadius: 2,
                backgroundColor: "#fff",
              }}
            >
              <table
                style={{
                  width: "100%",
                  borderCollapse: "collapse",
                  tableLayout: "fixed",
                }}
              >
                <thead>
                  <tr>
                    {cols.map((col) => (
                      <th
                        key={col}
                        style={{
                          textAlign: "left",
                          padding: "10px 12px",
                          borderBottom: "1px solid #e0e0e0",
                          background: "#fafafa",
                          verticalAlign: "top",
                          fontSize: 13,
                          fontWeight: 700,
                          whiteSpace: "normal",
                          wordBreak: "break-word",
                          overflowWrap: "anywhere",
                        }}
                      >
                        <Stack direction="row" spacing={0.5} alignItems="center">
                          {renamingColumn &&
                          renamingColumn.name === name &&
                          renamingColumn.oldKey === col ? (
                            <>
                              <TextField
                                size="small"
                                value={renamingColumnName}
                                onChange={(e) => setRenamingColumnName(e.target.value)}
                                autoFocus
                                sx={{ width: 140 }}
                              />
                              <Button
                                size="small"
                                onClick={() => {
                                  if (renamingColumnName.trim()) {
                                    performRenameColumn(name, col, renamingColumnName);
                                  }
                                  setRenamingColumn(null);
                                  setRenamingColumnName("");
                                }}
                              >
                                Save
                              </Button>
                              <Button
                                size="small"
                                onClick={() => {
                                  setRenamingColumn(null);
                                  setRenamingColumnName("");
                                }}
                              >
                                Cancel
                              </Button>
                            </>
                          ) : (
                            <>
                              <span>{col}</span>
                              <Tooltip title="Rename column">
                                <IconButton
                                  size="small"
                                  onClick={() => {
                                    setRenamingColumn({ name, oldKey: col });
                                    setRenamingColumnName(col);
                                  }}
                                >
                                  <EditRoundedIcon sx={{ fontSize: 16 }} />
                                </IconButton>
                              </Tooltip>
                              <Tooltip title="Delete column">
                                <IconButton
                                  size="small"
                                  color="error"
                                  onClick={() => deleteArrayColumn(name, col)}
                                >
                                  <DeleteOutlineRoundedIcon sx={{ fontSize: 16 }} />
                                </IconButton>
                              </Tooltip>
                            </>
                          )}
                        </Stack>
                      </th>
                    ))}
                    <th
                      style={{
                        width: 54,
                        borderBottom: "1px solid #e0e0e0",
                        background: "#fafafa",
                      }}
                    />
                  </tr>
                </thead>

                <tbody>
                  {arr.map((row, idx) => (
                    <tr key={idx}>
                      {cols.map((col) => {
                        const isObject = row && typeof row === "object" && !Array.isArray(row);
                        const val = isObject ? row[col] ?? "" : col === "Value" ? row ?? "" : "";
                        const canLocate = !!container && !!String(val ?? "").trim();

                        return (
                          <td
                            key={col}
                            onClick={() =>
                              canLocate &&
                              locateValueDirect({
                                id: makeArrayFieldId(name, idx, col),
                                label: `${name} #${idx + 1} – ${col}`,
                                value: val,
                              })
                            }
                            style={{
                              padding: "10px 12px",
                              borderBottom: "1px solid #f0f0f0",
                              verticalAlign: "top",
                              cursor: canLocate ? "pointer" : "default",
                              transition: "background-color 0.15s ease",
                            }}
                            onMouseEnter={(e) => {
                              if (canLocate) {
                                e.currentTarget.style.backgroundColor = "rgba(25,118,210,0.04)";
                              }
                            }}
                            onMouseLeave={(e) => {
                              e.currentTarget.style.backgroundColor = "";
                            }}
                          >
                            <Stack direction="row" spacing={0.75} alignItems="flex-start">
                              <Box sx={{ flex: 1, minWidth: 0 }}>
                                <AutoTextarea
                                  data-field-id={makeArrayFieldId(name, idx, col)}
                                  value={val}
                                  onClick={(e) => e.stopPropagation()}
                                  onMouseDown={(e) => e.stopPropagation()}
                                  onChange={(e) => updateArrayItem(name, idx, col, e.target.value)}
                                  placeholder="Enter value"
                                  minRows={1}
                                />
                              </Box>

                              <Tooltip title="Locate in PDF">
                                <span
                                  onClick={(e) => e.stopPropagation()}
                                  onMouseDown={(e) => e.stopPropagation()}
                                >
                                  <IconButton
                                    size="small"
                                    color="primary"
                                    sx={{ mt: 0.25 }}
                                    onClick={() =>
                                      locateValueDirect({
                                        id: makeArrayFieldId(name, idx, col),
                                        label: `${name} #${idx + 1} – ${col}`,
                                        value: val,
                                      })
                                    }
                                    disabled={!canLocate}
                                  >
                                    <MyLocationRoundedIcon sx={{ fontSize: 18 }} />
                                  </IconButton>
                                </span>
                              </Tooltip>
                            </Stack>
                          </td>
                        );
                      })}
                      <td
                        style={{
                          padding: "10px 8px",
                          borderBottom: "1px solid #f0f0f0",
                          verticalAlign: "top",
                          textAlign: "center",
                        }}
                      >
                        <Tooltip title="Delete row">
                          <IconButton
                            size="small"
                            color="error"
                            onClick={() => removeArrayItem(name, idx)}
                          >
                            <DeleteOutlineRoundedIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Box>
          )}

          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            <Button
              variant="outlined"
              size="small"
              startIcon={<PlaylistAddRoundedIcon />}
              onClick={() => addArrayItem(name)}
            >
              Add Row
            </Button>

            <Button
              variant="text"
              size="small"
              startIcon={<ViewColumnRoundedIcon />}
              onClick={() => {
                setAddingColumnFor(name);
                setNewColumnName("");
              }}
            >
              Add Column
            </Button>
          </Stack>
        </Stack>
      </Paper>
    );
  };

  const renderFieldGroup = (title, subtitle, icon, rows) => (
    <Accordion
      defaultExpanded
      disableGutters
      elevation={0}
      sx={{
        ...softCardSx,
        "&:before": { display: "none" },
      }}
    >
      <AccordionSummary
        expandIcon={<ExpandMoreIcon />}
        sx={{
          px: 1.5,
          minHeight: 60,
          "& .MuiAccordionSummary-content": { my: 1 },
        }}
      >
        <SectionTitle icon={icon} title={title} subtitle={subtitle} />
      </AccordionSummary>

      <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
        {rows.length ? (
          rows.map(([k, v]) => renderTopFieldRow(k, v))
        ) : (
          <Box
            sx={{
              p: 1.5,
              borderRadius: 2,
              border: "1px dashed",
              borderColor: "divider",
              bgcolor: "#fafafa",
            }}
          >
            <Typography variant="body2" color="text.secondary">
              No fields in this section.
            </Typography>
          </Box>
        )}
      </AccordionDetails>
    </Accordion>
  );

  return (
    <Box
      ref={panelRef}
      sx={{
        display: "flex",
        flexDirection: "column",
        height: "100%",
        minHeight: 0,
        minWidth: "500px",
        backgroundColor: "#fcfcfd",
      }}
    >
      <Box
        sx={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          scrollBehavior: "smooth",
          px: 2,
          pt: 2,
          pb: 6,
          display: "flex",
          flexDirection: "column",
          gap: 2,
          "&::-webkit-scrollbar": {
            width: "8px",
          },
          "&::-webkit-scrollbar-thumb": {
            backgroundColor: "#d0d7de",
            borderRadius: "999px",
          },
          "&::-webkit-scrollbar-track": {
            backgroundColor: "transparent",
          },
        }}
      >
        {!data ? (
          <Paper elevation={0} sx={{ ...softCardSx, p: 2 }}>
            <SectionTitle
              icon={<DescriptionOutlinedIcon sx={{ fontSize: 18 }} />}
              title="Waiting for extraction"
              subtitle="Run extraction from the top bar. This panel will populate when the quote data is ready."
            />
          </Paper>
        ) : (
          <Paper
            elevation={0}
            sx={{
              ...softCardSx,
              p: 1.75,
              borderColor:
                statusMeta.color === "error"
                  ? alpha("#d32f2f", 0.25)
                  : statusMeta.color === "success"
                  ? alpha("#2e7d32", 0.2)
                  : "divider",
            }}
          >
            <Stack
              direction="row"
              alignItems="center"
              justifyContent="space-between"
              spacing={1}
            >
              <Stack direction="row" spacing={1.25} alignItems="center" sx={{ minWidth: 0 }}>
                <Box
                  sx={{
                    width: 34,
                    height: 34,
                    borderRadius: 999,
                    display: "grid",
                    placeItems: "center",
                    bgcolor:
                      statusMeta.color === "success"
                        ? alpha("#2e7d32", 0.12)
                        : statusMeta.color === "error"
                        ? alpha("#d32f2f", 0.1)
                        : alpha("#1976d2", 0.08),
                    color:
                      statusMeta.color === "success"
                        ? "success.dark"
                        : statusMeta.color === "error"
                        ? "error.dark"
                        : "primary.main",
                    flexShrink: 0,
                  }}
                >
                  {statusMeta.icon}
                </Box>

                <Box sx={{ minWidth: 0 }}>
                  <Typography variant="subtitle1" sx={{ fontWeight: 800 }}>
                    Extracted Data
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    Last saved: {fmtDateTime(effectiveSavedAt)}
                  </Typography>
                  {orderId && jsonAutosaveStatus === "error" && (
                    <Typography
                      variant="body2"
                      sx={{ color: "error.main", mt: 0.25 }}
                      title={jsonAutosaveError || ""}
                    >
                      {jsonAutosaveError || "Autosave failed"}
                    </Typography>
                  )}
                </Box>
              </Stack>

              <Chip
                size="small"
                label={statusMeta.label}
                color={
                  statusMeta.color === "success"
                    ? "success"
                    : statusMeta.color === "error"
                    ? "error"
                    : statusMeta.color === "info"
                    ? "info"
                    : "default"
                }
                variant={statusMeta.color === "default" ? "outlined" : "filled"}
                sx={{ fontWeight: 700 }}
              />
            </Stack>
          </Paper>
        )}

        <Paper elevation={0} sx={{ ...softCardSx, p: 1.75 }}>
          <SectionTitle
            icon={<SearchRoundedIcon sx={{ fontSize: 18 }} />}
            title="PDF Match Status"
            subtitle="Selected field and current match position."
          />

          {!data || searchFields.length === 0 ? (
            <Box
              sx={{
                p: 1.5,
                borderRadius: 2,
                border: "1px dashed",
                borderColor: "divider",
                bgcolor: "#fafafa",
              }}
            >
              <Typography variant="body2" color="text.secondary">
                No searchable fields are available yet.
              </Typography>
            </Box>
          ) : (
            <Stack spacing={1.25}>
              <FormControl fullWidth size="small">
                <InputLabel id="locate-field-label">Field</InputLabel>
                <Select
                  labelId="locate-field-label"
                  label="Field"
                  value={selectedFieldId}
                  onChange={(e) => {
                    const id = e.target.value;
                    setSelectedFieldId(id);
                    const f = searchFields.find((x) => x.id === id);
                    setCurrentValue(f?.value ?? "");
                    setCurrentMatchIndex(0);
                  }}
                >
                  {searchFields.map((f) => (
                    <MenuItem key={f.id} value={f.id}>
                      {f.label}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>

              <Box>
                <Typography
                  variant="caption"
                  sx={{ display: "block", color: "text.secondary", mb: 0.75, fontWeight: 700 }}
                >
                  Value Preview
                </Typography>
                <AutoTextarea
                  value={activePreviewValue}
                  readOnly
                  minRows={2}
                  placeholder="No value selected"
                />
              </Box>

              <Stack direction="row" alignItems="center" justifyContent="space-between">
                <Typography variant="body2" color="text.secondary">
                  {matchCount > 0
                    ? `Match ${currentMatchIndex + 1} of ${matchCount}`
                    : "No cached matches yet"}
                </Typography>

                <Chip
                  size="small"
                  variant="outlined"
                  label={container ? "PDF Ready" : "PDF Loading"}
                  color={container ? "success" : "default"}
                  sx={{ fontWeight: 700 }}
                />
              </Stack>

              <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                <Button
                  variant="contained"
                  size="small"
                  startIcon={<OpenWithRoundedIcon />}
                  onClick={locateJump}
                  disabled={!container || !selectedField?.value}
                >
                  Jump to First Match
                </Button>

                <Button
                  variant="outlined"
                  size="small"
                  startIcon={<NavigateBeforeRoundedIcon />}
                  onClick={locatePrev}
                  disabled={!selectedField?.value}
                >
                  Previous
                </Button>

                <Button
                  variant="outlined"
                  size="small"
                  endIcon={<NavigateNextRoundedIcon />}
                  onClick={locateNext}
                  disabled={!selectedField?.value}
                >
                  Next
                </Button>
              </Stack>

              <Typography variant="caption" color="text.secondary">
                Shortcuts: Ctrl/Cmd+S save · Tab next field · Shift+Tab previous field · Enter next
                match · Shift+Enter previous match · Esc blur field
              </Typography>
            </Stack>
          )}
        </Paper>

        <Divider />

        <Stack direction="row" alignItems="center" justifyContent="space-between">
          <Typography variant="h6" sx={{ fontWeight: 800 }}>
            Fields
          </Typography>

          {data ? (
            <Stack direction="row" spacing={1}>
              <Button
                variant="contained"
                size="small"
                startIcon={<AddRoundedIcon />}
                onClick={addField}
              >
                Add Field
              </Button>
              <Button
                variant="outlined"
                size="small"
                startIcon={<PlaylistAddRoundedIcon />}
                onClick={addListField}
              >
                Add List
              </Button>
            </Stack>
          ) : null}
        </Stack>

        {!data ? (
          <Typography variant="body2" color="text.secondary">
            No JSON loaded yet.
          </Typography>
        ) : (
          <>
            {renderFieldGroup(
              "Quote Details",
              "Core quote metadata such as PO, quote number, date, site, and cost.",
              <LabelImportantOutlinedIcon sx={{ fontSize: 18 }} />,
              grouped.meta
            )}

            {renderFieldGroup(
              "Parties",
              "Customer, vendor, supplier, buyer, or requester details.",
              <BusinessOutlinedIcon sx={{ fontSize: 18 }} />,
              grouped.parties
            )}

            {renderFieldGroup(
              "Shipping",
              "Addresses, delivery, shipping, and billing information.",
              <LocalShippingOutlinedIcon sx={{ fontSize: 18 }} />,
              grouped.shipping
            )}

            {renderFieldGroup(
              "Shipping Terms",
              "Freight terms, Incoterms, and related commercial fields.",
              <LocalShippingOutlinedIcon sx={{ fontSize: 18 }} />,
              grouped.shippingTerms
            )}

            <Accordion
              defaultExpanded
              disableGutters
              elevation={0}
              sx={{
                ...softCardSx,
                "&:before": { display: "none" },
              }}
            >
              <AccordionSummary
                expandIcon={<ExpandMoreIcon />}
                sx={{
                  px: 1.5,
                  minHeight: 60,
                  "& .MuiAccordionSummary-content": { my: 1 },
                }}
              >
                <SectionTitle
                  icon={<Inventory2OutlinedIcon sx={{ fontSize: 18 }} />}
                  title="Line Items"
                  subtitle="Review extracted rows, values, and column structure."
                />
              </AccordionSummary>

              <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
                {grouped.lineItemArrays.length ? (
                  grouped.lineItemArrays.map(([name, arr]) => renderArrayEditor(name, arr))
                ) : (
                  <Box
                    sx={{
                      p: 1.5,
                      borderRadius: 2,
                      border: "1px dashed",
                      borderColor: "divider",
                      bgcolor: "#fafafa",
                    }}
                  >
                    <Typography variant="body2" color="text.secondary">
                      No line item lists were detected.
                    </Typography>
                  </Box>
                )}
              </AccordionDetails>
            </Accordion>

            {(grouped.other?.length || grouped.otherArrays?.length) ? (
              <Accordion
                disableGutters
                elevation={0}
                sx={{
                  ...softCardSx,
                  "&:before": { display: "none" },
                }}
              >
                <AccordionSummary
                  expandIcon={<ExpandMoreIcon />}
                  sx={{
                    px: 1.5,
                    minHeight: 60,
                    "& .MuiAccordionSummary-content": { my: 1 },
                  }}
                >
                  <SectionTitle
                    icon={<InfoOutlinedIcon sx={{ fontSize: 18 }} />}
                    title="Additional Fields"
                    subtitle="Everything not grouped into the main sections."
                  />
                </AccordionSummary>

                <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
                  {grouped.other?.map(([k, v]) => renderTopFieldRow(k, v))}
                  {grouped.otherArrays?.map(([name, arr]) => renderArrayEditor(name, arr))}
                </AccordionDetails>
              </Accordion>
            ) : null}
          </>
        )}
      </Box>
    </Box>
  );
}