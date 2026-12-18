import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Bot } from "lucide-react";
import { api } from "../services/api";
export default function NewProject() {
  const [f, S] = useState({ name: "", description: "", original_brief: "" }),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    nav = useNavigate();
  const change = (e) => S({ ...f, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    E("");
    B(true);
    try {
      const p = await api.createProject(f);
      nav(`/projects/${p.id}`);
    } catch (x) {
      E(x.message);
    } finally {
      B(false);
    }
  };
  return (
    <div className="narrow">
      <Link className="back" to="/">
        {" "}
        <ArrowLeft size={15} /> All projects
      </Link>
      <small>New agent project</small>
      <h1>
        Let's define your <em>agent.</em>
      </h1>
      <p className="sub">
        Start with the outcome you want. ForgeAI will ask follow-up questions.
      </p>
      <form className="card form" onSubmit={submit}>
        <label>
          Project name
          <input
            name="name"
            value={f.name}
            onChange={change}
            required
            minLength="2"
            maxLength="120"
            placeholder="Employee Support Agent"
          />
        </label>
        <label>
          Short description <i>Optional</i>
          <input
            name="description"
            value={f.description}
            onChange={change}
            placeholder="What will this agent help people do?"
          />
        </label>
        <label>
          What should your agent do?
          <textarea
            name="original_brief"
            value={f.original_brief}
            onChange={change}
            required
            minLength="20"
            maxLength="12000"
            rows="7"
            placeholder="Describe the agent's purpose, intended users, questions it should answer, and actions it should take…"
          />
          <small>
            {f.original_brief.length}/12,000 characters · Minimum 20
          </small>
        </label>
        {error && <div className="error">{error}</div>}
        <div className="form-foot">
          <span>
            <Bot size={16} /> Refine your brief with an AI interview.
          </span>
          <button
            className="primary"
            disabled={busy || f.original_brief.trim().length < 20}
          >
            {busy ? "Creating…" : "Create project"} <ArrowRight size={16} />
          </button>
        </div>
      </form>
    </div>
  );
}
