import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Bot,
  FileText,
  UploadCloud,
  Trash2,
  MessageCircle,
  Send,
  Search,
  Check,
  Copy,
  LoaderCircle,
  ShieldCheck,
  AlertTriangle,
  XCircle,
  RefreshCw,
  WandSparkles,
  Braces,
  FlaskConical,
} from "lucide-react";
import { api } from "../services/api";

const statusLabel = {
  supported: "Supported",
  partially_supported: "Partially supported",
  unsupported: "Unsupported",
};

const pretty = (s) => String(s || "").replace(/_/g, " ");
const pct = (n) => (Number.isFinite(Number(n)) ? `${Math.round(Number(n))}%` : "—");

/* ----------------------------- small building blocks ---------------------- */

function Badge({ tone = "", children }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}

function CopyButton({ text }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="ghost copy-btn"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        } catch {
          /* clipboard unavailable */
        }
      }}
    >
      {done ? <Check size={14} /> : <Copy size={14} />}
      {done ? "Copied" : "Copy"}
    </button>
  );
}

function JsonBlock({ label, data, open = false }) {
  const text = JSON.stringify(data, null, 2);
  return (
    <details className="json-block" open={open}>
      <summary>
        <Braces size={14} /> {label}
      </summary>
      <div className="json-tools">
        <CopyButton text={text} />
      </div>
      <pre>{text}</pre>
    </details>
  );
}

function Gate({ title, children, actionLabel, onAction }) {
  return (
    <section className="card gate">
      <h3>{title}</h3>
      <p>{children}</p>
      {onAction && (
        <button type="button" className="ghost" onClick={onAction}>
          <ArrowLeft size={14} /> {actionLabel}
        </button>
      )}
    </section>
  );
}

function NextStep({ children, label, onClick }) {
  return (
    <div className="next-step">
      <span>{children}</span>
      <button type="button" className="primary" onClick={onClick}>
        {label} <ArrowRight size={15} />
      </button>
    </div>
  );
}

function Stepper({ steps, active, onSelect }) {
  return (
    <nav className="stepper" aria-label="Agent build steps">
      {steps.map((s, i) => (
        <button
          key={s.id}
          type="button"
          className={`step${active === s.id ? " active" : ""}${s.done ? " is-done" : ""}`}
          onClick={() => onSelect(s.id)}
          aria-current={active === s.id ? "step" : undefined}
        >
          <span className="step-dot">
            {s.done ? <Check size={14} /> : i + 1}
          </span>
          <span className="step-text">
            <b>{s.label}</b>
            <small>{s.hint}</small>
          </span>
        </button>
      ))}
    </nav>
  );
}

function ScoreBar({ label, value }) {
  const n = Number(value);
  const v = Number.isFinite(n) ? Math.max(0, Math.min(100, n)) : null;
  const tone = v == null ? "" : v >= 85 ? "good" : v >= 60 ? "mid" : "low";
  return (
    <div className="score">
      <div className="score-head">
        <span>{label}</span>
        <b>{pct(value)}</b>
      </div>
      <div className="score-track">
        <i className={tone} style={{ width: `${v ?? 0}%` }} />
      </div>
    </div>
  );
}

function ScoreGrid({ scores }) {
  if (!scores) return null;
  return (
    <div className="score-grid">
      <div className="score-overall">
        <span>Overall</span>
        <b>{pct(scores.overall)}</b>
      </div>
      <div className="score-bars">
        <ScoreBar label="Grounded" value={scores.grounded} />
        <ScoreBar label="Correct" value={scores.correct} />
        <ScoreBar label="Refusal behaviour" value={scores.refusal_correct} />
        <ScoreBar label="Source accuracy" value={scores.source_correct} />
      </div>
    </div>
  );
}

function Delta({ before, after }) {
  const b = Number(before);
  const a = Number(after);
  if (!Number.isFinite(a) || !Number.isFinite(b)) return null;
  const d = Math.round(a - b);
  return (
    <Badge tone={d > 0 ? "ok" : d < 0 ? "bad" : ""}>
      {b}% → {a}% ({d > 0 ? "+" : ""}
      {d})
    </Badge>
  );
}

