# InterviewIQ — AI-Powered Interview Preparation Platform

InterviewIQ analyzes a candidate's resume, retrieves relevant information with Retrieval-Augmented Generation (RAG), generates personalized technical interview questions, and evaluates candidate answers.

## Features

- PDF and DOCX resume upload and extraction.
- Document chunking and cloud embedding generation.
- Hybrid semantic and lexical retrieval using FAISS, BM25 and reciprocal-rank fusion.
- Resume-grounded interview question generation with evidence quotations.
- Answer evaluation with a structured 10-point rubric.
- Detailed feedback, strengths, suggested improvements and sample answers.
- Resume question answering with retrieved source chunks.
- Browser-side interview session persistence.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19, Vite, JavaScript, CSS |
| Backend | Python 3.12, FastAPI |
| Chat model | Gemini 3.5 Flash-Lite |
| Speech transcription fallback | Gemini 3.5 Flash-Lite audio understanding |
| Speech generation fallback | Gemini 3.8 Flash-Lite TTS |
| Embeddings | gemini-embedding-001 (768 dimensions) |
| Vector store | FAISS |
| Lexical retrieval | BM25 + reciprocal-rank fusion |
| Persistent file storage | Supabase Storage |
| Frontend/backend hosting | Vercel |

## Architecture

```text
                      USERS
                        |
                        v
                 Vercel React site
                        |
                        v
                Vercel FastAPI API
                        |
          +-------------+--------------+
          |             |              |
          v             v              v
    Gemini API    Gemini Embeddings  Supabase Storage
    generation      (768-d vectors)  (resume text + FAISS)
                        |
                        v
                      FAISS
                        |
                        v
                 Hybrid retrieval
```

## Run Locally

### Prerequisites

- Python 3.12
- Node.js 20.19+ or 22.12+
- npm
- Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys)
- Supabase project and a private Storage bucket

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
$env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
$env:FRONTEND_URL="http://localhost:5173"
$env:SUPABASE_URL="https://YOUR_PROJECT_REF.supabase.co"
$env:SUPABASE_SECRET_KEY="YOUR_SUPABASE_SECRET_KEY"
$env:SUPABASE_BUCKET="interviewiq-documents"
python -m uvicorn app.main:app --reload --app-dir backend
```

The API runs at `http://localhost:8000`; its documentation is at `http://localhost:8000/docs`.

When Supabase environment variables are set, resume text and FAISS files are stored in the private Supabase Storage bucket. Without those variables, local development falls back to `backend/data`.

### Frontend

```powershell
cd frontend
npm ci
npm run dev
```

The Vite server runs at `http://localhost:5173` and proxies `/api` to the local backend.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Health check |
| POST | `/chat` | Gemini chat |
| POST | `/documents/extract` | Upload and extract a resume |
| POST | `/documents/{document_id}/index` | Generate embeddings and index the resume |
| POST | `/rag/answer` | Answer a question using RAG |
| POST | `/interviews/generate` | Generate personalized interview questions |
| POST | `/interviews/evaluate` | Evaluate a candidate answer |
| POST | `/speech/transcribe` | Transcribe a recorded answer when browser STT is unavailable |
| POST | `/speech/synthesize` | Generate interview speech audio when browser TTS is unavailable |

## Voice assistance fallback pipeline

1. The browser uses the Web Speech API for live dictation when supported.
2. If browser speech recognition is missing or unavailable, the user can record an answer with MediaRecorder and upload it to `POST /speech/transcribe`; the backend calls Gemini audio understanding without exposing the Gemini key to the browser.
3. The browser uses `speechSynthesis` to read questions and evaluation feedback aloud.
4. If browser speech synthesis is missing or errors, the frontend calls `POST /speech/synthesize`; FastAPI uses Gemini 3.8 Flash-Lite TTS and returns WAV audio.
5. If both voice paths are unavailable, the original text question, answer box, and feedback remain usable.

Voice input requires microphone permission and HTTPS (Vercel provides HTTPS). Audio recordings are sent to Gemini for transcription and are not stored by this application. Gemini free-tier data-use terms may allow submitted content to be used to improve Google products; do not use confidential resumes or sensitive spoken information in a public demo.

## Deploy on Vercel

This is a two-project deployment from the same GitHub repository and branch, `deploy/cloud-hosting`.

### 1. Create a Supabase Storage bucket

1. Create a Supabase Free project at [supabase.com](https://supabase.com/).
2. Open **Storage** and create a **private** bucket named `interviewiq-documents`.
3. Open **Project Settings → API Keys** and copy the Project URL and a server-side **Secret key** (`sb_secret_...`). Never place this key in frontend variables or commit it to Git.
4. The free plan currently includes 1 GB of file storage. Free projects may pause after one week of inactivity.

### 2. Deploy the FastAPI backend

1. In Vercel, choose **Add New → Project** and import `RAJU3519/AI-Interviewer`.
2. Select branch `deploy/cloud-hosting`.
3. Set **Root Directory** to `backend`.
4. Vercel detects the Python FastAPI entrypoint in `backend/index.py`; it uses `backend/requirements.txt`.
5. Add these Production environment variables:
   - `GEMINI_API_KEY`: the Google AI Studio key.
   - `GEMINI_MODEL`: `gemini-3.5-flash-lite`.
   - `SUPABASE_URL`: your Supabase project URL.
   - `SUPABASE_SECRET_KEY`: your Supabase `sb_secret_...` key.
   - `SUPABASE_BUCKET`: `interviewiq-documents`.
   - `FRONTEND_URL`: add the Vercel frontend origin after the frontend is deployed.
6. Deploy and copy the resulting backend `vercel.app` URL.

### 3. Deploy the React frontend

1. Create a second Vercel project and import the same repository and branch.
2. Set **Root Directory** to `frontend`.
3. Add Production environment variable `VITE_API_BASE_URL` with the backend Vercel URL, without a trailing slash.
4. Deploy and copy the frontend `vercel.app` URL.
5. Return to the backend Vercel project and set `FRONTEND_URL` to the frontend origin. Redeploy the backend.

### Important operational notes

- The backend uses the Vercel Python runtime and runs as a serverless function. Vercel's writable filesystem is temporary; this project uses `/tmp` as a cache and Supabase Storage as the persistent source for uploaded resume text and FAISS index files.
- The app currently has no user authentication. Anyone who has the public frontend link can use the app and consume your Gemini quota. Do not expose your Gemini or Supabase secret keys in the frontend.
- Add rate limiting and authentication before sharing widely. For a public demo, consider upload limits and abuse monitoring.
- Supabase Free includes 1 GB file storage and 5 GB egress. Free projects can pause after a week of inactivity, so the first storage request may fail until the project is resumed.
- Gemini Free-tier content may be used to improve Google products. Use synthetic or anonymized resumes rather than confidential personal documents.

References: [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi), [Vercel function filesystem](https://vercel.com/docs/functions/runtimes), [Supabase pricing](https://supabase.com/pricing), [Supabase secret keys](https://supabase.com/docs/guides/getting-started/api-keys).

## Privacy

Uploaded resume text and FAISS index files are stored in a private Supabase Storage bucket. The Supabase secret key remains on the backend. Interview session data in the browser is stored in local storage and is not encrypted.

## License

No license has been selected yet. Please contact the project owner for permission to reuse or distribute this project.
