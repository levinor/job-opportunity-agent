import { FormEvent, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useStats } from "../stats";
import { useSync } from "../syncStatus";
import { SyncBanner } from "./SyncBanner";

const NAV = [
  { to: "/", label: "Dashboard", icon: "◧", end: true },
  { to: "/rankings", label: "Job Rankings", icon: "≣" },
  { to: "/pipeline", label: "Job Pipeline", icon: "▥" },
  { to: "/offers", label: "Offers", icon: "✦" },
  { to: "/learning", label: "Feedback Learning", icon: "∿" },
  { to: "/profile", label: "Profile", icon: "◍" },
  { to: "/settings", label: "Settings", icon: "⚙" },
];

// Persistent shell: fixed sidebar + header with global stats and search.
// Only the <Outlet /> area changes when navigating.
export function Layout() {
  const { stats } = useStats();
  const { status, syncNow, repairLinks } = useSync();
  const syncing = status?.state === "running";
  const navigate = useNavigate();
  const [query, setQuery] = useState("");

  function search(event: FormEvent) {
    event.preventDefault();
    navigate(query.trim() ? `/rankings?q=${encodeURIComponent(query.trim())}` : "/rankings");
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">AI Career Assistant</div>
        <nav>
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="main">
        <header className="topbar">
          <form onSubmit={search} className="search">
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search jobs, companies, locations..." aria-label="Global search" />
          </form>
          <div className="topbar-stats">
            <span title="Jobs tracked">
              <strong>{stats?.total ?? "-"}</strong> jobs
            </span>
            <span title="Score 75 or more">
              <strong>{stats?.strong_matches ?? "-"}</strong> strong
            </span>
            <span title="Not rated yet">
              <strong>{stats?.unrated ?? "-"}</strong> to rate
            </span>
            <span>
              👍 <strong>{stats?.liked ?? "-"}</strong>
            </span>
            <span>
              👎 <strong>{stats?.disliked ?? "-"}</strong>
            </span>
            <span title="Applied or interviewing">
              <strong>{stats?.active_applications ?? "-"}</strong> active
            </span>
          </div>
          <button
            type="button"
            className="button sync-button"
            onClick={syncNow}
            disabled={syncing}
            title="Check Gmail for new job emails"
          >
            {syncing ? "Syncing..." : "↻ Sync now"}
          </button>
          <button
            type="button"
            className="button"
            onClick={repairLinks}
            disabled={syncing}
            title="Search Gmail for missing job URLs"
          >
            Repair links
          </button>
        </header>
        <main className="content">
          <SyncBanner />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
