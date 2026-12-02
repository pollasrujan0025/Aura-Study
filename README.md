# Aura Study (Phase 1 MVP)

> **Learn Faster. Remember Longer. Stay in Flow.**

Aura Study is an all-in-one AI student study web application built to run on a **100% permanent free tier**:
- **Backend:** Python FastAPI + `google-genai` SDK (deployable on Render free tier)
- **Frontend:** HTML5 + Tailwind CSS (CDN) + Vanilla JavaScript (deployable on Vercel / Cloudflare Pages)
- **AI Engine:** Google Gemini API free tier (`gemini-2.5-flash` primary with automatic fallback/retry)
- **Privacy & Free-Tier Rule:** Uploaded PDFs and images are processed **strictly in RAM** and discarded immediately after extraction—zero disk or database storage.

---

## Project Structure

```text
Aura Study/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── schemas.py
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── gemini_service.py
│   │       └── material_processor.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── app.js
│   ├── index.html
│   └── styles.css
├── .gitignore
└── README.md
```

---

## Local Setup & Run Commands

### 1. Configure Backend Environment
From the project root (`Aura Study/`):

```powershell
cd backend
copy .env.example .env
```

Edit `backend/.env` and set your Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey):

```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
GEMINI_FALLBACK_MODELS=gemini-2.5-flash-lite,gemini-2.0-flash
CORS_ORIGINS=*
MAX_UPLOAD_MB=10
```

### 2. Install Backend Dependencies
Create/activate a virtual environment (recommended) or install directly using `python -m pip`:

```powershell
# From Aura Study/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Start the FastAPI Server
Run from `Aura Study/backend`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify health endpoint:
- Health check: `http://127.0.0.1:8000/health` → `{"status": "ok"}`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 4. Serve the Frontend Locally
Open a second terminal in `Aura Study/frontend`:

```powershell
python -m http.server 5500
```

Then open **http://127.0.0.1:5500** in Chrome or Edge (Web Speech API mic works best in Chromium browsers).

---

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns `{"status": "ok"}` for Render keep-alive pings |
| `POST` | `/api/explain` | Accepts `multipart/form-data` (`file`, `text`, `language`) and returns structured ELI12 JSON |
| `POST` | `/api/teach-back` | Accepts JSON (`topic_context`, `student_explanation`, `language`) and returns Feynman evaluation JSON |

Supported languages: `English`, `Telugu`, `Tenglish`, `Hindi`, `Tamil`.

---

## Free-Tier Deployment Guide

1. **Backend on Render (Free Web Service):**
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Environment Variables: `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.5-flash`, `CORS_ORIGINS=https://your-frontend-domain.pages.dev`
2. **Frontend on Cloudflare Pages or Vercel:**
   - Publish/Root Directory: `frontend`
   - No build command required (`index.html`, `styles.css`, `app.js` are static).
   - After opening the deployed site, click **API URL** in the top navbar and point it to your Render URL (e.g. `https://aura-study-api.onrender.com`).
