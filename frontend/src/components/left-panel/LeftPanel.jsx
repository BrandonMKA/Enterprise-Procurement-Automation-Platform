import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Box,
  Button,
  Chip,
  Divider,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Typography,
  Accordion,
  AccordionSummary,
  AccordionDetails,
} from "@mui/material";
import { alpha } from "@mui/material/styles";

import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import SearchRoundedIcon from "@mui/icons-material/SearchRounded";
import NavigateNextRoundedIcon from "@mui/icons-material/NavigateNextRounded";
import NavigateBeforeRoundedIcon from "@mui/icons-material/NavigateBeforeRounded";
import OpenWithRoundedIcon from "@mui/icons-material/OpenWithRounded";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import PlaylistAddRoundedIcon from "@mui/icons-material/PlaylistAddRounded";
import LabelImportantOutlinedIcon from "@mui/icons-material/LabelImportantOutlined";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import BusinessOutlinedIcon from "@mui/icons-material/BusinessOutlined";
import Inventory2OutlinedIcon from "@mui/icons-material/Inventory2Outlined";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";

import { useStore } from "../../store/StoreProvider.jsx";

import TopFieldRow from "./TopFieldRow.jsx";
import ArrayEditor from "./ArrayEditor.jsx";
import FieldGroupAccordion from "./FieldGroupAccordion.jsx";
import SectionHeader from "./SectionHeader.jsx";
import usePdfLocator from "./usePdfLocator.jsx";
import usePanelKeyboardShortcuts from "./usePanelKeyboardShortcuts.jsx";
import {
  AutoTextarea,
  fmtDateTime,
  softCardSx,
  groupFields,
  getArrayColumns,
} from "./leftPanelUtils.jsx";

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
  const [lastSavedAt, setLastSavedAt] = useState(null);
  const [justSaved, setJustSaved] = useState(false);

  const [renameKey, setRenameKey] = useState(null);
  const [renameValue, setRenameValue] = useState("");

  const [addingColumnFor, setAddingColumnFor] = useState(null);
  const [newColumnName, setNewColumnName] = useState("");

  const [renamingColumn, setRenamingColumn] = useState(null);
  const [renamingColumnName, setRenamingColumnName] = useState("");

  const {
    searchFields,
    selectedField,
    selectedFieldId,
    setSelectedFieldId,
    currentValue,
    currentMatchIndex,
    matchCount,
    locateValueDirect,
    locateJump,
    locateNext,
    locatePrev,
    resetLocator,
  } = usePdfLocator({
    data,
    textIndex,
    ensurePageIndex,
    addHighlight,
    container,
  });

  useEffect(() => {
    const handler = (e) => {
      try {
        const payload = e?.detail;
        const extracted = payload?.data ?? payload;
        if (!extracted || typeof extracted !== "object") return;

        setData(extracted);
        setLastSavedAt(new Date());
        resetLocator();
      } catch (err) {
        console.error("Failed handling te:extract:done", err);
      }
    };

    window.addEventListener("te:extract:done", handler);
    return () => window.removeEventListener("te:extract:done", handler);
  }, [setData, resetLocator]);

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

  useEffect(() => {
    if (!searchFields.length) return;
    if (!selectedFieldId || !searchFields.some((f) => f.id === selectedFieldId)) {
      setSelectedFieldId(searchFields[0].id);
    }
  }, [searchFields, selectedFieldId, setSelectedFieldId]);

  const triggerManualSave = () => {
    window.dispatchEvent(
      new CustomEvent("te:save:request", {
        detail: { source: "keyboard-shortcut" },
      })
    );
  };

  usePanelKeyboardShortcuts({
    panelRef,
    selectedField,
    locateNext,
    locatePrev,
    triggerManualSave,
  });

  const topFields = useMemo(
    () => (data ? Object.entries(data).filter(([, v]) => !Array.isArray(v)) : []),
    [data]
  );

  const arrays = useMemo(
    () => (data ? Object.entries(data).filter(([, v]) => Array.isArray(v)) : []),
    [data]
  );

  const grouped = useMemo(() => groupFields(topFields, arrays), [topFields, arrays]);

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
      if (prev[renameValue] && renameValue !== renameKey) return prev;

      const entries = Object.entries(prev).map(([k, v]) =>
        k === renameKey ? [renameValue, v] : [k, v]
      );
      return Object.fromEntries(entries);
    });

    setRenameKey(null);
    setRenameValue("");
  };

  const updateField = (key, value) => {
    setData((prev) => ({ ...(prev || {}), [key]: value }));
  };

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

  const makeArrayFieldId = (arrayName, idx, col) => `${arrayName}[${idx}].${col}`;

  const effectiveSavedAt = jsonLastSavedAt ? new Date(jsonLastSavedAt) : lastSavedAt;
  const activePreviewValue = selectedField?.value ?? currentValue ?? "";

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

  const renderTopFieldRow = (key, value) => (
    <TopFieldRow
      key={key}
      fieldKey={key}
      value={value}
      container={container}
      renameKey={renameKey}
      renameValue={renameValue}
      setRenameValue={setRenameValue}
      setRenameKey={setRenameKey}
      startRename={startRename}
      applyRename={applyRename}
      removeField={removeField}
      updateField={updateField}
      locateValueDirect={locateValueDirect}
    />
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
            <SectionHeader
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
            <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1}>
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
          <SectionHeader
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
                  onChange={(e) => setSelectedFieldId(e.target.value)}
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
              <Button variant="contained" size="small" startIcon={<AddRoundedIcon />} onClick={addField}>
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
            <FieldGroupAccordion
              title="Quote Details"
              subtitle="Core quote metadata such as PO, quote number, date, site, and cost."
              icon={<LabelImportantOutlinedIcon sx={{ fontSize: 18 }} />}
              rows={grouped.meta}
              renderRow={renderTopFieldRow}
            />

            <FieldGroupAccordion
              title="Parties"
              subtitle="Customer, vendor, supplier, buyer, or requester details."
              icon={<BusinessOutlinedIcon sx={{ fontSize: 18 }} />}
              rows={grouped.parties}
              renderRow={renderTopFieldRow}
            />

            <FieldGroupAccordion
              title="Shipping"
              subtitle="Addresses, delivery, shipping, and billing information."
              icon={<LocalShippingOutlinedIcon sx={{ fontSize: 18 }} />}
              rows={grouped.shipping}
              renderRow={renderTopFieldRow}
            />

            <FieldGroupAccordion
              title="Shipping Terms"
              subtitle="Freight terms, Incoterms, and related commercial fields."
              icon={<LocalShippingOutlinedIcon sx={{ fontSize: 18 }} />}
              rows={grouped.shippingTerms}
              renderRow={renderTopFieldRow}
            />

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
                <SectionHeader
                  icon={<Inventory2OutlinedIcon sx={{ fontSize: 18 }} />}
                  title="Line Items"
                  subtitle="Review extracted rows, values, and column structure."
                />
              </AccordionSummary>

              <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
                {grouped.lineItemArrays.length ? (
                  grouped.lineItemArrays.map(([name, arr]) => (
                    <ArrayEditor
                      key={name}
                      name={name}
                      arr={arr}
                      container={container}
                      renameKey={renameKey}
                      renameValue={renameValue}
                      setRenameValue={setRenameValue}
                      setRenameKey={setRenameKey}
                      startRename={startRename}
                      applyRename={applyRename}
                      removeField={removeField}
                      addingColumnFor={addingColumnFor}
                      setAddingColumnFor={setAddingColumnFor}
                      newColumnName={newColumnName}
                      setNewColumnName={setNewColumnName}
                      performAddColumn={performAddColumn}
                      renamingColumn={renamingColumn}
                      setRenamingColumn={setRenamingColumn}
                      renamingColumnName={renamingColumnName}
                      setRenamingColumnName={setRenamingColumnName}
                      performRenameColumn={performRenameColumn}
                      deleteArrayColumn={deleteArrayColumn}
                      updateArrayItem={updateArrayItem}
                      removeArrayItem={removeArrayItem}
                      addArrayItem={addArrayItem}
                      makeArrayFieldId={makeArrayFieldId}
                      locateValueDirect={locateValueDirect}
                    />
                  ))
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
                  <SectionHeader
                    icon={<InfoOutlinedIcon sx={{ fontSize: 18 }} />}
                    title="Additional Fields"
                    subtitle="Everything not grouped into the main sections."
                  />
                </AccordionSummary>

                <AccordionDetails sx={{ px: 1.5, pb: 1.5, pt: 0 }}>
                  {grouped.other?.map(([k, v]) => renderTopFieldRow(k, v))}

                  {grouped.otherArrays?.map(([name, arr]) => (
                    <ArrayEditor
                      key={name}
                      name={name}
                      arr={arr}
                      container={container}
                      renameKey={renameKey}
                      renameValue={renameValue}
                      setRenameValue={setRenameValue}
                      setRenameKey={setRenameKey}
                      startRename={startRename}
                      applyRename={applyRename}
                      removeField={removeField}
                      addingColumnFor={addingColumnFor}
                      setAddingColumnFor={setAddingColumnFor}
                      newColumnName={newColumnName}
                      setNewColumnName={setNewColumnName}
                      performAddColumn={performAddColumn}
                      renamingColumn={renamingColumn}
                      setRenamingColumn={setRenamingColumn}
                      renamingColumnName={renamingColumnName}
                      setRenamingColumnName={setRenamingColumnName}
                      performRenameColumn={performRenameColumn}
                      deleteArrayColumn={deleteArrayColumn}
                      updateArrayItem={updateArrayItem}
                      removeArrayItem={removeArrayItem}
                      addArrayItem={addArrayItem}
                      makeArrayFieldId={makeArrayFieldId}
                      locateValueDirect={locateValueDirect}
                    />
                  ))}
                </AccordionDetails>
              </Accordion>
            ) : null}
          </>
        )}
      </Box>
    </Box>
  );
}