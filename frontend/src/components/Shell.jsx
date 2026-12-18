import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { Bot, LayoutDashboard, Plus, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import ThemeToggle from "../components/ThemeToggle";

export default function Shell() {
  const { user, logout } = useAuth(),
    nav = useNavigate();
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="mark">
            <Bot size={19} />
          </span>
          forge<span className="mint">ai</span>
        </div>
        <small>Workspace</small>
        <NavLink end to="/">
          <LayoutDashboard size={17} /> Overview
        </NavLink>
        <NavLink to="/projects/new">
          <Plus size={17} /> Build an agent
        </NavLink>
        <div className="profile">
          <b>{user?.full_name || "Workspace"}</b>
          <span>{user?.email}</span>
          <button
            className="ghost"
            onClick={() => {
              logout();
              nav("/login");
            }}
          >
            <LogOut size={15} /> Sign out
          </button>
        </div>
      </aside>
      <main>
        <header>
          Workspace / <b>Agent factory</b>
          <div className="header-actions">
            <span className="online">API workspace</span>
            <ThemeToggle />
          </div>
        </header>
        <section className="content">
          <Outlet />
        </section>
      </main>
    </div>
  );
}
