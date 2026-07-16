import React from "react";
import {
  Box,
  Button,
  Chip,
  IconButton,
  Paper,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import { alpha } from "@mui/material/styles";
import MyLocationRoundedIcon from "@mui/icons-material/MyLocationRounded";
import EditRoundedIcon from "@mui/icons-material/EditRounded";
import DeleteOutlineRoundedIcon from "@mui/icons-material/DeleteOutlineRounded";
import ViewColumnRoundedIcon from "@mui/icons-material/ViewColumnRounded";
import PlaylistAddRoundedIcon from "@mui/icons-material/PlaylistAddRounded";
import { AutoTextarea, getArrayColumns, softCardSx } from "./leftPanelUtils.jsx";

export default function ArrayEditor({
  name,
  arr,
  container,
  renameKey,
  renameValue,
  setRenameValue,
  setRenameKey,
  startRename,
  applyRename,
  removeField,
  addingColumnFor,
  setAddingColumnFor,
  newColumnName,
  setNewColumnName,
  performAddColumn,
  renamingColumn,
  setRenamingColumn,
  renamingColumnName,
  setRenamingColumnName,
  performRenameColumn,
  deleteArrayColumn,
  updateArrayItem,
  removeArrayItem,
  addArrayItem,
  makeArrayFieldId,
  locateValueDirect,
}) {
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
}