import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Plus, ArrowUpRight, Sparkles, RefreshCw } from "lucide-react";
import { api } from "../services/api";
export default function Dashboard() {
  const [items, setItems] = useState([]),
    [error, setError] = useState(""),
    [loading, L] = useState(true);
  const load = () => {
    L(true);
    api
      .projects()
      .then(setItems)
      .catch((e) => setError(e.message))
      .finally(() => L(false));
  };
  useEffect(load, []);
  return (
    <div>
      <div className="eyebrow">Your workspace</div>
      <div className="heading">
        <div>
          <h1>
            Build something <em>intelligent.</em>
          </h1>
          <p>
            Turn a business brief and trusted documents into a dependable AI
            agent.
          </p>
        </div>
        <Link className="primary linkbtn" to="/projects/new">
          <Plus size={17} /> New agent project
        </Link>
      </div>
      <div className="hero">
        <div>
          <small>The agent factory</small>
          <h2>
            Good agents don't just answer.
            <br />
            <span>They know what they know.</span>
          </h2>
          <p>
            ForgeAI interviews you, grounds an agent in your documents, then
            tests and improves it before you put it to work.
          </p>
          <Link to="/projects/new">Start building</Link>
        </div>
        <div className="hero-icon">
          <Bot size={54} />
        </div>
      </div>
      <div className="section-title">
        <div>
          <h2>Your projects</h2>
          <p>Agent builds in progress and ready to continue.</p>
        </div>
        <button className="ghost" onClick={load}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      {loading ? (
        <p>Loading projects…</p>
      ) : items.length === 0 ? (
        <div className="empty">
          <Bot size={32} />
          <h3>Your first agent starts here</h3>
          <p>
            Create a project with a clear brief. ForgeAI will guide you through
            the rest.
          </p>
          <Link className="primary linkbtn" to="/projects/new">
            <Plus size={16} /> Create your first project
          </Link>
        </div>
      ) : (
        <div className="grid">
          {items.map((p) => (
            <Link className="project" to={`/projects/${p.id}`} key={p.id}>
              <div className="project-top">
                <Bot />
                <span>{p.status || "draft"}</span>
              </div>
              <h3>{p.name}</h3>
              <p>{p.description || p.original_brief}</p>
              <footer>
                {new Date(p.updated_at || p.created_at).toLocaleDateString()}{" "}
                <ArrowUpRight size={16} />
              </footer>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
