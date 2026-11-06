# InterviewIQ — AI-Powered Interview Preparation Platform

InterviewIQ is an AI-powered interview preparation platform that analyzes a candidate's resume, retrieves relevant information using Retrieval-Augmented Generation (RAG), generates personalized technical interview questions, and evaluates candidate answers using a locally running Large Language Model (LLM).

The project combines **FastAPI, React, FAISS, Ollama, and sentence embeddings** to create a locally powered AI interview experience.

## Features

- **Resume Upload and Extraction:** Upload PDF and DOCX resumes and extract their text.
- **Document Indexing:** Split documents into overlapping text chunks and generate embeddings.
- **RAG-Based Retrieval:** Retrieve relevant resume content using semantic search, lexical matching, and section-heading signals.
- **Personalized Interview Generation:** Generate role-specific interview questions based on candidate experience.
- **AI Answer Evaluation:** Evaluate responses using technical correctness, completeness, clarity, and relevance.
- **Detailed Feedback:** Provide scores, strengths, improvement suggestions, and suggested answers.
- **Resume Question Answering:** Ask questions about skills, projects, and experience using retrieved resume content.
- **Local Session Persistence:** Save interview progress in browser local storage so it can be restored after refreshing the page.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| LLM | Qwen 2.5 3B |
| LLM Runtime | Ollama |
| Embedding Model | all-minilm |
| Vector Store | FAISS |
| Document Processing | PyPDF, python-docx |
| Retrieval | Dense similarity search, lexical matching, heading signals |

## System Architecture

```text
                 USER
                  |
                  v
          React Frontend
                  |
                  v
          FastAPI Backend
                  |
         +--------+---------+
         |                  |
         v                  v
   Document Service     Interview Service
         |                  |
         v                  v
   PDF / DOCX          Qwen 2.5 3B
   Extraction              |
         |                 |
         v                 v
   Text Chunking       Question Generation
         |
         v
   all-minilm Embeddings
         |
         v
      FAISS
         |
         v
   Retrieval Service
         |
         v
   Retrieved Context
         |
         v
      Qwen 2.5 3B
         |
         +----------------------+
                                |
                                v
                         AI Responses
                                |
                                v
                         React Frontend
```

## RAG Pipeline

The document retrieval pipeline follows these steps:

1. Extract text from uploaded PDF or DOCX files.
2. Divide the extracted text into chunks with overlapping context.
3. Generate embeddings using the all-minilm embedding model through Ollama.
4. Normalize the embeddings and store them in a FAISS vector index.
5. Convert the user's question into an embedding.
6. Retrieve relevant chunks using semantic similarity combined with lexical and heading-based signals.
7. Pass the retrieved context to Qwen 2.5 3B to generate an answer.

## Interview Workflow

1. Upload a candidate resume.
2. Extract and index the document.
3. Select a target job role and interview difficulty.
4. Generate personalized interview questions.
5. Submit answers through the dashboard.
6. Receive an evaluation with a score out of 10, feedback, strengths, improvements, and a suggested answer.

The evaluation rubric considers:

| Criterion | Maximum Score |
|---|---:|
| Technical Correctness | 4 |
| Completeness | 3 |
| Clarity | 2 |
| Relevance | 1 |
| **Total** | **10** |

## Project Structure

```text
AI-Interviewer/
|
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── documents.py
│   │   │   ├── rag.py
│   │   │   └── interviews.py
│   │   │
│   │   ├── rag/
│   │   │   ├── chunking_service.py
│   │   │   ├── indexing_service.py
│   │   │   ├── retrieval_service.py
│   │   │   ├── vector_store.py
│   │   │   └── rag_service.py
│   │   │
│   │   ├── services/
│   │   │   ├── document_service.py
│   │   │   ├── embedding_service.py
│   │   │   ├── interview_service.py
│   │   │   └── evaluation_service.py
│   │   │
│   │   └── main.py
│   │
│   ├── data/
│   │   ├── documents/
│   │   └── vector_store/
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   │
│   ├── package.json
│   └── vite.config.js
│
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

Install the following:

- Python 3.12
- Node.js and npm
- Git
- Ollama

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd AI-Interviewer
```

### 2. Download the local AI models

Make sure Ollama is running.

```bash
ollama pull qwen2.5:3b
ollama pull all-minilm
```

### 3. Set up the backend

From the project root:

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r backend/requirements.txt
```

Start FastAPI:

```powershell
python -m uvicorn app.main:app --reload --app-dir backend
```

Backend URL:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

### 4. Set up the frontend

Open another terminal:

```powershell
cd frontend

npm install

npm run dev
```

Frontend URL:

`http://localhost:5173`

The Vite development server proxies `/api` requests to the FastAPI backend.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/chat` | Local LLM chat |
| POST | `/documents/extract` | Upload and extract resume |
| POST | `/documents/{document_id}/index` | Index an uploaded document |
| POST | `/rag/answer` | Ask questions using RAG |
| POST | `/interviews/generate` | Generate interview questions |
| POST | `/interviews/evaluate` | Evaluate candidate answers |

## Design Considerations

- Local LLM inference through Ollama avoids requiring a cloud LLM API key for the core workflow.
- FAISS provides efficient vector similarity search for document retrieval.
- Chunk overlap helps preserve context across document boundaries.
- Structured JSON outputs make model responses easier to validate and integrate with the frontend.
- Browser local storage preserves the current interview session on the same browser.

## Limitations and Future Improvements

- Improve evidence-to-question and project attribution validation.
- Improve citation correctness and factual grounding.
- Introduce a labelled retrieval benchmark with precision and recall measurements.
- Add duplicate-question detection and stronger interview question diversity.
- Improve evaluation consistency through human-labelled examples and calibration.
- Add authentication and multi-user session management.
- Deploy the backend and frontend for remote access.

## Privacy

This MVP stores uploaded documents, extracted text, and FAISS indexes locally on the machine running the backend.

The browser stores interview-session information in local storage. Local storage is not encrypted. Uploaded documents and generated session information should be handled carefully, particularly on shared devices.

## License

No license has been selected yet. Please contact the project owner for permission to reuse or distribute this project.