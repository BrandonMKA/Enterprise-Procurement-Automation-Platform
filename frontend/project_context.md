# Offline PDF Review & Correction Tool — Context Restore Prompt

## 🧩 SYSTEM OVERVIEW

This is an **offline desktop application** (Electron + React + Vite + Material UI + PDF.js) designed for reviewing and correcting structured JSON extracted from PDFs.

It behaves like **Overleaf**, but for PDF data validation.

**Purpose:**
- Load a PDF and its extracted JSON (from a separate AI pipeline).
- Display editable JSON fields on the left.
- Display a rendered PDF viewer on the right.
- Clicking a field highlights and scrolls to the corresponding region in the PDF.
- Works 100% offline — no cloud APIs or servers.
- Future support for Tesseract.js OCR fallback when text extraction fails.

---

## ⚙️ TECH STACK

| Layer | Technology |
|--------|-------------|
| Desktop shell | **Electron (contextIsolation: true)** |
| UI framework | **React + Vite + Material UI (MUI)** |
| PDF rendering | **PDF.js** (`pdfjs-dist`) |
| State management | **React Context (StoreProvider)** |
| IPC / file I/O | Electron preload bridge (`window.api`) |
| Search | PDF.js text index + fuzzy text matching (custom `fuzzy.js`) |
| Packaging | Works for Windows (`electron-builder`) |

---

## ✅ CURRENT FUNCTIONAL FEATURES

### 1. File loading
- **Open PDF** → loads into PDF.js viewer.
- **Open JSON** → parsed and displayed in editable fields.

### 2. UI Layout
- **SplitPane** layout:
  - Left: editable JSON fields.
  - Right: scrollable PDF viewer (with highlights).

### 3. Navigation
- Each field (and each line item) has:
  - 🔍 **Jump** — scroll to best match.
  - ⬆️ **Prev** — find previous occurrence.
  - ⬇️ **Next** — find next occurrence.
- Matches are fuzzy but ranked by score.
- Highlights appear semi-transparent and fade after ~1.6s.

### 4. Highlight rendering
- Bounding boxes converted via `viewport.convertToViewportRectangle`.
- Slight horizontal/vertical padding for better text coverage.

### 5. Error handling
- PDF render cancellations caught and silenced (PDF.js normal behavior).
- File access sandboxed through preload (`window.api`).

---

## 📂 PROJECT STRUCTURE

pdf-reviewer/
│
├── electron/
│ ├── main.js
│ └── preload.js
│
├── src/
│ ├── App.jsx
│ ├── store/
│ │ └── StoreProvider.jsx
│ ├── components/
│ │ ├── TopBar.jsx
│ │ ├── SplitPane.jsx
│ │ ├── LeftPanel.jsx
│ │ ├── RightPanel.jsx
│ │ └── PdfPage.jsx
│ └── utils/
│ ├── fuzzy.js
│ └── bbox.js
│
└── package.json



You are resuming development of the offline Electron + React + Vite PDF Review Tool described above.
All files listed in this Markdown are already working.
Please continue from this exact state.
Do not rewrite the working base unless I specifically ask to modify or optimize a component.