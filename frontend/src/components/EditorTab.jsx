import React from "react";
import { Box, Typography, Button } from "@mui/material";
import { useStore } from "../store/StoreProvider.jsx";

// Auto-resize textarea height as user types
const autoResize = (el) => {
  if (!el) return;
  el.style.height = "auto";
  el.style.height = el.scrollHeight + "px";
};

export default function EditorTab() {
  const { data, setData } = useStore();

  if (!data) {
    return (
      <Box>
        <Typography variant="body2" color="text.secondary">
          Load a JSON file to begin editing.
        </Typography>
      </Box>
    );
  }

  const entries = Object.entries(data);
  const fieldEntries = entries.filter(([_, v]) => !Array.isArray(v));
  const listEntries = entries.filter(([_, v]) => Array.isArray(v));

  const updateField = (key, value) => {
    setData((prev) => ({ ...(prev || {}), [key]: value }));
  };

  const removeField = (key) => {
    setData((prev) => {
      if (!prev) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  };

  const addField = () => {
    setData((prev) => {
      const base = prev || {};
      let idx = 1;
      let name = "New_Field";
      while (Object.prototype.hasOwnProperty.call(base, name)) {
        idx += 1;
        name = `New_Field_${idx}`;
      }
      return { ...base, [name]: "" };
    });
  };

  const addListField = () => {
    setData((prev) => {
      const base = prev || {};
      let idx = 1;
      let name = "New_List";
      while (Object.prototype.hasOwnProperty.call(base, name)) {
        idx += 1;
        name = `New_List_${idx}`;
      }
      return { ...base, [name]: [] };
    });
  };

  const renameField = (oldKey) => {
    const newName = window.prompt("Rename field", oldKey);
    if (!newName || newName === oldKey) return;

    setData((prev) => {
      if (!prev) return prev;
      if (Object.prototype.hasOwnProperty.call(prev, newName)) {
        window.alert("A field with that name already exists.");
        return prev;
      }
      const next = { ...prev };
      next[newName] = next[oldKey];
      delete next[oldKey];
      return next;
    });
  };

  const updateListItem = (listName, index, key, value) => {
    setData((prev) => {
      const base = prev || {};
      const list = Array.isArray(base[listName]) ? [...base[listName]] : [];
      const row = { ...(list[index] || {}) };
      row[key] = value;
      list[index] = row;
      return { ...base, [listName]: list };
    });
  };

  const updateSimpleListItem = (listName, index, value) => {
    setData((prev) => {
      const base = prev || {};
      const list = Array.isArray(base[listName]) ? [...base[listName]] : [];
      list[index] = value;
      return { ...base, [listName]: list };
    });
  };

  const removeListItem = (listName, index) => {
    setData((prev) => {
      const base = prev || {};
      const list = Array.isArray(base[listName]) ? [...base[listName]] : [];
      if (index < 0 || index >= list.length) return base;
      list.splice(index, 1);
      return { ...base, [listName]: list };
    });
  };

  const addListItem = (listName) => {
    setData((prev) => {
      const base = prev || {};
      const list = Array.isArray(base[listName]) ? [...base[listName]] : [];
      if (list.length === 0) {
        list.push("");
      } else if (typeof list[0] === "object" && list[0] !== null) {
        const first = list[0];
        const row = {};
        Object.keys(first).forEach((k) => {
          row[k] = "";
        });
        list.push(row);
      } else {
        list.push("");
      }
      return { ...base, [listName]: list };
    });
  };

  const renderFieldValueInput = (key, value) => {
    const text = value == null ? "" : String(value);
    const useTextArea = text.length > 60 || text.includes("\n");

    if (useTextArea) {
      return (
        <textarea
          className="json-textarea"
          value={text}
          onChange={(e) => {
            updateField(key, e.target.value);
            autoResize(e.target);
          }}
          ref={(el) => el && autoResize(el)}
        />
      );
    }

    return (
      <input
        className="json-input"
        type="text"
        value={text}
        onChange={(e) => updateField(key, e.target.value)}
      />
    );
  };

  return (
    <Box>
      {/* Fields section */}
      <Typography className="section-title">Fields</Typography>

      {fieldEntries.map(([key, value]) => (
        <Box className="form-row" key={key}>
          <div className="form-label">{key}</div>
          <div className="form-value">{renderFieldValueInput(key, value)}</div>
          <div className="form-actions">
            <button
              className="action-button"
              type="button"
              onClick={() => renameField(key)}
            >
              Rename
            </button>
            <button
              className="action-button danger"
              type="button"
              onClick={() => removeField(key)}
            >
              Remove
            </button>
          </div>
        </Box>
      ))}

      <Box sx={{ display: "flex", gap: 1, mt: 1, mb: 2 }}>
        <Button variant="contained" size="small" onClick={addField}>
          + Add Field
        </Button>
        <Button variant="outlined" size="small" onClick={addListField}>
          + Add List
        </Button>
      </Box>

      {/* Lists section */}
      {listEntries.length > 0 && (
        <Typography className="section-title">Lists</Typography>
      )}

      {listEntries.map(([name, list]) => {
        const isObjectList =
          list.length > 0 &&
          typeof list[0] === "object" &&
          list[0] !== null &&
          !Array.isArray(list[0]);
        const isSimpleList = !isObjectList;

        return (
          <Box key={name} sx={{ mb: 3 }}>
            <Box className="list-header">
              <span className="list-title">{name}</span>
              <div className="form-actions">
                <button
                  className="action-button"
                  type="button"
                  onClick={() => renameField(name)}
                >
                  Rename
                </button>
                <button
                  className="action-button danger"
                  type="button"
                  onClick={() => removeField(name)}
                >
                  Remove
                </button>
              </div>
            </Box>

            {list.length === 0 && (
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ mb: 1 }}
              >
                (empty list)
              </Typography>
            )}

            {isObjectList ? (
              <table className="list-table">
                <thead>
                  <tr>
                    {Object.keys(list[0]).map((col) => (
                      <th key={col}>{col}</th>
                    ))}
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {list.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {Object.entries(row).map(([col, val]) => (
                        <td key={col}>
                          <input
                            className="json-input"
                            type="text"
                            value={val == null ? "" : String(val)}
                            onChange={(e) =>
                              updateListItem(name, rowIndex, col, e.target.value)
                            }
                          />
                        </td>
                      ))}
                      <td className="list-row-actions">
                        <button
                          className="action-button danger"
                          type="button"
                          onClick={() => removeListItem(name, rowIndex)}
                        >
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <Box>
                {list.map((val, idx) => (
                  <Box className="form-row" key={idx}>
                    <div className="form-label">Item {idx + 1}</div>
                    <div className="form-value">
                      <input
                        className="json-input"
                        type="text"
                        value={val == null ? "" : String(val)}
                        onChange={(e) =>
                          updateSimpleListItem(name, idx, e.target.value)
                        }
                      />
                    </div>
                    <div className="form-actions">
                      <button
                        className="action-button danger"
                        type="button"
                        onClick={() => removeListItem(name, idx)}
                      >
                        Remove
                      </button>
                    </div>
                  </Box>
                ))}
              </Box>
            )}

            <Button
              variant="text"
              size="small"
              onClick={() => addListItem(name)}
              sx={{ mt: 1 }}
            >
              + Add {name} Item
            </Button>
          </Box>
        );
      })}
    </Box>
  );
}
