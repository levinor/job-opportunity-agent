import { useEffect, useRef, useState } from "react";
import { api, useApi } from "../api";
import { Collapsible } from "../components/Collapsible";
import { HistorySection, LearningSection } from "../components/profile/LearningHistory";
import {
  MultiToggle, NumberField, SelectField, Slider, TextArea, TextField,
} from "../components/profile/fields";
import { TagListEditor } from "../components/TagListEditor";
import { Badge, ErrorBox, Loading, PageHeader } from "../components/ui";
import {
  CandidateProfile, COMPANY_SIZES, COMPANY_STAGES, Completeness, CurrentPosition, SENIORITIES, TIMELINES,
} from "../types";

const PRIORITY_KEYS: [string, string][] = [
  ["technical_impact", "Technical impact"],
  ["architecture_ownership", "Architecture ownership"],
  ["technical_leadership", "Technical leadership"],
  ["people_leadership", "People leadership"],
  ["mentoring", "Mentoring"],
  ["hands_on_coding", "Hands-on coding"],
  ["innovation", "Innovation"],
  ["business_influence", "Business influence"],
  ["compensation", "Compensation"],
  ["work_life_balance", "Work-life balance"],
  ["remote_flexibility", "Remote flexibility"],
];

function tone(percent: number) {
  return percent >= 80 ? "good" : percent >= 50 ? "warn" : "bad";
}