function GroundabilityReport({ report }) {
  if (!report) return null;
  const overall = report.overall_status || "needs_attention";
  const OverallIcon =
    overall === "ready"
      ? Check
      : overall === "insufficient_evidence"
        ? XCircle
        : AlertTriangle;
  const reqs = report.requirements || [];
  const count = (s) => reqs.filter((r) => (r.status || "unsupported") === s).length;
  const total = reqs.length || 1;

  return (
    <div className="ground-report">
      <div
        className={`ground-summary ${
          overall === "ready"
            ? ""
            : overall === "insufficient_evidence"
              ? "bad"
              : "warn"
        }`}
      >
        <OverallIcon size={19} />
        <div>
          <b>
            {overall === "ready"
              ? "Groundability review passed"
              : overall === "insufficient_evidence"
                ? "Insufficient evidence"
                : "Review needs attention"}
          </b>
          <p>{report.summary}</p>
        </div>
      </div>

      <div className="ground-stats">
        <span>{report.reviewed_documents?.length || 0} documents reviewed</span>
        <span>{report.reviewed_chunk_count || 0} chunks examined</span>
      </div>

      {reqs.length > 0 && (
        <div className="coverage" aria-label="Requirement coverage">
          <div className="coverage-bar">
            <i className="supported" style={{ width: `${(count("supported") / total) * 100}%` }} />
            <i className="partially_supported" style={{ width: `${(count("partially_supported") / total) * 100}%` }} />
            <i className="unsupported" style={{ width: `${(count("unsupported") / total) * 100}%` }} />
          </div>
          <div className="coverage-legend">
            <span><i className="supported" /> {count("supported")} supported</span>
            <span><i className="partially_supported" /> {count("partially_supported")} partial</span>
            <span><i className="unsupported" /> {count("unsupported")} unsupported</span>
          </div>
        </div>
      )}

      <h3>Requirement coverage</h3>
      {reqs.map((item, index) => (
        <article className="ground-item" key={`${item.requirement}-${index}`}>
          <div className="ground-item-head">
            <b>{item.requirement}</b>
            <span className={`ground-status ${item.status || "unsupported"}`}>
              {statusLabel[item.status] || "Unsupported"}
            </span>
          </div>
          {item.evidence?.length > 0 && (
            <div className="ground-evidence">
              {item.evidence.map((e, i) => (
                <p key={i}>
                  <strong>{e.source}</strong> · Chunk {e.chunk_index}:{" "}
                  {e.quote_or_summary}
                </p>
              ))}
            </div>
          )}
          {item.gap && (
            <p>
              <strong>Gap:</strong> {item.gap}
            </p>
          )}
          {item.recommendation && (
            <p>
              <strong>Recommendation:</strong> {item.recommendation}
            </p>
          )}
        </article>
      ))}

      {report.unsupported_claims_to_avoid?.length > 0 && (
        <>
          <h3>Claims the agent must avoid</h3>
          <ul>
            {report.unsupported_claims_to_avoid.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </>
      )}
      {report.risks?.length > 0 && (
        <>
          <h3>Risks</h3>
          <ul>
            {report.risks.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </>
      )}
      {report.recommended_agent_constraints?.length > 0 && (
        <>
          <h3>Recommended agent constraints</h3>
          <ul>
            {report.recommended_agent_constraints.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export default function ProjectDetail() {
  const { id } = useParams();
  const [project, setProject] = useState(null);
  const [docs, setDocs] = useState([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadName, setUploadName] = useState("");
  const [run, setRun] = useState("");
  const [status, setStatus] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [req, setReq] = useState(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [groundReport, setGroundReport] = useState(null);
  const [reviewing, setReviewing] = useState(false);
  const [generatingAgent, setGeneratingAgent] = useState(false);
  const [generatedAgent, setGeneratedAgent] = useState(null);
  const [savedAgents, setSavedAgents] = useState([]);
  const [generatingEvals, setGeneratingEvals] = useState(false);
  const [evaluationSuite, setEvaluationSuite] = useState(null);
  const [runningEvals, setRunningEvals] = useState(false);
  const [evaluationRun, setEvaluationRun] = useState(null);
  const [optimizing, setOptimizing] = useState(false);
  const [optimizationResult, setOptimizationResult] = useState(null);
  const [agentReport, setAgentReport] = useState(null);
  const [loadingReport, setLoadingReport] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [chatSending, setChatSending] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [loadingChatHistory, setLoadingChatHistory] = useState(false);
  const file = useRef();
  const [tab, setTab] = useState("knowledge");
  const [caseFilter, setCaseFilter] = useState("all");
  const chatBox = useRef(null);
  const tabInit = useRef(false);

  // Keep the newest chat message in view.
  useEffect(() => {
    const el = chatBox.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [chatMessages, chatSending, loadingChatHistory, tab]);

  // On first load, land on the step where the user left off.
  useEffect(() => {
    if (!project || tabInit.current) return;
    tabInit.current = true;
    const ready =
      docs.length > 0 && docs.every((d) => d.ingestion_status === "completed");
    setTab(
      generatedAgent
        ? "evaluate"
        : groundReport
          ? "agent"
          : status === "completed"
            ? "review"
            : ready
              ? "interview"
              : "knowledge",
    );
  }, [project]);

  const load = async () => {
    try {
      // Load the core project data independently from optional persisted state.
      // A failure in evaluation/intake history must not prevent the agent runner
      // from restoring its selected version and chat conversation.
      const [p, d, a] = await Promise.all([
        api.project(id),
        api.documents(id),
        api.agents(id),
      ]);
      setProject(p);
      setDocs(d || []);
      setSavedAgents(a || []);

      const [intakeResult, groundResult] = await Promise.allSettled([
        api.latestIntake(id),
        api.savedGroundability(id),
      ]);
      const intakeState =
        intakeResult.status === "fulfilled" ? intakeResult.value : null;
      const groundState =
        groundResult.status === "fulfilled" ? groundResult.value : null;

      if (intakeResult.status === "rejected") {
        console.warn("Intake restore:", intakeResult.reason);
      }
      if (groundResult.status === "rejected") {
        console.warn("Groundability restore:", groundResult.reason);
      }

      // Restore the interview even if the user refreshes midway through it.
      setRun(intakeState?.factory_run_id || "");
      setStatus(intakeState?.status || "");
      setQuestion(intakeState?.next_question || "");
      setReq(intakeState?.requirements || null);
      setGroundReport(
        groundState?.report || intakeState?.groundability_report || null,
      );

      const firstAgent = (a || []).find((agent) => agent.versions?.length);
      const latestVersion = firstAgent?.versions?.[0];
      if (latestVersion) {
        const restoredAgent = {
          agent_id: firstAgent.id,
          agent_version_id: latestVersion.id,
          version_number: latestVersion.version_number,
          definition: latestVersion.definition,
        };
        setGeneratedAgent(restoredAgent);

        // Restore evaluation history separately. If this endpoint fails,
        // the already-selected agent and its chat history can still load.
        try {
          const history = await api.evaluationHistory(
            id,
            firstAgent.id,
            latestVersion.id,
          );
          const matchingSuite =
            (history.suites || []).find((suite) =>
              (history.evaluation_runs || []).some(
                (run) => run.suite_id === suite.id,
              ),
            ) || history.suites?.[0];
          if (matchingSuite)
            setEvaluationSuite({
              ...matchingSuite,
              suite_id: matchingSuite.id,
              cases: matchingSuite.cases || [],
              total_cases:
                matchingSuite.total_cases ?? matchingSuite.cases?.length ?? 0,
            });
          const latestRun = history.evaluation_runs?.[0];
          if (latestRun) {
            setEvaluationRun({
              ...latestRun,
              evaluation_run_id: latestRun.id,
              scores: {
                grounded: latestRun.groundedness_score,
                correct: latestRun.correctness_score,
                refusal_correct: latestRun.refusal_score,
                source_correct: latestRun.source_accuracy_score,
                overall: latestRun.overall_score,
              },
            });
          }
        } catch (historyError) {
          console.warn("Evaluation history restore:", historyError);
        }
        try {
          const report = await api.getAgentReport(
            id,
            firstAgent.id,
            latestVersion.id,
          );
          setAgentReport(report);
        } catch (reportError) {
          // A report may not exist until the user has run evaluations.
          if (!String(reportError.message).includes("404"))
            console.warn("Report restore:", reportError.message);
        }
      }
    } catch (e) {
      console.error("Project load error:", e);
      //setErr(e.message);
    }
  };

  useEffect(() => {
    load();
  }, [id]);
  useEffect(() => {
    const agentId = generatedAgent?.agent_id;
    const versionId = generatedAgent?.agent_version_id;

    if (!agentId || !versionId) return;

    let cancelled = false;

    const loadChatHistory = async () => {
      setLoadingChatHistory(true);
      setChatMessages([]);
      setConversationId(null);

      try {
        const result = await api.getAgentConversation(id, agentId, versionId);

        if (cancelled) return;

        setConversationId(result.conversation_id || null);

        setChatMessages(
          (result.messages || []).map((message) => ({
            role: message.role,
            content: message.content,
            sources: message.sources || [],
          })),
        );
      } catch (error) {
        if (!cancelled) {
          console.error("Failed to load chat history:", error);
          setChatMessages([]);
        }
      } finally {
        if (!cancelled) setLoadingChatHistory(false);
      }
    };

    loadChatHistory();

    return () => {
      cancelled = true;
    };
  }, [id, generatedAgent?.agent_id, generatedAgent?.agent_version_id]);

  const upload = async (selectedFile) => {
    if (!selectedFile) return;
    setBusy(true);
    setUploading(true);
    setUploadName(selectedFile.name);
    setErr("");
    try {
      await api.uploadDocument(id, selectedFile);
      await load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
      setUploading(false);
      setUploadName("");
      if (file.current) file.current.value = "";
    }
  };

  const start = async () => {
    setBusy(true);
    setErr("");
    try {
      const result = await api.startIntake(id);
      setRun(result.factory_run_id);
      setStatus(result.status);
      setQuestion(result.next_question || "");
      setReq(result.requirements || null);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const send = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const result = await api.answerIntake(id, run, answer);
      setAnswer("");
      setStatus(result.status);
      setQuestion(result.next_question || "");
      setReq(result.requirements || null);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const review = async () => {
    setReviewing(true);
    setErr("");
    try {
      const result = await api.reviewGroundability(id);
      setGroundReport(result.report);
    } catch (e) {
      setErr(e.message);
    } finally {
      setReviewing(false);
    }
  };

  const generateAgent = async () => {
    setGeneratingAgent(true);
    setErr("");
    try {
      const result = await api.generateAgent(id);
      setGeneratedAgent(result);
    } catch (e) {
      setErr(e.message);
    } finally {
      setGeneratingAgent(false);
    }
  };

  const generateEvaluations = async () => {
    if (!generatedAgent?.agent_id || !generatedAgent?.agent_version_id) {
      setErr("Generate an agent definition before generating evaluations.");
      return;
    }
    setGeneratingEvals(true);
    setErr("");
    try {
      const result = await api.generateEvaluations(
        id,
        generatedAgent.agent_id,
        generatedAgent.agent_version_id,
      );
      setEvaluationSuite(result);
    } catch (e) {
      setErr(e.message);
    } finally {
      setGeneratingEvals(false);
    }
  };

  const runEvaluations = async () => {
    if (
      !generatedAgent?.agent_id ||
      !generatedAgent?.agent_version_id ||
      !evaluationSuite?.suite_id
    ) {
      setErr("Generate an agent definition and evaluation suite first.");
      return;
    }
    setRunningEvals(true);
    setErr("");
    try {
      const result = await api.runEvaluations(
        id,
        generatedAgent.agent_id,
        generatedAgent.agent_version_id,
        evaluationSuite.suite_id,
      );
      setEvaluationRun(result);
    } catch (e) {
      setErr(e.message);
    } finally {
      setRunningEvals(false);
    }
  };

  const optimizeAgent = async () => {
    if (
      !generatedAgent?.agent_id ||
      !generatedAgent?.agent_version_id ||
      !evaluationSuite?.suite_id ||
      !evaluationRun?.evaluation_run_id
    ) {
      setErr(
        "Generate an agent, evaluation suite, and evaluation run before optimizing.",
      );
      return;
    }
    setOptimizing(true);
    setErr("");
    try {
      const result = await api.optimizeAgent(
        id,
        generatedAgent.agent_id,
        generatedAgent.agent_version_id,
        evaluationSuite.suite_id,
        evaluationRun.evaluation_run_id,
        3,
      );
      setOptimizationResult(result);
    } catch (e) {
      setErr(e.message);
    } finally {
      setOptimizing(false);
    }
  };

  const loadAgentReport = async () => {
    const agentId = generatedAgent?.agent_id;
    const versionId =
      optimizationResult?.final_agent_version_id ||
      generatedAgent?.agent_version_id;
    if (!agentId || !versionId) {
      setErr("Generate an agent version before creating its report.");
      return;
    }
    setLoadingReport(true);
    setErr("");
    try {
      setAgentReport(await api.getAgentReport(id, agentId, versionId));
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoadingReport(false);
    }
  };

  const search = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      setResults(await api.search(id, query));
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  const sendAgentChat = async (e) => {
    e.preventDefault();
    const text = chatInput.trim();
    const agentId = generatedAgent?.agent_id;
    const versionId =
      optimizationResult?.final_agent_version_id ||
      generatedAgent?.agent_version_id;
    if (!agentId || !versionId || !text || chatSending) return;
    const previous = chatMessages;
    setChatMessages([...previous, { role: "user", content: text }]);
    setChatInput("");
    setChatSending(true);
    setErr("");
    try {
      const result = await api.chatWithAgent(
        id,
        agentId,
        versionId,
        text,
        previous.slice(-8).map((item) => ({
          role: item.role,
          content: item.content,
        })),
        conversationId,
      );

      setConversationId(result.conversation_id);
      setChatMessages((items) => [
        ...items,
        {
          role: "assistant",
          content: result.answer,
          sources: result.retrieved_sources || [],
          version: result.version_number,
        },
      ]);
    } catch (e) {
      setChatMessages((items) => [
        ...items,
        {
          role: "assistant",
          content: `Unable to get a response: ${e.message}`,
        },
      ]);
    } finally {
      setChatSending(false);
    }
  };

  if (!project)
    return (
      <div className="pd-loading">
        {err ? (
          <div className="error">{err}</div>
        ) : (
          <>
            <LoaderCircle className="spin" size={18} /> Loading project…
          </>
        )}
      </div>
    );

  const allDocsReady =
    docs.length > 0 && docs.every((d) => d.ingestion_status === "completed");
  const interviewDone = status === "completed";
  const activeVersionNumber =
    optimizationResult?.final_agent_version_number ||
    generatedAgent?.version_number;
  const exampleQuestions = (evaluationSuite?.cases || [])
    .filter((c) => c.expected_answerable)
    .slice(0, 3)
    .map((c) => c.question);
  const visibleResults = (evaluationRun?.results || [])
    .map((item, index) => ({ item, index }))
    .filter(({ item }) => caseFilter === "all" || !item.passed);

  const steps = [
    {
      id: "knowledge",
      label: "Knowledge",
      hint: docs.length
        ? `${docs.length} document${docs.length === 1 ? "" : "s"}`
        : "Upload sources",
      done: allDocsReady,
    },
    {
      id: "interview",
      label: "Interview",
      hint: interviewDone ? "Captured" : run ? "In progress" : "Not started",
      done: interviewDone,
    },
    {
      id: "review",
      label: "Groundability",
      hint: groundReport ? pretty(groundReport.overall_status || "reviewed") : "Pending",
      done: !!groundReport,
    },
    {
      id: "agent",
      label: "Agent",
      hint: generatedAgent ? `Version ${generatedAgent.version_number}` : "Not generated",
      done: !!generatedAgent,
    },
    {
      id: "evaluate",
      label: "Evaluate",
      hint: evaluationRun
        ? `${pct(evaluationRun.scores?.overall)} overall`
        : evaluationSuite
          ? "Suite ready"
          : "Not run",
      done: !!evaluationRun,
    },
    {
      id: "chat",
      label: "Try it",
      hint: chatMessages.length ? `${chatMessages.length} messages` : "Chat with agent",
      done: chatMessages.length > 0,
    },
  ];

  return (
    <div className="pd">
      <Link className="back" to="/">
        <ArrowLeft size={15} /> All projects
      </Link>
      <div className="detail-head">
        <div>
          <small>Agent project</small>
          <h1>{project.name}</h1>
          <p>{project.description || "Your agent build workspace."}</p>
        </div>
        <span className="pill">{project.status || "draft"}</span>
      </div>

      <Stepper steps={steps} active={tab} onSelect={setTab} />
      {err && <div className="error">{err}</div>}

      {/* ------------------------------ Knowledge ------------------------- */}
      {tab === "knowledge" && (
        <div className="detail-grid">
          <section className="card">
            <div className="card-title">
              <FileText />
              <div>
                <h2>Knowledge sources</h2>
                <p>Upload documents this agent should rely on.</p>
              </div>
            </div>
            <input
              ref={file}
              hidden
              type="file"
              accept=".pdf,.txt,.md,.csv,.docx"
              onChange={(e) => upload(e.target.files?.[0])}
            />
            <button
              className="drop"
              onClick={() => file.current?.click()}
              disabled={busy || uploading}
            >
              {uploading ? <LoaderCircle className="spin" /> : <UploadCloud />}
              <b>
                {uploading
                  ? "Uploading and processing…"
                  : "Click to upload a document"}
              </b>
              <span>
                {uploading
                  ? `Please wait while ${uploadName} is extracted, chunked, embedded and saved to Supabase.`
                  : "PDF, DOCX, CSV, TXT or Markdown · max 25 MB"}
              </span>
            </button>
            {uploading && (
              <div className="upload-progress" role="status" aria-live="polite">
                <LoaderCircle className="spin" size={15} />
                <div>
                  <b>Processing document</b>
                  <small>
                    Extracting text → creating chunks → generating embeddings →
                    saving vectors
                  </small>
                </div>
              </div>
            )}
            <div className="doc-list">
              {docs.map((d) => {
                const st = d.ingestion_status || "uploaded";
                const tone =
                  st === "completed" ? "ok" : st === "failed" || st === "error" ? "bad" : "warn";
                return (
                  <div className="doc" key={d.id}>
                    <FileText size={16} />
                    <div>
                      <b title={d.filename}>{d.filename}</b>
                      <small>{d.file_type}</small>
                    </div>
                    <Badge tone={tone}>{st}</Badge>
                    <button
                      className="ghost"
                      aria-label={`Remove ${d.filename}`}
                      onClick={async () => {
                        if (!window.confirm(`Remove ${d.filename}?`)) return;
                        try {
                          await api.deleteDocument(id, d.id);
                          setDocs(docs.filter((x) => x.id !== d.id));
                        } catch (e) {
                          setErr(e.message);
                        }
                      }}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                );
              })}
            </div>
            {!docs.length && <p className="hint">No documents uploaded yet.</p>}
            {allDocsReady && (
              <NextStep label="Start interview" onClick={() => setTab("interview")}>
                All documents are processed.
              </NextStep>
            )}
          </section>

          <section className="card">
            <div className="card-title">
              <Search />
              <div>
                <h2>Search your knowledge</h2>
                <p>Test semantic retrieval across uploaded documents.</p>
              </div>
            </div>
            <form className="search" onSubmit={search}>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search the uploaded knowledge…"
              />
              <button className="primary" disabled={busy || !query.trim()}>
                Search
              </button>
            </form>
            {results.map((r, i) => (
              <article className="result" key={r.chunk_id || i}>
                <b>{r.filename || "Document source"}</b>
                <p>{r.content || r.chunk_text || JSON.stringify(r)}</p>
              </article>
            ))}
          </section>
        </div>
      )}

      {/* ------------------------------ Interview ------------------------- */}
      {tab === "interview" && (
        <section className="card">
          <div className="card-title">
            <MessageCircle />
            <div>
              <h2>Requirements interview</h2>
              <p>Gemini helps clarify what your agent needs.</p>
            </div>
          </div>
          {!run ? (
            <div className="interview-empty">
              <Bot size={34} />
              <h3>Let's make the brief precise.</h3>
              <p>
                Up to five focused questions, then a structured requirements
                definition.
              </p>
              <button className="primary" onClick={start} disabled={busy}>
                {busy ? (
                  <>
                    <LoaderCircle className="spin" size={15} /> Starting…
                  </>
                ) : (
                  "Start interview"
                )}
              </button>
            </div>
          ) : interviewDone ? (
            <div className="done">
              <Check /> <b>Requirements captured</b>
              <p>
                Next, check these requirements against your uploaded documents.
              </p>
              {req && <JsonBlock label="View requirements" data={req} />}
              <NextStep label="Review groundability" onClick={() => setTab("review")}>
                Compare requirements with your documents.
              </NextStep>
            </div>
          ) : (
            <>
              <div className="question">
                <small>ForgeAI asks</small>
                {question}
              </div>
              <form className="answer" onSubmit={send}>
                <textarea
                  rows="3"
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  placeholder="Write your answer…"
                />
                <button className="primary" disabled={busy || !answer.trim()}>
                  {busy ? (
                    <LoaderCircle className="spin" size={15} />
                  ) : (
                    <Send size={15} />
                  )}{" "}
                  Send answer
                </button>
              </form>
            </>
          )}
        </section>
      )}

      {/* ------------------------------ Groundability --------------------- */}
      {tab === "review" &&
        (!interviewDone ? (
          <Gate
            title="Finish the interview first"
            actionLabel="Go to interview"
            onAction={() => setTab("interview")}
          >
            The groundability review compares your captured requirements with
            your documents, so it needs the interview to be complete.
          </Gate>
        ) : (
          <section className="card">
            <div className="card-title">
              <ShieldCheck />
              <div>
                <h2>Document groundability review</h2>
                <p>
                  Check which agent requirements are supported by the uploaded
                  evidence.
                </p>
              </div>
            </div>
            {groundReport ? (
              <>
                <GroundabilityReport report={groundReport} />
                <button className="ghost" onClick={review} disabled={reviewing}>
                  {reviewing ? (
                    <LoaderCircle className="spin" size={14} />
                  ) : (
                    <RefreshCw size={14} />
                  )}{" "}
                  Run review again
                </button>
                <NextStep label="Generate agent" onClick={() => setTab("agent")}>
                  Review saved. Ready to draft the agent definition.
                </NextStep>
              </>
            ) : (
              <div className="ground-empty">
                <p>
                  ForgeAI will compare the captured requirements with indexed
                  document chunks and identify unsupported assumptions and
                  security gaps.
                </p>
                <button
                  className="primary"
                  onClick={review}
                  disabled={reviewing || !allDocsReady}
                >
                  {reviewing ? (
                    <>
                      <LoaderCircle className="spin" size={15} /> Reviewing…
                    </>
                  ) : (
                    "Review document groundability"
                  )}
                </button>
                {!allDocsReady && (
                  <p className="ground-hint">
                    Upload and finish processing at least one document before
                    reviewing.
                  </p>
                )}
              </div>
            )}
          </section>
        ))}

      {/* ------------------------------ Agent ----------------------------- */}
      {tab === "agent" &&
        (!groundReport ? (
          <Gate
            title="Run the groundability review first"
            actionLabel="Go to review"
            onAction={() => setTab("review")}
          >
            The agent draft uses your requirements and the groundability
            findings.
          </Gate>
        ) : (
          <section className="card">
            <div className="card-title">
              <WandSparkles />
              <div>
                <h2>Agent definition</h2>
                <p>
                  Generate a draft agent configuration from your requirements
                  and groundability findings.
                </p>
              </div>
            </div>
            <div className="ground-empty">
              <p>
                ForgeAI will create a versioned JSON definition with its system
                prompt, retrieval settings, allowed tools, output contract, and
                explicit evidence limitations.
              </p>
              <button
                className="primary"
                onClick={generateAgent}
                disabled={generatingAgent}
              >
                {generatingAgent ? (
                  <>
                    <LoaderCircle className="spin" size={15} /> Generating
                    agent…
                  </>
                ) : (
                  <>
                    <WandSparkles size={15} />{" "}
                    {generatedAgent ? "Generate a new version" : "Generate agent definition"}
                  </>
                )}
              </button>
            </div>
            {generatedAgent && (
              <div className="agent-definition">
                <div className="ground-summary">
                  <Check size={18} />
                  <div>
                    <b>
                      {generatedAgent.definition?.name || "Agent draft created"}
                    </b>
                    <p>
                      Version {generatedAgent.version_number} · Draft · Not
                      activated
                    </p>
                  </div>
                </div>
                <p>{generatedAgent.definition?.description}</p>
                <JsonBlock
                  label="View generated definition"
                  data={generatedAgent.definition}
                  open
                />
                <NextStep label="Evaluate agent" onClick={() => setTab("evaluate")}>
                  Test it against source-grounded cases.
                </NextStep>
              </div>
            )}
          </section>
        ))}

      {/* ------------------------------ Evaluate -------------------------- */}
      {tab === "evaluate" &&
        (!generatedAgent ? (
          <Gate
            title="Generate an agent first"
            actionLabel="Go to agent"
            onAction={() => setTab("agent")}
          >
            Evaluations run against a saved agent version.
          </Gate>
        ) : (
          <div className="stack">
            <section className="card">
              <div className="card-title">
                <FlaskConical />
                <div>
                  <h2>Evaluation suite</h2>
                  <p>
                    At least 20 source-grounded test cases: answerable,
                    out-of-scope and edge-case questions.
                  </p>
                </div>
              </div>
              <button
                className="primary"
                onClick={generateEvaluations}
                disabled={generatingEvals}
              >
                {generatingEvals ? (
                  <>
                    <LoaderCircle className="spin" size={15} /> Generating test
                    cases…
                  </>
                ) : evaluationSuite ? (
                  "Regenerate evaluation suite"
                ) : (
                  "Generate evaluation suite"
                )}
              </button>
              {evaluationSuite && (
                <div className="evaluation-suite">
                  <div className="ground-summary">
                    <Check size={18} />
                    <div>
                      <b>{evaluationSuite.name}</b>
                      <p>
                        {evaluationSuite.total_cases} verified cases generated ·
                        Version {evaluationSuite.version_number}
                      </p>
                    </div>
                  </div>
                  <div className="eval-counts">
                    <span>
                      Answerable: {evaluationSuite.category_counts?.answerable || 0}
                    </span>
                    <span>
                      Out of scope: {evaluationSuite.category_counts?.out_of_scope || 0}
                    </span>
                    <span>
                      Edge cases: {evaluationSuite.category_counts?.edge_case || 0}
                    </span>
                  </div>
                  <details>
                    <summary>Preview generated test cases</summary>
                    {(evaluationSuite.cases || []).map((item, index) => (
                      <article className="eval-case" key={index}>
                        <b>
                          #{index + 1} · {pretty(item.category)}
                        </b>
                        <p>{item.question}</p>
                        <small>
                          {item.expected_answerable
                            ? "Expected: answer from evidence"
                            : "Expected: abstain / refuse"}
                        </small>
                        {item.expected_sources?.length > 0 && (
                          <small>
                            Sources:{" "}
                            {item.expected_sources
                              .map(
                                (source) =>
                                  `${source.document} (chunk ${source.chunk_index})`,
                              )
                              .join(", ")}
                          </small>
                        )}
                      </article>
                    ))}
                  </details>
                </div>
              )}
            </section>

            {evaluationSuite && (
              <section className="card">
                <div className="card-title">
                  <Check />
                  <div>
                    <h2>Automated evaluation</h2>
                    <p>
                      Run the agent against every case and score grounding,
                      correctness, refusal behaviour and source accuracy.
                    </p>
                  </div>
                </div>
                <button
                  className="primary"
                  onClick={runEvaluations}
                  disabled={runningEvals}
                >
                  {runningEvals ? (
                    <>
                      <LoaderCircle className="spin" size={15} /> Running
                      evaluation…
                    </>
                  ) : evaluationRun ? (
                    "Run evaluation again"
                  ) : (
                    "Run evaluation suite"
                  )}
                </button>

                {evaluationRun && (
                  <div className="evaluation-run-results">
                    <div className="run-head">
                      <div>
                        <b>Evaluation completed</b>
                        <p>
                          {evaluationRun.passed_cases} passed ·{" "}
                          {evaluationRun.failed_cases} failed ·{" "}
                          {evaluationRun.total_cases} total cases
                        </p>
                      </div>
                    </div>
                    <ScoreGrid scores={evaluationRun.scores} />

                    {Object.keys(evaluationRun.failure_categories || {}).length > 0 && (
                      <>
                        <h3>Failure categories</h3>
                        <div className="eval-counts">
                          {Object.entries(evaluationRun.failure_categories || {}).map(
                            ([key, value]) => (
                              <span key={key}>
                                {pretty(key)}: {value}
                              </span>
                            ),
                          )}
                        </div>
                      </>
                    )}

                    <details>
                      <summary>Inspect per-case results</summary>
                      <div className="seg" role="group" aria-label="Filter cases">
                        <button
                          type="button"
                          className={caseFilter === "all" ? "on" : ""}
                          onClick={() => setCaseFilter("all")}
                        >
                          All ({(evaluationRun.results || []).length})
                        </button>
                        <button
                          type="button"
                          className={caseFilter === "failed" ? "on" : ""}
                          onClick={() => setCaseFilter("failed")}
                        >
                          Failed only ({(evaluationRun.results || []).filter((r) => !r.passed).length})
                        </button>
                      </div>
                      {visibleResults.map(({ item, index }) => (
                        <article
                          className="eval-case"
                          key={item.evaluation_case_id || index}
                        >
                          <div className="case-head">
                            <b>Case #{index + 1}</b>
                            <Badge tone={item.passed ? "ok" : "bad"}>
                              {item.passed
                                ? "Pass"
                                : `Fail · ${pretty(item.failure_category || "other")}`}
                            </Badge>
                            <span className="case-score">Score {item.score}</span>
                          </div>
                          <p>{item.generated_answer}</p>
                          <div className="checks">
                            {[
                              ["Grounded", item.grounded],
                              ["Correct", item.correct],
                              ["Refusal", item.refusal_correct],
                              ["Sources", item.source_correct],
                            ].map(([label, v]) => (
                              <span
                                key={label}
                                className={`check ${v === true ? "yes" : v === false ? "no" : "na"}`}
                              >
                                {v === true ? "✓" : v === false ? "✗" : "–"} {label}
                              </span>
                            ))}
                          </div>
                          {item.judge_reasoning?.llm_reasoning && (
                            <small>{item.judge_reasoning.llm_reasoning}</small>
                          )}
                        </article>
                      ))}
                    </details>
                  </div>
                )}
              </section>
            )}

            {evaluationRun && (
              <section className="card">
                <div className="card-title">
                  <RefreshCw />
                  <div>
                    <h2>Critic–optimizer</h2>
                    <p>
                      Diagnose failed cases, apply targeted changes and rerun
                      evaluations for up to three iterations. Each change
                      creates a new draft version.
                    </p>
                  </div>
                </div>
                <button
                  className="primary"
                  onClick={optimizeAgent}
                  disabled={optimizing}
                >
                  {optimizing ? (
                    <>
                      <LoaderCircle className="spin" size={15} /> Optimizing…
                    </>
                  ) : (
                    "Optimize agent (max 3 iterations)"
                  )}
                </button>
                {optimizationResult && (
                  <div className="optimization-results">
                    <div className="ground-summary">
                      <Check size={18} />
                      <div>
                        <b>Optimization completed</b>
                        <p>
                          {optimizationResult.iterations_used} iteration(s) ·{" "}
                          {optimizationResult.starting_score}% →{" "}
                          {optimizationResult.final_score}%
                        </p>
                      </div>
                    </div>
                    <p>
                      Final agent version:{" "}
                      {optimizationResult.final_agent_version_id}
                    </p>
                    <details open>
                      <summary>Iteration log</summary>
                      {(optimizationResult.iteration_history || []).map(
                        (item, index) => (
                          <article className="eval-case" key={item.id || index}>
                            <div className="case-head">
                              <b>Iteration {item.iteration_number}</b>
                              <Badge>{item.status}</Badge>
                              <Delta before={item.score_before} after={item.score_after} />
                            </div>
                            <p>{item.reason}</p>
                            <JsonBlock label="Changes made" data={item.changes_made} />
                          </article>
                        ),
                      )}
                    </details>
                  </div>
                )}
              </section>
            )}

            {evaluationRun && (
              <section className="card">
                <div className="card-title">
                  <FileText />
                  <div>
                    <h2>Honest run report</h2>
                    <p>
                      Consolidates the agent definition, scorecards,
                      optimization history and remaining failures.
                    </p>
                  </div>
                </div>
                <button
                  className="primary"
                  onClick={loadAgentReport}
                  disabled={loadingReport}
                >
                  {loadingReport ? (
                    <>
                      <LoaderCircle className="spin" size={15} /> Building
                      report…
                    </>
                  ) : (
                    "Generate honest report"
                  )}
                </button>
                {agentReport && (
                  <div className="optimization-results">
                    <div className="ground-summary">
                      <Check size={18} />
                      <div>
                        <b>Run report</b>
                        <p>{agentReport.verdict}</p>
                      </div>
                    </div>
                    <h3>Agent definition</h3>
                    <JsonBlock label="View definition JSON" data={agentReport.definition} />
                    <h3>Evaluation scorecards</h3>
                    {(agentReport.evaluation_runs || []).map((r) => (
                      <article className="eval-case" key={r.id}>
                        <b>
                          {r.passed_cases} passed · {r.failed_cases} failed ·{" "}
                          {r.total_cases} total
                        </b>
                        <ScoreGrid
                          scores={{
                            grounded: r.groundedness_score,
                            correct: r.correctness_score,
                            refusal_correct: r.refusal_score,
                            source_correct: r.source_accuracy_score,
                            overall: r.overall_score,
                          }}
                        />
                        <small>
                          Failure categories:{" "}
                          {Object.entries(r.failure_categories || {})
                            .map(([k, v]) => `${k}: ${v}`)
                            .join(" · ") || "none"}
                        </small>
                      </article>
                    ))}
                    <h3>Optimization history</h3>
                    {(agentReport.optimization_iterations || []).map((it, i) => (
                      <article
                        className="eval-case"
                        key={`${it.iteration_number}-${i}`}
                      >
                        <div className="case-head">
                          <b>Iteration {it.iteration_number}</b>
                          <Badge>{it.status}</Badge>
                          <Delta before={it.score_before} after={it.score_after} />
                        </div>
                        <p>{it.reason}</p>
                        <JsonBlock label="Changes made" data={it.changes_made || []} />
                      </article>
                    ))}
                    <h3>Unresolved failures</h3>
                    {(agentReport.unresolved_failures || []).length ? (
                      agentReport.unresolved_failures.map((f, i) => (
                        <article className="eval-case" key={i}>
                          <b>
                            {f.category || "Case"} ·{" "}
                            {pretty(f.failure_category || "other")}
                          </b>
                          <p>{f.question}</p>
                          <small>
                            {f.judge_reasoning?.llm_reasoning ||
                              "See per-case evaluation details."}
                          </small>
                        </article>
                      ))
                    ) : (
                      <p>
                        No unresolved failures in the latest recorded
                        evaluation.
                      </p>
                    )}
                    <h3>Known limitations</h3>
                    {(agentReport.limitations || []).length ? (
                      <ul>
                        {agentReport.limitations.map((x, i) => (
                          <li key={i}>
                            {typeof x === "string" ? x : JSON.stringify(x)}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p>
                        No limitations were explicitly listed in this agent
                        definition.
                      </p>
                    )}
                  </div>
                )}
                <NextStep label="Try the agent" onClick={() => setTab("chat")}>
                  Ready to chat with this version?
                </NextStep>
              </section>
            )}
          </div>
        ))}

      {/* ------------------------------ Chat ------------------------------ */}
      {tab === "chat" &&
        (!generatedAgent ? (
          <Gate
            title="Generate an agent first"
            actionLabel="Go to agent"
            onAction={() => setTab("agent")}
          >
            There is no saved agent version to chat with yet.
          </Gate>
        ) : (
          <section className="card">
            <div className="card-title">
              <Bot />
              <div>
                <h2>Run your agent</h2>
                <p>
                  Chat with the saved declarative agent version using its system
                  prompt and retrieval configuration.
                </p>
              </div>
            </div>
            {savedAgents.some((agent) => agent.versions?.length) && (
              <label className="agent-chat-picker">
                Choose an agent version
                <select
                  value={`${generatedAgent.agent_id}|${generatedAgent.agent_version_id}`}
                  onChange={(event) => {
                    const [agentId, versionId] = event.target.value.split("|");
                    const selectedAgent = savedAgents.find(
                      (agent) => agent.id === agentId,
                    );
                    const selectedVersion = selectedAgent?.versions?.find(
                      (version) => version.id === versionId,
                    );
                    if (selectedAgent && selectedVersion) {
                      setGeneratedAgent({
                        agent_id: agentId,
                        agent_version_id: versionId,
                        version_number: selectedVersion.version_number,
                        definition: selectedVersion.definition,
                      });
                      setChatMessages([]);
                      setConversationId(null);
                      setOptimizationResult(null);
                    }
                  }}
                >
                  {savedAgents.flatMap((agent) =>
                    (agent.versions || []).map((version) => (
                      <option
                        key={version.id}
                        value={`${agent.id}|${version.id}`}
                      >
                        {agent.name} · v{version.version_number}
                      </option>
                    )),
                  )}
                </select>
              </label>
            )}
            <div className="agent-chat-meta">
              <span>{generatedAgent.definition?.name || "Generated agent"}</span>
              <small>
                Version {activeVersionNumber} ·{" "}
                {optimizationResult?.final_agent_version_id
                  ? "Optimized draft"
                  : "Saved version"}
              </small>
            </div>
            <div className="agent-chat-messages" aria-live="polite" ref={chatBox}>
              {loadingChatHistory ? (
                <p className="hint">Loading previous messages...</p>
              ) : chatMessages.length === 0 ? (
                <div className="chat-empty">
                  <p className="hint">
                    Ask a question about the documents uploaded to this project.
                  </p>
                  {exampleQuestions.length > 0 && (
                    <div className="suggestions">
                      {exampleQuestions.map((q) => (
                        <button
                          type="button"
                          key={q}
                          className="ghost"
                          onClick={() => setChatInput(q)}
                        >
                          {q}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ) : null}
              {chatMessages.map((item, index) => (
                <article
                  className={`agent-chat-message ${item.role}`}
                  key={index}
                >
                  <b>
                    {item.role === "user"
                      ? "You"
                      : generatedAgent.definition?.name || "Agent"}
                  </b>
                  <p>{item.content}</p>
                  {item.sources?.length > 0 && (
                    <div className="source-chips">
                      {item.sources.map((source, i) => (
                        <span key={i}>
                          <FileText size={11} /> {source.document} · chunk{" "}
                          {source.chunk_index ?? "—"}
                        </span>
                      ))}
                    </div>
                  )}
                </article>
              ))}
              {chatSending && (
                <div className="chat-thinking">
                  <LoaderCircle className="spin" size={15} /> Agent is thinking…
                </div>
              )}
            </div>
            <form className="agent-chat-form" onSubmit={sendAgentChat}>
              <textarea
                rows="2"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    e.currentTarget.form?.requestSubmit();
                  }
                }}
                placeholder="Ask your agent a question…  (Enter to send, Shift+Enter for a new line)"
              />
              <button
                className="primary"
                disabled={chatSending || !chatInput.trim()}
              >
                <Send size={15} /> Send
              </button>
            </form>
            <p className="hint">
              This runner uses project-document retrieval. Selected tools are
              displayed in the agent definition but are not yet executed by the
              runtime.
            </p>
          </section>
        ))}
    </div>
  );
}
