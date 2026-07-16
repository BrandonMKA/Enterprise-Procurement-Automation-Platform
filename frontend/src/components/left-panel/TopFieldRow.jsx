import React from "react";
import {
  Box,
  Button,
  Chip,
  IconButton,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import MyLocationRoundedIcon from "@mui/icons-material/MyLocationRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import { AutoTextarea } from "./leftPanelUtils.jsx";

export default function TopFieldRow({
  fieldKey,
  value,
  container,
  renameKey,
  renameValue,
  setRenameValue,
  setRenameKey,
  startRename,
  applyRename,
  removeField,
  updateField,
  locateValueDirect,
}) {
  const valueString = fieldKey === "Incoterms" ? value?.Code ?? value?.code ?? "" : value ?? "";
  const isMissing = valueString === "";
  const canLocate = !!container && !!String(valueString ?? "").trim();

  return (
    <Box
      key={fieldKey}
      onClick={() =>
        canLocate &&
        locateValueDirect({
          id: fieldKey,
          label: fieldKey,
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
      {renameKey === fieldKey ? (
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
          <Stack direction="row" alignItems="center" justifyContent="space-between" spacing={1}>
            <Stack direction="row" spacing={1} alignItems="center" sx={{ minWidth: 0 }}>
              <Typography
                variant="body2"
                sx={{
                  fontWeight: 700,
                  color: canLocate ? "primary.main" : "text.primary",
                  wordBreak: "break-word",
                }}
              >
                {fieldKey}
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
                        id: fieldKey,
                        label: fieldKey,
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
                <IconButton size="small" onClick={() => startRename(fieldKey)}>
                  <EditRoundedIcon fontSize="small" />
                </IconButton>
              </Tooltip>

              <Tooltip title="Delete field">
                <IconButton size="small" color="error" onClick={() => removeField(fieldKey)}>
                  <DeleteOutlineRoundedIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            </Stack>
          </Stack>

          {canLocate ? (
            <Typography variant="caption" sx={{ color: "text.secondary", display: "block", mb: 0.25 }}>
              Click field to locate in PDF
            </Typography>
          ) : null}

          <AutoTextarea
            data-field-id={fieldKey}
            value={valueString}
            onClick={(e) => e.stopPropagation()}
            onMouseDown={(e) => e.stopPropagation()}
            onChange={(e) => updateField(fieldKey, e.target.value)}
            placeholder="No value detected"
            minRows={1}
          />
        </Stack>
      )}
    </Box>
  );
}