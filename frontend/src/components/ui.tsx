import { ReactNode } from "react";
import { scoreTone } from "../format";

export function Card({ title, actions, children, className = "" }: {
  title?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-header">
          <h2>{title}</h2>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {actions}
    </div>
  );
}

export function Badge({ tone = "neutral", children }: { tone?: "neutral" | "good" | "bad" | "warn" | "info"; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function ScoreBadge({ score, label }: { score: number; label?: string }) {
  return (
    <span className={`score score-${scoreTone(score)}`} title={label}>
      {score}
    </span>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="stat">
      <span className="stat-value">{value}</span>
      <span className="stat-label">{label}</span>
      {hint && <span className="muted small">{hint}</span>}
    </div>
  );
}

export function Loading() {
  return <p className="muted">Loading...</p>;
}

export function ErrorBox({ message }: { message: string }) {
  return <div className="error-box">Something went wrong: {message}</div>;
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function NamedList({ items, tone = "good", empty = "No data yet" }: {
  items: { name: string; count: number }[];
  tone?: "good" | "bad";
  empty?: string;
}) {
  if (items.length === 0) return <EmptyState>{empty}</EmptyState>;
  return (
    <ul className="named-list">
      {items.map((item) => (
        <li key={item.name}>
          <span>{item.name}</span>
          <Badge tone={tone}>{item.count}</Badge>
        </li>
      ))}
    </ul>
  );
}
