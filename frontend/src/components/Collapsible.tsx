import { ReactNode, useState } from "react";

// Collapsible card used to group the Profile sections instead of one giant page.
export function Collapsible({ title, badge, defaultOpen = false, children }: {
  title: string;
  badge?: ReactNode;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className={`card collapsible ${open ? "open" : ""}`}>
      <button type="button" className="collapsible-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="chevron">{open ? "▾" : "▸"}</span>
        <h2>{title}</h2>
        {badge}
      </button>
      {open && <div className="collapsible-body">{children}</div>}
    </section>
  );
}
