import { ReactNode } from "react";

// Small controlled form controls shared by the Profile sections.

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="field">
      <label>{label}</label>
      {hint && <span className="muted small">{hint}</span>}
      {children}
    </div>
  );
}

export function TextField({ label, hint, value, onChange, placeholder }: {
  label: string; hint?: string; value: string; onChange: (value: string) => void; placeholder?: string;
}) {
  return (
    <Field label={label} hint={hint}>
      <input className="text-input" value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}

export function TextArea({ label, hint, value, onChange, rows = 3, placeholder }: {
  label: string; hint?: string; value: string; onChange: (value: string) => void; rows?: number; placeholder?: string;
}) {
  return (
    <Field label={label} hint={hint}>
      <textarea className="description-input" rows={rows} value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}

export function NumberField({ label, hint, value, onChange }: {
  label: string; hint?: string; value: number | null; onChange: (value: number | null) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      <input
        className="text-input"
        type="number"
        min={0}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value === "" ? null : Math.max(0, Number(e.target.value)))}
      />
    </Field>
  );
}

export function SelectField({ label, hint, value, options, onChange }: {
  label: string; hint?: string; value: string; options: readonly string[]; onChange: (value: string) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      <select className="text-input" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Not set</option>
        {options.map((option) => (
          <option key={option} value={option}>{option}</option>
        ))}
      </select>
    </Field>
  );
}

// Pick any number of fixed options (company stage, size...).
export function MultiToggle({ label, options, values, onChange }: {
  label: string; options: readonly string[]; values: string[]; onChange: (values: string[]) => void;
}) {
  return (
    <Field label={label}>
      <div className="toggle-row">
        {options.map((option) => {
          const on = values.includes(option);
          return (
            <button
              key={option}
              type="button"
              aria-pressed={on}
              className={`toggle ${on ? "on" : ""}`}
              onClick={() => onChange(on ? values.filter((v) => v !== option) : [...values, option])}
            >
              {option}
            </button>
          );
        })}
      </div>
    </Field>
  );
}

// 1-10 weight. ``null`` means "not decided yet" and is shown dimmed; moving the slider sets it.
export function Slider({ label, value, onChange }: {
  label: string; value: number | null; onChange: (value: number | null) => void;
}) {
  return (
    <div className={`slider ${value === null ? "unset" : ""}`}>
      <span className="slider-label">{label}</span>
      <input type="range" min={1} max={10} value={value ?? 5} aria-label={label} onChange={(e) => onChange(Number(e.target.value))} />
      <span className="slider-value">{value ?? "–"}</span>
      {value !== null ? (
        <button type="button" className="slider-clear" aria-label={`Clear ${label}`} onClick={() => onChange(null)}>×</button>
      ) : (
        <span className="slider-clear" />
      )}
    </div>
  );
}
