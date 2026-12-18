import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Bot, ArrowRight } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import ThemeToggle from "../components/ThemeToggle";
export default function Auth({ mode = "login" }) {
  const reg = mode === "register",
    { user, login, register } = useAuth(),
    nav = useNavigate(),
    [form, set] = useState({ full_name: "", email: "", password: "" }),
    [error, err] = useState(""),
    [busy, busySet] = useState(false);
  if (user) return <Navigate to="/" replace />;
  const change = (e) => set({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    err("");
    busySet(true);
    try {
      if (reg) await register(form);
      else await login({ email: form.email, password: form.password });
      nav("/");
    } catch (x) {
      err(x.message);
    } finally {
      busySet(false);
    }
  };
  return (
    <div className="auth">
      <div className="auth-art">
        <div className="brand">
          <span className="mark">
            <Bot />
          </span>
          forge<span className="mint">ai</span>
        </div>
        <div className="art-copy">
          <small>The agent factory</small>
          <h1>
            From a brief
            <br />
            to a <em>brilliant agent.</em>
          </h1>
          <p>
            Build AI agents that understand their sources, know their limits,
            and earn trust through evaluation.
          </p>
          <div className="orb">
            <Bot size={42} />
          </div>
        </div>
      </div>
      <div className="auth-form">
        <ThemeToggle />
        <div className="formbox">
          <small>Welcome {reg ? "aboard" : "back"}</small>
          <h2>{reg ? "Create your workspace" : "Sign in to ForgeAI"}</h2>
          <p>Build agents grounded in your own knowledge.</p>
          <form onSubmit={submit}>
            {reg && (
              <label>
                Full name
                <input
                  name="full_name"
                  value={form.full_name}
                  onChange={change}
                  required
                  minLength="2"
                  placeholder="Your name"
                />
              </label>
            )}
            <label>
              Email address
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={change}
                required
                placeholder="you@company.com"
              />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                value={form.password}
                onChange={change}
                required
                minLength="8"
                placeholder="At least 8 characters"
              />
            </label>
            {error && <div className="error">{error}</div>}
            <button className="primary" disabled={busy}>
              {busy ? "Please wait" : reg ? "Create account" : "Sign in"}{" "}
              <ArrowRight size={16} />
            </button>
          </form>
          <div className="switch">
            {reg ? "Already have an account?" : "New to ForgeAI?"}{" "}
            <Link to={reg ? "/login" : "/register"}>
              {reg ? "Sign in" : "Create account"}
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
