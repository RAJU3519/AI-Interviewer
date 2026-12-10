
import { useEffect, useState } from "react";
import VoiceAssistant from "./VoiceAssistant.jsx";
import "./App.css";

// Keep the backend origin configurable for the Vercel production deployment.
const API = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");
const STORAGE_KEY = "interviewiq_session_v1";

function loadSavedSession() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (!saved) return {};

    const parsed = JSON.parse(saved);
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API}${path}`, options);
  const text = await response.text();

  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }

  if (!response.ok) {
    const detail = data.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg || JSON.stringify(item)).join(", ")
      : detail || "Something went wrong.";

    throw new Error(message);
  }

  return data;
}

function App() {
  // Restore the previously saved browser session.
  const [initialSession] = useState(loadSavedSession);

  const restoredQuestions = Array.isArray(initialSession.questions)
    ? initialSession.questions
    : [];

  const validSteps = ["upload", "index", "generate", "interview"];

  const initialStep = !initialSession.documentId
    ? "upload"
    : validSteps.includes(initialSession.step)
      ? initialSession.step === "interview" && restoredQuestions.length === 0
        ? "generate"
        : initialSession.step
      : "generate";

  const [file, setFile] = useState(null);
  const [fileName, setFileName] = useState(initialSession.fileName || "");
  const [documentId, setDocumentId] = useState(initialSession.documentId || "");

  const [role, setRole] = useState(initialSession.role || "AI Developer");
  const [difficulty, setDifficulty] = useState(
    initialSession.difficulty || "mixed"
  );
  const [questionCount, setQuestionCount] = useState(
    initialSession.questionCount || 5
  );

  const [questions, setQuestions] = useState(restoredQuestions);
  const [selectedIndex, setSelectedIndex] = useState(
    Math.min(initialSession.selectedIndex || 0, Math.max(0, restoredQuestions.length - 1))
  );
  const [answer, setAnswer] = useState(initialSession.answer || "");
  const [evaluation, setEvaluation] = useState(initialSession.evaluation || null);

  const [ragQuestion, setRagQuestion] = useState(
    initialSession.ragQuestion || ""
  );
  const [ragResult, setRagResult] = useState(initialSession.ragResult || null);

  const [step, setStep] = useState(initialStep);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedQuestion = questions[selectedIndex];

  // Automatically save the current session in localStorage.
  useEffect(() => {
    const session = {
      version: 1,
      documentId,
      fileName,
      role,
      difficulty,
      questionCount,
      questions,
      selectedIndex,
      answer,
      evaluation,
      ragQuestion,
      ragResult,
      step,
      savedAt: new Date().toISOString(),
    };

    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    } catch (err) {
      console.error("Could not save interview session:", err);
    }
  }, [
    documentId,
    fileName,
    role,
    difficulty,
    questionCount,
    questions,
    selectedIndex,
    answer,
    evaluation,
    ragQuestion,
    ragResult,
    step,
  ]);

  async function handleUpload() {
    if (!file) {
      setError("Please select a PDF or DOCX resume first.");
      return;
    }

    setBusy(true);
    setError("");
    setNotice("");

    try {
      const formData = new FormData();
      formData.append("file", file);

      const data = await apiRequest("/documents/extract", {
        method: "POST",
        body: formData,
      });

      const id = data.document_id || data.id;

      if (!id) {
        throw new Error(
          "Upload succeeded, but the API did not return a document ID."
        );
      }

      setDocumentId(id);
      setFileName(file.name);
      setStep("index");
      setNotice("Resume uploaded and text extracted successfully.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleIndex() {
    setBusy(true);
    setError("");
    setNotice("");

    try {
      const data = await apiRequest(
        `/documents/${encodeURIComponent(documentId)}/index`,
        { method: "POST" }
      );

      setStep("generate");
      setNotice(
        `Resume indexed successfully. ${
          data.chunks_indexed ?? data.total_chunks ?? ""
        } chunks processed.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleGenerate() {
    setBusy(true);
    setError("");
    setNotice("");
    setEvaluation(null);

    try {
      const data = await apiRequest("/interviews/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: documentId,
          target_role: role,
          difficulty,
          number_of_questions: Number(questionCount),
          job_description: null,
        }),
      });

      const generated = data.questions || [];

      if (!generated.length) {
        throw new Error(
          "The model did not generate any valid questions."
        );
      }

      setQuestions(generated);
      setSelectedIndex(0);
      setAnswer("");
      setEvaluation(null);
      setStep("interview");
      setNotice(`${generated.length} interview questions generated.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleEvaluate() {
    if (!selectedQuestion || !answer.trim()) {
      setError("Please enter your answer before submitting.");
      return;
    }

    setBusy(true);
    setError("");
    setEvaluation(null);

    try {
      const data = await apiRequest("/interviews/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: selectedQuestion.question,
          candidate_answer: answer,
          target_role: role,
          reference_answer: null,
          expected_points: null,
        }),
      });

      setEvaluation(data);
      setNotice("Your answer has been evaluated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleAskResume() {
    if (!ragQuestion.trim()) {
      setError("Enter a question about your resume.");
      return;
    }

    setBusy(true);
    setError("");
    setRagResult(null);

    try {
      const data = await apiRequest("/rag/answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: ragQuestion,
          document_id: documentId,
          top_k: 4,
        }),
      });

      setRagResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  // Start another interview while keeping the current resume.
  function resetInterview() {
    setQuestions([]);
    setSelectedIndex(0);
    setAnswer("");
    setEvaluation(null);
    setRagResult(null);
    setRagQuestion("");
    setStep("generate");
    setError("");
    setNotice("");
  }

  // Clear the browser session intentionally.
  function startNewSession() {
    const confirmed = window.confirm(
      "Clear your saved InterviewIQ session and start fresh? Your uploaded resume and FAISS files on disk will not be deleted."
    );

    if (!confirmed) return;

    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (err) {
      console.error("Could not clear saved session:", err);
    }

    setFile(null);
    setFileName("");
    setDocumentId("");

    setRole("AI Developer");
    setDifficulty("mixed");
    setQuestionCount(5);

    setQuestions([]);
    setSelectedIndex(0);
    setAnswer("");
    setEvaluation(null);

    setRagQuestion("");
    setRagResult(null);

    setStep("upload");
    setError("");
    setNotice("Your previous browser session has been cleared.");
  }

  const steps = [
    { id: "upload", label: "Upload resume" },
    { id: "index", label: "Index document" },
    { id: "generate", label: "Generate questions" },
    { id: "interview", label: "Practice interview" },
  ];

  const stepOrder = steps.findIndex((item) => item.id === step);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div>
            <div className="brand-name">InterviewIQ</div>
            <div className="brand-caption">AI-powered preparation</div>
          </div>
        </div>

        <div className="side-label">WORKSPACE</div>

        <button
          className={`nav-item ${step !== "interview" ? "active" : ""}`}
          onClick={() => setStep(documentId ? "generate" : "upload")}
        >
          <span>◫</span> Interview setup
        </button>

        <button
          className={`nav-item ${step === "interview" ? "active" : ""}`}
          disabled={!questions.length}
          onClick={() => setStep("interview")}
        >
          <span>◉</span> Practice interview
        </button>

        <div className="sidebar-bottom">
          <div className="local-status">
            <span className="status-dot" />
            <div>
              <strong>Cloud AI engine</strong>
              <small>Gemini · RAG + FAISS</small>
            </div>
          </div>
          <div className="sidebar-footer">Built with FastAPI + React</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> Interview preparation
          </div>
          <div className="topbar-right">
            <span className="topbar-tag">CLOUD AI</span>
            <div className="avatar">AI</div>
          </div>
        </header>

        <section className="page-heading">
          <div>
            <div className="eyebrow">YOUR PERSONAL AI INTERVIEW COACH</div>
            <h1>Prepare with confidence.</h1>
            <p>
              Turn your resume into a personalized interview experience.
            </p>
          </div>
          <div className="heading-decoration">✳</div>
        </section>

        <section className="progress-card">
          <div className="progress-heading">
            <div>
              <strong>Interview setup</strong>
              <span>Follow these steps to start practicing.</span>
            </div>
            <span className="step-count">
              STEP {Math.max(stepOrder + 1, 1)} OF 4
            </span>
          </div>

          <div className="steps">
            {steps.map((item, index) => {
              const complete = index < stepOrder;
              const active = item.id === step;

              return (
                <div className="step-item" key={item.id}>
                  <div
                    className={`step-circle ${
                      complete ? "complete" : ""
                    } ${active ? "current" : ""}`}
                  >
                    {complete ? "✓" : index + 1}
                  </div>
                  <span
                    className={
                      active ? "step-label active-label" : "step-label"
                    }
                  >
                    {item.label}
                  </span>
                  {index !== steps.length - 1 && (
                    <div
                      className={`step-line ${
                        complete ? "line-done" : ""
                      }`}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </section>

        {error && (
          <div className="alert error">
            <strong>Something went wrong</strong>
            <span>{error}</span>
            <button onClick={() => setError("")}>Dismiss</button>
          </div>
        )}

        {notice && (
          <div className="alert success">
            <span>✓</span>
            {notice}
            <button onClick={() => setNotice("")}>Dismiss</button>
          </div>
        )}

        <div className="workspace-grid">
          <section className="primary-panel">
            {step === "upload" && (
              <div className="panel-card">
                <div className="panel-heading">
                  <div>
                    <div className="section-kicker">STEP 01</div>
                    <h2>Upload your resume</h2>
                    <p>
                      We'll extract your experience and use it to personalize
                      your interview.
                    </p>
                  </div>
                  <div className="heading-icon">↑</div>
                </div>

                <label className="upload-zone">
                  <input
                    type="file"
                    accept=".pdf,.docx"
                    onChange={(event) =>
                      setFile(event.target.files?.[0] || null)
                    }
                  />
                  <div className="upload-icon">⇧</div>
                  <strong>
                    {file ? file.name : "Drop your resume here"}
                  </strong>
                  <span>
                    {file
                      ? "File selected. Ready to upload."
                      : "or click to browse your files"}
                  </span>
                  <small>PDF or DOCX · Maximum file size 10 MB</small>
                </label>

                <button
                  className="primary-button"
                  onClick={handleUpload}
                  disabled={busy || !file}
                >
                  {busy ? "Uploading..." : "Upload and extract resume"}
                  <span>→</span>
                </button>
              </div>
            )}

            {step === "index" && (
              <div className="panel-card">
                <div className="section-kicker">STEP 02</div>
                <h2>Prepare your resume for AI</h2>
                <p className="panel-description">
                  Your resume has been extracted. Next, we'll split it into
                  chunks, generate embeddings, and index it for retrieval.
                </p>

                <div className="document-summary">
                  <div className="file-icon">PDF</div>
                  <div className="document-info">
                    <strong>{fileName || "Uploaded resume"}</strong>
                    <small>Document ID: {documentId}</small>
                  </div>
                  <span className="uploaded-badge">Extracted ✓</span>
                </div>

                <button
                  className="primary-button"
                  onClick={handleIndex}
                  disabled={busy}
                >
                  {busy ? "Indexing resume..." : "Build resume index"}
                  <span>→</span>
                </button>
              </div>
            )}

            {step === "generate" && (
              <div className="panel-card">
                <div className="section-kicker">STEP 03</div>
                <h2>Configure your interview</h2>
                <p className="panel-description">
                  Choose the role and difficulty. The AI will generate
                  questions based on your resume.
                </p>

                <div className="form-group">
                  <label htmlFor="role">Target role</label>
                  <input
                    id="role"
                    value={role}
                    onChange={(event) => setRole(event.target.value)}
                    placeholder="e.g. AI Developer"
                  />
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="difficulty">Difficulty</label>
                    <select
                      id="difficulty"
                      value={difficulty}
                      onChange={(event) =>
                        setDifficulty(event.target.value)
                      }
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                      <option value="mixed">Mixed</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <label htmlFor="count">Number of questions</label>
                    <select
                      id="count"
                      value={questionCount}
                      onChange={(event) =>
                        setQuestionCount(event.target.value)
                      }
                    >
                      <option value="3">3 questions</option>
                      <option value="5">5 questions</option>
                      <option value="7">7 questions</option>
                      <option value="10">10 questions</option>
                    </select>
                  </div>
                </div>

                <button
                  className="primary-button"
                  onClick={handleGenerate}
                  disabled={busy || !role.trim()}
                >
                  {busy ? "Generating questions..." : "Generate my interview"}
                  <span>→</span>
                </button>
              </div>
            )}

            {step === "interview" && selectedQuestion && (
              <div className="panel-card interview-card">
                <div className="interview-topline">
                  <div className="section-kicker">YOUR INTERVIEW</div>
                  <span className="question-counter">
                    QUESTION {selectedIndex + 1} / {questions.length}
                  </span>
                </div>

                <div className="question-navigation">
                  {questions.map((item, index) => (
                    <button
                      key={index}
                      className={`question-pill ${
                        selectedIndex === index ? "selected" : ""
                      }`}
                      onClick={() => {
                        setSelectedIndex(index);
                        setAnswer("");
                        setEvaluation(null);
                      }}
                    >
                      {index + 1}
                    </button>
                  ))}
                </div>

                <div className="question-meta">
                  <span>{selectedQuestion.category || "Interview question"}</span>
                  <span>{selectedQuestion.difficulty || "Mixed"}</span>
                </div>

                <h2 className="interview-question">
                  {selectedQuestion.question}
                </h2>

                <VoiceAssistant
                  key={selectedIndex}
                  questionText={selectedQuestion.question}
                  feedbackText={evaluation?.feedback || ""}
                  answer={answer}
                  onAnswerChange={setAnswer}
                  disabled={busy}
                />

                {selectedQuestion.project && (
                  <div className="project-context">
                    <span>PROJECT</span>
                    <strong>{selectedQuestion.project}</strong>
                  </div>
                )}

                <div className="form-group answer-group">
                  <label htmlFor="answer">Your answer</label>
                  <textarea
                    id="answer"
                    rows="7"
                    placeholder="Structure your response clearly. Explain the approach, decisions, challenges, and results..."
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                  />
                  <small>
                    {answer.trim().split(/\s+/).filter(Boolean).length} words
                  </small>
                </div>

                <button
                  className="primary-button"
                  onClick={handleEvaluate}
                  disabled={busy || !answer.trim()}
                >
                  {busy ? "Evaluating your answer..." : "Submit answer for evaluation"}
                  <span>→</span>
                </button>

                {evaluation && (
                  <div className="evaluation-panel">
                    <div className="evaluation-header">
                      <div>
                        <div className="section-kicker">AI FEEDBACK</div>
                        <h3>Your evaluation</h3>
                      </div>
                      <div className="score-circle">
                        <strong>{evaluation.total_score ?? "—"}</strong>
                        <span>/ {evaluation.maximum_score ?? 10}</span>
                      </div>
                    </div>

                    <div className="rating-line">
                      <strong>{evaluation.rating || "Evaluated"}</strong>
                      <span>Overall score</span>
                    </div>

                    {evaluation.scores && (
                      <div className="score-grid">
                        {Object.entries(evaluation.scores).map(
                          ([name, value]) => (
                            <div className="score-item" key={name}>
                              <span>{name.replaceAll("_", " ")}</span>
                              <strong>{value}</strong>
                            </div>
                          )
                        )}
                      </div>
                    )}

                    {evaluation.feedback && (
                      <div className="feedback-block">
                        <strong>Overall feedback</strong>
                        <p>{evaluation.feedback}</p>
                      </div>
                    )}

                    {evaluation.strengths?.length > 0 && (
                      <div className="feedback-block">
                        <strong>What you did well</strong>
                        <ul>
                          {evaluation.strengths.map((item, index) => (
                            <li key={index}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {evaluation.improvements?.length > 0 && (
                      <div className="feedback-block">
                        <strong>Areas to improve</strong>
                        <ul>
                          {evaluation.improvements.map((item, index) => (
                            <li key={index}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {evaluation.suggested_answer && (
                      <div className="suggested-answer">
                        <strong>Suggested answer</strong>
                        <p>{evaluation.suggested_answer}</p>
                      </div>
                    )}

                    <div className="evaluation-actions">
                      <button
                        className="secondary-button"
                        onClick={() => {
                          setAnswer("");
                          setEvaluation(null);
                        }}
                      >
                        Try again
                      </button>

                      {selectedIndex < questions.length - 1 && (
                        <button
                          className="primary-button compact"
                          onClick={() => {
                            setSelectedIndex((current) => current + 1);
                            setAnswer("");
                            setEvaluation(null);
                          }}
                        >
                          Next question →
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>

          <aside className="right-column">
            <div className="side-card">
              <div className="side-card-title">
                <div>
                  <div className="section-kicker">YOUR SESSION</div>
                  <h3>Interview overview</h3>
                </div>
                <span className="overview-icon">◷</span>
              </div>

              <div className="overview-row">
                <span>Target role</span>
                <strong>{role || "Not selected"}</strong>
              </div>
              <div className="overview-row">
                <span>Difficulty</span>
                <strong>{difficulty}</strong>
              </div>
              <div className="overview-row">
                <span>Questions ready</span>
                <strong>{questions.length}</strong>
              </div>
              <div className="overview-row">
                <span>Resume status</span>
                <strong className={documentId ? "text-green" : ""}>
                  {documentId ? "Uploaded ✓" : "Not uploaded"}
                </strong>
              </div>
              <div className="overview-row">
                <span>Session storage</span>
                <strong className={documentId ? "text-green" : ""}>
                  {documentId ? "Auto-saved locally" : "Not started"}
                </strong>
              </div>

              {questions.length > 0 && (
                <button
                  className="secondary-button full-button"
                  onClick={resetInterview}
                >
                  Create a new interview
                </button>
              )}

              {documentId && (
                <button
                  className="secondary-button full-button"
                  onClick={startNewSession}
                >
                  Clear saved session
                </button>
              )}
            </div>

            <div className="side-card rag-card">
              <div className="rag-icon">✳</div>
              <div className="section-kicker">RESUME RAG</div>
              <h3>Ask your resume</h3>
              <p>
                Ask questions about your experience, skills, or projects.
                Answers are retrieved from your uploaded resume.
              </p>
              <textarea
                rows="3"
                value={ragQuestion}
                onChange={(event) => setRagQuestion(event.target.value)}
                placeholder="e.g. What projects have I built using Python?"
                disabled={!documentId}
              />
              <button
                className="secondary-button full-button"
                onClick={handleAskResume}
                disabled={busy || !documentId || !ragQuestion.trim()}
              >
                {busy ? "Thinking..." : "Ask about my resume →"}
              </button>

              {ragResult && (
                <div className="rag-result">
                  <strong>Answer</strong>
                  <p>
                    {typeof ragResult.answer === "string"
                      ? ragResult.answer
                      : JSON.stringify(ragResult.answer)}
                  </p>
                  {ragResult.sources && (
                    <details>
                      <summary>View retrieved sources</summary>
                      <pre>
                        {JSON.stringify(ragResult.sources, null, 2)}
                      </pre>
                    </details>
                  )}
                </div>
              )}
            </div>

            <div className="tip-card">
              <span>✦</span>
              <div>
                <strong>Interview tip</strong>
                <p>
                  Use the STAR method: Situation, Task, Action, and Result
                  to structure project-based answers.
                </p>
              </div>
            </div>
          </aside>
        </div>

        <footer className="page-footer">
          InterviewIQ <span>·</span> A cloud-powered AI interview preparation MVP
        </footer>
      </main>
    </div>
  );
}

export default App;
