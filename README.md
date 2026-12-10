# InterviewIQ — AI-Powered Interview Preparation Platform

InterviewIQ is an AI-powered interview preparation platform that analyzes a candidate's resume, retrieves relevant information using Retrieval-Augmented Generation (RAG), generates personalized technical interview questions, and evaluates candidate answers.

## Features

- **Resume upload and extraction:** Upload PDF and DOCX resumes.
- **Document indexing:** Split extracted text into overlapping chunks and generate cloud embeddings.
- **Hybrid RAG retrieval:** Combine FAISS semantic similarity with BM25 lexical scoring and reciprocal-rank fusion.
- **Personalized interview generation:** Generate role- and difficulty-specific questions grounded in resume evidence.
- **AI answer evaluation:** Score technical correctness, completeness, clarity, and relevance.
- **Detailed feedback:** Return strengths, improvement suggestions, and a suggested answer.
- **Resume question answering:** Ask questions about projects, skills, and experience with retrieved source chunks.
- **Browser session persistence:** Keep interview progress in browser local storage.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React 19, Vite, JavaScript, CSS |
| Backend | Python 3.12, FastAPI |
| Chat / generation model | Gemini 3.5 Flash-Lite |
| Embedding model | gemini-embedding-001 (768 dimensions) |
| Vector store | FAISS |
| Lexical retrieval | BM25 + reciprocal-rank fusion |
| Document processing | pypdf, python-docx |
| HTTP client | httpx |

## Architecture

```text
                      USER
                        |
                        v
                  React Frontend
                        |
                        v
                  FastAPI Backend
                        |
          +-------------+---------------+
          |             |               |
          v             v               v
     Documents     Interview API      RAG API
          |             |               |
          v             v               v
    PDF / DOCX    Gemini 3.5       Gemini 3.5
    extraction    Flash-Lite       Flash-Lite
          |
          v
      Text chunks
          |
          v
    Gemini Embeddings
    (768 dimensions)
          |
          v
         FAISS
          |
          v
     Hybrid retrieval
     (dense + BM25)
          |
          v
    Retrieved context
          |
          +---------> Gemini answer
```

## Repository Structure

```text
AI-Interviewer/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── documents.py
│   │   │   ├── rag.py
│   │   │   └── interviews.py
│   │   ├── rag/
│   │   │   ├── chunking_service.py
│   │   │   ├── indexing_service.py
│   │   │   ├── retrieval_service.py
│   │   │   ├── vector_store.py
│   │   │   └── rag_service.py
│   │   ├── services/
│   │   │   ├── document_service.py
│   │   │   ├── embedding_service.py
│   │   │   ├── llm_service.py
│   │   │   ├── interview_service.py
│   │   │   └── evaluation_service.py
│   │   └── main.py
│   ├── data/
│   │   ├── documents/
│   │   └── vector_store/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── package.json
│   ├── vite.config.js
│   └── vercel.json
├── render.yaml
└── README.md
```

## Run Locally

### Prerequisites

- Python 3.12
- Node.js 20.19+ or 22.12+
- npm
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys)

### 1. Clone the repository

```bash
git clone https://github.com/RAJU3519/AI-Interviewer.git
cd AI-Interviewer
git checkout deploy/cloud-hosting
```

### 2. Configure the backend

Create a Python virtual environment and install dependencies:

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
$env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
$env:FRONTEND_URL="http://localhost:5173"
python -m uvicorn app.main:app --reload --app-dir backend
```

**macOS / Linux**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
export GEMINI_MODEL="gemini-3.5-flash-lite"
export FRONTEND_URL="http://localhost:5173"
python -m uvicorn app.main:app --reload --app-dir backend
```

The backend runs at `http://localhost:8000`. Interactive API docs are at `http://localhost:8000/docs`.

### 3. Configure and run the frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

The frontend runs at `http://localhost:5173`. During local development, Vite proxies `/api` requests to the local FastAPI server.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | API status |
| GET | `/health` | Health check |
| POST | `/chat` | Gemini chat request |
| POST | `/documents/extract` | Upload and extract a resume |
| POST | `/documents/{document_id}/index` | Generate embeddings and index a document |
| POST | `/rag/answer` | Answer a question using RAG |
| POST | `/interviews/generate` | Generate personalized interview questions |
| POST | `/interviews/evaluate` | Evaluate a candidate answer |

## Deploy for Free

The repository contains a Render Blueprint (`render.yaml`) for the FastAPI backend and a Vercel SPA rewrite config (`frontend/vercel.json`) for the React frontend.

### Backend — Render

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/api-keys).
2. In Render, select **New → Blueprint** and connect this GitHub repository.
3. Select the `deploy/cloud-hosting` branch.
4. Render reads `render.yaml`. Provide the `GEMINI_API_KEY` secret when prompted.
5. After deployment, copy the public Render URL (for example, `https://interviewiq-api.onrender.com`).

The blueprint sets `GEMINI_MODEL=gemini-3.5-flash-lite` and asks for `FRONTEND_URL`. You can set the exact Vercel origin after deploying the frontend.

### Frontend — Vercel

1. Import the repository into Vercel.
2. Select the `deploy/cloud-hosting` branch.
3. Set **Root Directory** to `frontend`.
4. Add `VITE_API_BASE_URL` with the Render backend URL (no trailing slash), for example `https://interviewiq-api.onrender.com`.
5. Deploy the project.

After deploying the frontend, return to Render and set `FRONTEND_URL` to the Vercel site origin (for example `https://your-project.vercel.app`). Save the environment variable and redeploy the backend if Render does not redeploy automatically.

### Free-tier limitations and privacy

- Render free web services spin down after 15 minutes without inbound traffic. The first request after idle can take about a minute to wake the service.
- Render free web services have an ephemeral filesystem. Uploaded resumes and FAISS indexes can be lost when the service spins down, restarts, or redeploys. For this MVP, upload and index the resume again when that happens.
- Gemini's free tier is intended for experimentation and may use submitted content to improve Google products. Do not upload confidential resumes or sensitive personal documents. Use synthetic or anonymized sample resumes for public demos.
- Gemini API usage is subject to model availability, free-tier quota, and rate limits. Check your AI Studio usage dashboard if requests are throttled.

References: [Render free instance limits](https://render.com/docs/free), [Gemini API pricing and data use](https://ai.google.dev/gemini-api/docs/pricing), [Gemini embeddings](https://ai.google.dev/gemini-api/docs/embeddings).

## Privacy

The backend stores extracted resume text and FAISS data on its local filesystem. The browser stores interview-session data in local storage, which is not encrypted. Avoid shared devices and use anonymized sample data for public demos.

## License

No license has been selected yet. Please contact the project owner for permission to reuse or distribute this project.
