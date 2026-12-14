# Installation Guide (Windows PowerShell)

## 1. Prerequisites

- **Python**: 3.10 or higher (`python --version`)
- **Node.js**: 18+ and npm (`node --version`, `npm --version`)
- **Optional**:
  - **Tesseract OCR 5** (only required for scanned image PDFs)
  - **Docker** (optional, for sandboxed Python code execution)

---

## 2. Step-by-Step Setup

### Step 1: Clone or Open the Project
```powershell
cd "C:\path\to\smartInterview"
```

### Step 2: Create & Activate Python Virtual Environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Step 3: Install Backend Dependencies
```powershell
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 4: Install Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

### Step 5: Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` as needed (defaults work out of the box for local development; configure `SMTP_*` if you want welcome/password-reset emails).

---

## 3. Starting the Application

### Option A: One-Click Launcher
Double-click `start.bat` (or run `.\start.bat` in PowerShell). It starts:
- `run_backend.bat` → FastAPI on `http://127.0.0.1:8000`
- `run_frontend.bat` → Vite dev server on `http://localhost:5173`
- Opens `http://localhost:5173/` in your default browser.

### Option B: Manual Terminal Startup
```powershell
# Terminal 1 (Backend)
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app --reload-include main.py

# Terminal 2 (Frontend)
cd frontend
npm run dev
```

---

## 4. Optional: Tesseract OCR (for Scanned PDFs)

```powershell
winget install --id UB-Mannheim.TesseractOCR -e
tesseract --version
tesseract --list-langs
```
Ensure `eng` is listed.

---

## 5. Troubleshooting

- **`ExecutionPolicy` blocks `Activate.ps1`**: Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `.\venv\Scripts\python.exe` directly.
- **Port 8000 or 5173 already in use**: Stop the conflicting process or pass a different `--port`.
- **HuggingFace/SentenceTransformer offline error**: Ensure `all-MiniLM-L6-v2` is cached locally on first run with internet access; subsequent runs use `local_files_only=True`.
