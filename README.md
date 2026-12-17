# Enterprise Procurement Automation Platform

A full-stack desktop application for extracting structured data from supplier quote PDFs using a hybrid pipeline of **OCR, rule-based parsing, and optional LLaMA refinement**.

![Illustrative procurement document-to-data workflow cover](TE_Procurement_Project_Cover.webp)

*Portfolio illustration, not an application screenshot. Developed as a University of Connecticut team project; all example values shown here are fictional.*

---

## 🚀 Overview

This application automates the extraction of structured data from supplier quote PDFs, reducing manual data entry and improving consistency.

It supports:
- Digitally generated PDFs
- Scanned PDFs (via OCR fallback)

The system combines deterministic parsing with optional AI refinement to balance **speed, accuracy, and flexibility**.

---

## ✨ Features

- 📂 Upload and view PDF quotes  
- 🔍 Hybrid extraction pipeline:
  - Digital text extraction  
  - OCR fallback (Tesseract)  
  - Rule-based heuristics  
  - Optional LLaMA refinement  
- 🧾 Structured JSON extraction:
  - Supplier & customer info  
  - Quote metadata  
  - Line items  
  - Quote-level fields for human review (cost intentionally blank on extraction)  
- ✏️ Editable extracted data  
- 💾 Order tracking & storage  
- 📊 CSV export of filtered tracking records  
- 📧 Editable email drafts from extracted data  

---

## 🏗️ Tech Stack

### Frontend
- React  
- Electron  

### Backend
- FastAPI  
- SQLAlchemy  

### Extraction Pipeline

![Repository-based architecture: desktop frontend, FastAPI, PDF extraction, validation, review, storage and export](TE_Procurement_Architecture.svg)

*Architecture overview based on the repository implementation, not a claim of production deployment.*
- PyMuPDF  
- Tesseract OCR  
- Custom heuristic parsing  
- LLaMA (via Transformers)  

### Database & Storage
- PostgreSQL (Supabase)  
- Supabase Storage  

---

## 📁 Project Structure

Below is the high-level structure of the project:

```
TEConnectivity/
├── frontend/        # Electron + React UI
├── backend/         # FastAPI backend
│   ├── api/         # Routes & services
│   ├── extractor/   # Extraction pipeline logic
│   ├── db/          # Database models & session
│   ├── utils/       # Helper utilities
│   └── *.py         # Core backend scripts
├── Sample Quotes/   # Test PDFs
├── requirements.txt
└── README.md
```

> ⚠️ Note: The exact structure may include additional modules and scripts depending on development stage (e.g., email templates, logging utilities, config files).

---

## ⚙️ Installation Guide

### 1. Prerequisites

Install:

- Python 3.10 or 3.11  
- Node.js 18+  
- Git  
- Tesseract OCR  

---

### Install Tesseract

**Mac**
```bash
brew install tesseract
```

**Windows**
- Download from: https://github.com/tesseract-ocr/tesseract  
- Add to system PATH  

---

## 🔧 Backend Setup

```bash
cd backend
```

### Create Virtual Environment

**Mac/Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows**
```bash
python -m venv .venv
.venv\Scripts\activate
```

---

### Install Dependencies

```bash
pip install -r ../requirements.txt
```

---

### Run Backend

```bash
uvicorn api.main:app --reload
```

API runs at:
```
http://127.0.0.1:8000
```

---

## 💻 Running the Full App

```bash
cd frontend
npm install
npm run dev
```

This launches:
- Vite frontend
- Electron desktop app
- Backend connection

---

## Extraction Pipeline

1. PDF classification (digital vs scanned)  
2. Text extraction (PyMuPDF / OCR)  
3. Heuristic parsing (rules + regex)  
4. Optional LLaMA refinement  
5. Validation and structured JSON output  

```mermaid
flowchart LR
    A[Supplier PDF] --> B{Digital text available?}
    B -->|Yes| C[PyMuPDF text extraction]
    B -->|No| D[Tesseract OCR]
    C --> E[Rule-based parsing]
    D --> E
    E --> F{Optional refinement?}
    F -->|Yes| G[Local LLaMA refinement]
    F -->|No| H[Validation]
    G --> H
    H --> I[Structured JSON]
    I --> J[Editable review]
    J --> K[CSV export]
    J --> L[Order tracking and storage]
```

The diagram summarizes the documented extraction and downstream review workflow; optional refinement is not required for every document.

---

## Example Output

![Illustrative fictional supplier quote and matching structured JSON](TE_Procurement_Synthetic_Extraction.webp)

This synthetic example follows the implemented extraction schema. It is not an actual supplier document, application screenshot, or recorded extraction run. Cost, requester and PO number remain blank at initial extraction for subsequent review.

```json
{
  "Quote Number": "26041401",
  "Date": "2026-04-14",
  "Supplier": "Example Industrial Supply LLC",
  "Customer": "Example Manufacturing Co.",
  "Line Items": [
    { "Item": "AX-104 Bracket", "Quantity": "10" },
    { "Item": "BX-220 Spacer", "Quantity": "5" }
  ],
  "Cost": "",
  "Requester": "",
  "PO Number": ""
}
```

---

## 📧 Email Generation

- Template-based  
- Uses extracted structured data  
- Editable before sending  

---

## 🧪 Testing

Use PDFs from:

```
Sample Quotes/
```

---

## 🐛 Troubleshooting

### Backend

**Missing uvicorn**
```bash
pip install uvicorn
```

**Tesseract not found**
- Ensure it's installed and added to PATH  

---

## 🔮 Future Improvements

- Improved table extraction  
- Better LLaMA integration  
- Multi-language OCR  
- Cloud deployment  

---

## 👤 Author

**Brandon Aulac, Michael Rentz, Ethan Carty, Kunal Bagga**  
University of Connecticut – School of Computing  

---

## 📄 License

For academic and internal use.