export function Profile() {
  const { data, error } = useApi<CandidateProfile>("/api/profile");
  const completeness = useApi<Completeness>("/api/profile/completeness");
  const [draft, setDraft] = useState<CandidateProfile | null>(null);
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "failed">("idle");
  const [cvError, setCvError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [cvNotice, setCvNotice] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (data) setDraft(data);
  }, [data]);

  if (error) return <ErrorBox message={error} />;
  if (!draft) return <Loading />;

  const edit = (patch: Partial<CandidateProfile>) => {
    setDraft({ ...draft, ...patch });
    setStatus("idle");
  };
  const section = (key: string) => completeness.data?.sections.find((s) => s.key === key);
  const badge = (key: string) => {
    const s = section(key);
    return s ? <Badge tone={tone(s.percent)}>{s.percent}%</Badge> : undefined;
  };
  const { current_position: pos, target_role: target, compensation: comp, career_direction: dir } = draft;

  async function save() {
    setStatus("saving");
    try {
      setDraft(await api<CandidateProfile>("/api/profile", { method: "PUT", body: JSON.stringify(draft) }));
      setStatus("saved");
      completeness.reload();
    } catch {
      setStatus("failed");
    }
  }

  async function extractFromCv(overwrite: boolean) {
    setExtracting(true);
    setCvError(null);
    setCvNotice(null);
    try {
      const s = await api<{ current_position: CurrentPosition; professional_story: string }>(
        "/api/profile/cv/extract",
        { method: "POST" },
      );
      setDraft((current) => {
        if (!current) return current;
        const merged = { ...current.current_position };
        for (const key of Object.keys(s.current_position) as (keyof CurrentPosition)[]) {
          const empty = merged[key] === "" || merged[key] === null;
          if ((overwrite || empty) && s.current_position[key] !== "" && s.current_position[key] !== null) {
            (merged as Record<string, unknown>)[key] = s.current_position[key];
          }
        }
        const story = overwrite || !current.professional_story ? s.professional_story || current.professional_story : current.professional_story;
        return { ...current, current_position: merged, professional_story: story };
      });
      setStatus("idle");
      setCvNotice(
        overwrite
          ? "Current position and Professional story were regenerated from your CV. Review them and press Save profile."
          : "The AI filled the empty fields of Current position and Professional story from your CV. Review them and press Save profile.",
      );
    } catch (failure) {
      setCvError(`CV uploaded, but the profile could not be extracted: ${(failure as Error).message}`);
    } finally {
      setExtracting(false);
    }
  }

  async function uploadCv(file: File) {
    setUploading(true);
    setCvError(null);
    setCvNotice(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const saved = await api<CandidateProfile>("/api/profile/cv", { method: "POST", body: form });
      setDraft((current) => (current ? { ...current, cv_text: saved.cv_text } : saved));
      completeness.reload();
    } catch (failure) {
      setCvError((failure as Error).message);
      return;
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
    await extractFromCv(false);
  }

  async function removeCv() {
    const saved = await api<CandidateProfile>("/api/profile/cv", { method: "DELETE" });
    setDraft((current) => (current ? { ...current, cv_text: saved.cv_text } : saved));
    completeness.reload();
  }

  const percent = completeness.data?.percent ?? 0;
  const missing = completeness.data?.missing_important ?? [];

  return (
    <>
      <PageHeader
        title="Profile"
        subtitle="The intelligence center: Job Rankings and the AI evaluator judge every offer against this profile."
        actions={
          <button type="button" className="button primary" onClick={save} disabled={status === "saving"}>
            {status === "saving" ? "Saving..." : "Save profile"}
          </button>
        }
      />
      {status === "saved" && <div className="notice">Profile saved. Rankings now use it.</div>}
      {status === "failed" && <ErrorBox message="the profile could not be saved" />}

      <section className="card completeness">
        <div className="completeness-head">
          <strong>Profile completeness</strong>
          <Badge tone={tone(percent)}>{percent}%</Badge>
        </div>
        <div className="bar-track">
          <div className={`bar-fill ${tone(percent)}`} style={{ width: `${percent}%` }} />
        </div>
        {missing.length > 0 && (
          <p className="notice-soft">
            AI evaluations will be less precise until you fill in: {missing.join(", ")}.
          </p>
        )}
      </section>

      <Collapsible title="Current position" badge={badge("current_position")} defaultOpen>
        <div className="form two-col">
          <TextField label="Current title" value={pos.title} onChange={(v) => edit({ current_position: { ...pos, title: v } })} />
          <NumberField label="Years of experience" value={pos.years_of_experience} onChange={(v) => edit({ current_position: { ...pos, years_of_experience: v } })} />
        </div>
        <div className="form">
          <TextArea label="Current responsibilities" value={pos.responsibilities} onChange={(v) => edit({ current_position: { ...pos, responsibilities: v } })} />
          <TextArea label="Leadership experience" value={pos.leadership_experience} onChange={(v) => edit({ current_position: { ...pos, leadership_experience: v } })} />
          <TextArea label="Architecture experience" value={pos.architecture_experience} onChange={(v) => edit({ current_position: { ...pos, architecture_experience: v } })} />
          <TextArea label="People management experience" value={pos.people_management_experience} onChange={(v) => edit({ current_position: { ...pos, people_management_experience: v } })} />
        </div>
      </Collapsible>

      <Collapsible title="Career goals" badge={badge("goals")}>
        <div className="form">
          <TagListEditor label="Target role titles" hint="e.g. Principal Engineer, Staff Engineer, Director" values={draft.desired_roles} onChange={(v) => edit({ desired_roles: v })} />
          <div className="form two-col">
            <SelectField label="Desired seniority level" value={target.desired_seniority} options={SENIORITIES} onChange={(v) => edit({ target_role: { ...target, desired_seniority: v } })} />
            <SelectField label="Desired timeline" value={target.desired_timeline} options={TIMELINES} onChange={(v) => edit({ target_role: { ...target, desired_timeline: v } })} />
          </div>
          <TagListEditor label="Career goals" hint="Where you want to be in a few years" values={draft.career_goals} onChange={(v) => edit({ career_goals: v })} />
          <TextArea label="Career growth expectations" rows={4} hint="Where you want to go, what would be a step up and what a step sideways." value={draft.growth_expectations} onChange={(v) => edit({ growth_expectations: v })} />
          <div className="field">
            <label>Career priorities</label>
            <span className="muted small">Weight 1-10. Dimmed sliders are not set and are ignored.</span>
            <div className="sliders">
              {PRIORITY_KEYS.map(([key, label]) => (
                <Slider
                  key={key}
                  label={label}
                  value={draft.priorities[key] ?? null}
                  onChange={(value) => {
                    const next = { ...draft.priorities };
                    if (value === null) delete next[key];
                    else next[key] = value;
                    edit({ priorities: next });
                  }}
                />
              ))}
            </div>
          </div>
        </div>
      </Collapsible>

      <Collapsible title="Preferences" badge={badge("preferences")}>
        <div className="form">
          <TagListEditor label="Preferred responsibilities" hint="What you want to spend your days on" values={draft.preferred_responsibilities} onChange={(v) => edit({ preferred_responsibilities: v })} />
          <TagListEditor label="Preferred company types" hint="e.g. Product company, Scale-up" values={draft.preferred_company_types} onChange={(v) => edit({ preferred_company_types: v })} />
          <MultiToggle label="Preferred company stage" options={COMPANY_STAGES} values={draft.company_preferences.stages} onChange={(v) => edit({ company_preferences: { ...draft.company_preferences, stages: v } })} />
          <MultiToggle label="Preferred company size" options={COMPANY_SIZES} values={draft.company_preferences.sizes} onChange={(v) => edit({ company_preferences: { ...draft.company_preferences, sizes: v } })} />
          <TagListEditor label="Preferred industries" hint="e.g. FinTech, HealthTech, AI, SaaS, Gaming" values={draft.company_preferences.industries} onChange={(v) => edit({ company_preferences: { ...draft.company_preferences, industries: v } })} />
          <TagListEditor label="Preferred work style" hint="e.g. Remote, Async" values={draft.preferred_work_style} onChange={(v) => edit({ preferred_work_style: v })} />
          <TagListEditor label="Preferred locations" hint="Countries, regions, cities" values={draft.preferred_locations} onChange={(v) => edit({ preferred_locations: v })} />
          <TagListEditor label="Hard red flags" hint="Strong penalty if found in an offer, e.g. staff augmentation, body shopping" values={draft.hard_red_flags} onChange={(v) => edit({ hard_red_flags: v })} />
          <TagListEditor label="Soft red flags" hint="Moderate penalty, e.g. heavy on-call, frequent travel" values={draft.soft_red_flags} onChange={(v) => edit({ soft_red_flags: v })} />
        </div>
      </Collapsible>

      <Collapsible title="Compensation" badge={badge("compensation")}>
        <div className="form two-col">
          <NumberField label="Expected salary (min)" value={comp.expected_min} onChange={(v) => edit({ compensation: { ...comp, expected_min: v } })} />
          <NumberField label="Expected salary (max)" value={comp.expected_max} onChange={(v) => edit({ compensation: { ...comp, expected_max: v } })} />
          <TextField label="Currency" value={comp.currency} onChange={(v) => edit({ compensation: { ...comp, currency: v } })} />
          <NumberField label="Nice-to-have salary" value={comp.nice_to_have} onChange={(v) => edit({ compensation: { ...comp, nice_to_have: v } })} />
          <NumberField label="Dream salary" value={comp.dream} onChange={(v) => edit({ compensation: { ...comp, dream: v } })} />
        </div>
        <Slider label="Bonus importance" value={comp.bonus_importance} onChange={(v) => edit({ compensation: { ...comp, bonus_importance: v } })} />
      </Collapsible>

      <Collapsible title="Career direction" badge={badge("direction")}>
        <p className="muted small">Open answers: the most valuable context for the AI agents.</p>
        <div className="form">
          <TextArea label="What would make a role feel like a promotion?" value={dir.promotion_signals} onChange={(v) => edit({ career_direction: { ...dir, promotion_signals: v } })} />
          <TextArea label="What would make a role feel lateral?" value={dir.lateral_signals} onChange={(v) => edit({ career_direction: { ...dir, lateral_signals: v } })} />
          <TextArea label="What would make a role feel like a step backwards?" value={dir.backward_signals} onChange={(v) => edit({ career_direction: { ...dir, backward_signals: v } })} />
          <TextArea label="What kind of work do you want to do more of?" value={dir.more_of} onChange={(v) => edit({ career_direction: { ...dir, more_of: v } })} />
          <TextArea label="What kind of work do you want to do less of?" value={dir.less_of} onChange={(v) => edit({ career_direction: { ...dir, less_of: v } })} />
          <TextArea label="What do you want to be known for in five years?" value={dir.known_for_in_five_years} onChange={(v) => edit({ career_direction: { ...dir, known_for_in_five_years: v } })} />
        </div>
      </Collapsible>

      <Collapsible title="Learning profile">
        <LearningSection />
      </Collapsible>

      <Collapsible title="Evaluation history">
        <HistorySection />
      </Collapsible>

      <Collapsible title="CV and professional context" badge={badge("cv")}>
        <div className="actions">
          <input ref={fileInput} type="file" accept=".pdf,.docx,.txt,.md" hidden onChange={(e) => e.target.files?.[0] && uploadCv(e.target.files[0])} />
          <button type="button" className="button" onClick={() => fileInput.current?.click()} disabled={uploading}>
            {uploading ? "Reading..." : draft.cv_text ? "Replace CV" : "Upload CV"}
          </button>
          {draft.cv_text && (
            <>
              <button type="button" className="button" onClick={() => extractFromCv(true)} disabled={extracting}>
                {extracting ? "Reading CV with AI..." : "Regenerate profile from CV"}
              </button>
              <button type="button" className="button ghost" onClick={removeCv}>Remove CV</button>
            </>
          )}
        </div>
        {extracting && <p className="muted small">The AI is extracting your current position and professional story...</p>}
        {cvNotice && <div className="notice">{cvNotice}</div>}
        {cvError && <ErrorBox message={cvError} />}
        {draft.cv_text ? (
          <>
            <p className="muted small">
              {draft.cv_text.length.toLocaleString()} characters extracted. Only this text is stored (not the file)
              and it is sent to OpenAI when you evaluate an offer.
            </p>
            <pre className="cv-preview">{draft.cv_text.slice(0, 1500)}{draft.cv_text.length > 1500 ? "\n..." : ""}</pre>
          </>
        ) : (
          <p className="muted">No CV yet. Upload a PDF, DOCX, TXT or MD file (max 5 MB).</p>
        )}
        <div className="form">
          <TextArea
            label="Professional story"
            rows={8}
            hint="Your career journey, achievements, motivations and future goals. It is sent to the AI evaluator together with the CV."
            value={draft.professional_story}
            onChange={(v) => edit({ professional_story: v })}
          />
        </div>
      </Collapsible>
    </>
  );
}
