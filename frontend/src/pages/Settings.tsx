import { NavLink, Outlet } from "react-router-dom";
import { useApi } from "../api";
import { Badge, Card, ErrorBox, Loading, PageHeader } from "../components/ui";

interface SettingsData {
  database: string;
  score_weights: { professional: number; location: number; career: number; preference: number };
  ai_provider: string;
  ai_model: string;
  sync: { state: string; message: string };
}

// Settings shell: tabs on top, the selected section (General / AI) below.
export function Settings() {
  return (
    <>
      <PageHeader title="Settings" subtitle="General information and AI configuration." />
      <nav className="tabs">
        <NavLink to="/settings" end className={({ isActive }) => (isActive ? "tab active" : "tab")}>
          General
        </NavLink>
        <NavLink to="/settings/ai" className={({ isActive }) => (isActive ? "tab active" : "tab")}>
          AI
        </NavLink>
        <NavLink to="/settings/diagnostics" className={({ isActive }) => (isActive ? "tab active" : "tab")}>
          Diagnostics
        </NavLink>
      </nav>
      <Outlet />
    </>
  );
}

export function SettingsGeneral() {
  const { data, error } = useApi<SettingsData>("/api/settings");
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;

  return (
    <div className="grid-2">
      <Card title="Scoring">
        <p>
          final score = {Math.round(data.score_weights.professional * 100)}% professional fit + {Math.round(data.score_weights.location * 100)}% location feasibility + {Math.round(data.score_weights.career * 100)}% career projection + {Math.round(data.score_weights.preference * 100)}% learned preferences
        </p>
        <p className="muted small">The preference score is learned from your 👍 / 👎 decisions.</p>
      </Card>
      <Card title="AI evaluation">
        <p>
          <Badge>{data.ai_provider}</Badge> <code>{data.ai_model}</code>
        </p>
        <p className="muted small">Change provider, model and quality in the AI tab.</p>
      </Card>
      <Card title="Data">
        <p>
          SQLite database: <code>{data.database}</code>
        </p>
      </Card>
      <Card title="Gmail sync">
        <Badge>{data.sync.state}</Badge> <span className="muted">{data.sync.message}</span>
      </Card>
    </div>
  );
}
