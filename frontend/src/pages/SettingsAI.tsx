import { useEffect, useState } from "react";
import { api, useApi } from "../api";
import { Badge, Card, ErrorBox, Loading } from "../components/ui";

// Mirrors GET/PUT /api/ai/settings. Providers, presets and models all come from the
// backend, so a new provider needs no change here.
interface AISettings {
  provider: string;
  model: string;
  preset: string | null;
  temperature: number;
  max_tokens: number;
  presets: Record<string, Record<string, string>>;
}

interface ProviderInfo {
  name: string;
  label: string;
  available: boolean;
  configured: boolean;
  preset_models: Record<string, string>;
}

interface AIOverview {
  settings: AISettings;
  resolved: { provider: string; model: string; preset: string | null };
  presets: string[];
  providers: ProviderInfo[];
}

interface ModelsResponse {
  provider: string;
  models: string[];
  error: string | null;
}

const titleCase = (value: string) => value.charAt(0).toUpperCase() + value.slice(1);

export function SettingsAI() {
  const { data, error, reload } = useApi<AIOverview>("/api/ai/settings");
  const [draft, setDraft] = useState<AISettings | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [modelsVersion, setModelsVersion] = useState(0);
  const [status, setStatus] = useState<"idle" | "saving" | "saved">("idle");
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (data) setDraft(data.settings);
  }, [data]);

  const provider = draft?.provider;
  useEffect(() => {
    if (!provider) return;
    let cancelled = false;
    setModels(null);
    api<ModelsResponse>(`/api/ai/models?provider=${encodeURIComponent(provider)}`)
      .then((result) => !cancelled && setModels(result))
      .catch((reason: Error) => !cancelled && setModels({ provider, models: [], error: reason.message }));
    return () => {
      cancelled = true;
    };
  }, [provider, modelsVersion]);

  if (error) return <ErrorBox message={error} />;
  if (!data || !draft) return <Loading />;

  const info = data.providers.find((item) => item.name === draft.provider);
  const update = (patch: Partial<AISettings>) => {
    setStatus("idle");
    setDraft({ ...draft, ...patch });
  };
  const presetModels = { ...(info?.preset_models ?? {}), ...(draft.presets[draft.provider] ?? {}) };
  const modelOptions = (current: string) =>
    models && current && !models.models.includes(current) ? [current, ...models.models] : (models?.models ?? []);

  const setPresetModel = (preset: string, model: string) =>
    update({ presets: { ...draft.presets, [draft.provider]: { ...(draft.presets[draft.provider] ?? {}), [preset]: model } } });

  const changeProvider = (name: string) => {
    const next = data.providers.find((item) => item.name === name);
    update({ provider: name, model: "", preset: Object.keys(next?.preset_models ?? {}).length ? "balanced" : null });
  };

  const save = async () => {
    setStatus("saving");
    setSaveError(null);
    try {
      await api("/api/ai/settings", { method: "PUT", body: JSON.stringify(draft) });
      setStatus("saved");
      reload();
    } catch (reason) {
      setSaveError((reason as Error).message);
      setStatus("idle");
    }
  };

  const effectiveModel = draft.preset ? presetModels[draft.preset] : draft.model;

  return (
    <div className="stack">
      <Card title="Provider">
        <div className="field">
          <label htmlFor="ai-provider">AI provider</label>
          <select id="ai-provider" className="select" value={draft.provider} onChange={(event) => changeProvider(event.target.value)}>
            {data.providers.map((item) => (
              <option key={item.name} value={item.name} disabled={!item.available}>
                {item.label}
              </option>
            ))}
          </select>
          <p className="muted small">
            {info?.configured ? <Badge tone="good">credentials found</Badge> : <Badge tone="warn">not configured</Badge>}{" "}
            API keys are read from <code>.env</code>; they are never stored in the database or shown here.
          </p>
        </div>
      </Card>

      <Card title="Model quality">
        <div className="preset-grid">
          {data.presets.map((preset) => (
            <button
              key={preset}
              type="button"
              className={`preset ${draft.preset === preset ? "selected" : ""}`}
              onClick={() => update({ preset })}
              disabled={!presetModels[preset]}
            >
              <strong>{titleCase(preset)}</strong>
              <code>{presetModels[preset] ?? "—"}</code>
            </button>
          ))}
          <button type="button" className={`preset ${draft.preset === null ? "selected" : ""}`} onClick={() => update({ preset: null })}>
            <strong>Custom</strong>
            <code>{draft.model || "choose below"}</code>
          </button>
        </div>
        <p className="muted small">
          In use: <code>{effectiveModel || "—"}</code>. Each preset maps to a model you can change under Advanced.
        </p>
      </Card>

      <Card
        title="Advanced"
        actions={
          <button type="button" className="button ghost" onClick={() => setModelsVersion((value) => value + 1)}>
            Refresh models
          </button>
        }
      >
        {models === null && <p className="muted">Loading available models…</p>}
        {models?.error && <p className="error-box">Could not load models: {models.error}. You can still type a model id.</p>}

        <div className="field">
          <label htmlFor="ai-model">Manual model (used with “Custom”)</label>
          <select id="ai-model" className="select" value={draft.model} onChange={(event) => update({ model: event.target.value, preset: null })}>
            <option value="">— select a model —</option>
            {modelOptions(draft.model).map((id) => (
              <option key={id} value={id}>{id}</option>
            ))}
          </select>
          <input
            className="input"
            placeholder="…or type any model id"
            value={draft.model}
            onChange={(event) => update({ model: event.target.value, preset: null })}
          />
        </div>

        <h3 className="subhead">Preset → model mapping</h3>
        <div className="grid-3">
          {data.presets.map((preset) => (
            <div className="field" key={preset}>
              <label htmlFor={`preset-${preset}`}>{titleCase(preset)}</label>
              <select id={`preset-${preset}`} className="select" value={presetModels[preset] ?? ""} onChange={(event) => setPresetModel(preset, event.target.value)}>
                <option value="">— none —</option>
                {modelOptions(presetModels[preset] ?? "").map((id) => (
                  <option key={id} value={id}>{id}</option>
                ))}
              </select>
            </div>
          ))}
        </div>

        <div className="grid-2">
          <div className="field">
            <label htmlFor="ai-temperature">Temperature (0–2)</label>
            <input
              id="ai-temperature"
              className="input"
              type="number"
              min={0}
              max={2}
              step={0.1}
              value={draft.temperature}
              onChange={(event) => update({ temperature: Number(event.target.value) })}
            />
            <p className="muted small">Reasoning models (e.g. gpt-5) ignore it.</p>
          </div>
          <div className="field">
            <label htmlFor="ai-max-tokens">Max tokens</label>
            <input
              id="ai-max-tokens"
              className="input"
              type="number"
              min={256}
              max={64000}
              step={100}
              value={draft.max_tokens}
              onChange={(event) => update({ max_tokens: Number(event.target.value) })}
            />
          </div>
        </div>
      </Card>

      <div className="save-row">
        <button type="button" className="button primary" onClick={save} disabled={status === "saving"}>
          {status === "saving" ? "Saving…" : "Save AI settings"}
        </button>
        {status === "saved" && <span className="muted">Saved — the next evaluation uses {data.resolved.model}.</span>}
        {saveError && <span className="error-box">{saveError}</span>}
      </div>
    </div>
  );
}
