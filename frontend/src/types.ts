export type Feedback = "INTERESTING" | "NOT_INTERESTING";

export type Stage =
  | "DISCOVERED"
  | "SAVED"
  | "APPLIED"
  | "FIRST_INTERVIEW"
  | "TECHNICAL_INTERVIEW"
  | "FINAL_INTERVIEW"
  | "OFFER"
  | "REJECTED"
  | "DISCARDED"
  | "ACCEPTED";

export const STAGES: Stage[] = [
  "DISCOVERED",
  "SAVED",
  "APPLIED",
  "FIRST_INTERVIEW",
  "TECHNICAL_INTERVIEW",
  "FINAL_INTERVIEW",
  "OFFER",
  "REJECTED",
  "DISCARDED",
  "ACCEPTED",
];

export const STAGE_LABELS: Record<Stage, string> = {
  DISCOVERED: "Discovered",
  SAVED: "Saved",
  APPLIED: "Applied",
  FIRST_INTERVIEW: "First interview",
  TECHNICAL_INTERVIEW: "Technical interview",
  FINAL_INTERVIEW: "Final interview",
  OFFER: "Offer",
  REJECTED: "Rejected",
  DISCARDED: "Discarded",
  ACCEPTED: "Accepted",
};

export interface RankedJob {
  job_id: string;
  title: string;
  company: string | null;
  location: string | null;
  url: string | null;
  source: string;
  work_mode: "remote" | "hybrid" | "onsite" | "unknown_work_mode";
  country: string;
  original_score: number | null;
  preference_score: number | null;
  score: number;
  ai_score: number | null;
  ai_evaluated: boolean;
  match_percentage: number;
  recommendation: string;
  strengths: string[];
  concerns: string[];
  red_flags: string[];
  feedback: Feedback | null;
  feedback_reasons: string[];
  stage: Stage;
  stage_seconds: number;
  first_seen: string | null;
  location_assessment: LocationAssessment | null;
  career_projection: CareerProjection | null;
  score_breakdown: ScoreComponent[];
  constraint_risk: number;
  hard_constraints: HardConstraint[];
}

export interface HardConstraint {
  category: string;
  label: string;
  requirement: string;
  evidence: string;
  region: string;
  value: number | null;
  severity: "blocking" | "serious" | "verify";
  penalty: number;
  warning: string;
}

export interface ScoreComponent {
  key: "professional" | "location" | "career" | "preference";
  label: string;
  score: number;
  weight: number;
}

export interface CareerProjection {
  score: number;
  label: string;
  source: "title" | "ai";
}

export interface LocationAssessment {
  score: number;
  verdict: "good" | "warn" | "bad" | "unknown";
  label: string;
  work_mode: "remote" | "hybrid" | "onsite" | "unknown_work_mode";
  evidence: string[];
  inferred_signals: string[];
  uncertainty: string | null;
  confidence: "high" | "medium" | "low";
  restriction: string | null;
  neutral: boolean;
  impact: number;
  score_without_location: number | null;
}

export interface Stats {
  total: number;
  strong_matches: number;
  unrated: number;
  liked: number;
  disliked: number;
  active_applications: number;
}

export interface StageChange {
  job_id: string;
  from_stage: Stage | null;
  to_stage: Stage;
  changed_at: string;
  note: string | null;
  duration_seconds: number | null;
}

export interface KanbanColumn {
  key: string;
  label: string;
  stages: Stage[];
  count: number;
  jobs: RankedJob[];
}

export interface Board {
  counts: Record<Stage, number>;
  columns: KanbanColumn[];
  average_seconds_per_stage: Partial<Record<Stage, number>>;
}

export interface CurrentPosition {
  title: string;
  responsibilities: string;
  years_of_experience: number | null;
  leadership_experience: string;
  architecture_experience: string;
  people_management_experience: string;
}

export const SENIORITIES = ["Senior", "Lead", "Staff", "Principal", "Director"] as const;
export const TIMELINES = ["Immediately", "6 months", "1 year", "2 years"] as const;
export const COMPANY_STAGES = ["Startup", "Scale-up", "Product company", "Enterprise", "Consulting"] as const;
export const COMPANY_SIZES = ["1-50", "50-200", "200-1000", "1000+"] as const;

export interface CareerDirection {
  promotion_signals: string;
  lateral_signals: string;
  backward_signals: string;
  more_of: string;
  less_of: string;
  known_for_in_five_years: string;
}

export interface Compensation {
  expected_min: number | null;
  expected_max: number | null;
  currency: string;
  nice_to_have: number | null;
  dream: number | null;
  bonus_importance: number | null;
}

export interface CandidateProfile {
  desired_roles: string[];
  preferred_responsibilities: string[];
  preferred_company_types: string[];
  preferred_work_style: string[];
  preferred_locations: string[];
  career_goals: string[];
  hard_red_flags: string[];
  soft_red_flags: string[];
  growth_expectations: string;
  cv_text: string;
  current_position: CurrentPosition;
  target_role: { desired_seniority: string; desired_timeline: string };
  priorities: Record<string, number>;
  company_preferences: { stages: string[]; sizes: string[]; industries: string[] };
  compensation: Compensation;
  career_direction: CareerDirection;
  professional_story: string;
}

export interface Completeness {
  percent: number;
  sections: { key: string; label: string; percent: number }[];
  missing_important: string[];
}

export interface LearningStatus {
  inferences: { text: string; kind: "positive" | "negative"; evidence: number }[];
  based_on_decisions: number;
  current_decisions: number;
  stale: boolean;
  updated_at: string | null;
}

export interface EvaluationHistory {
  offers_liked: number;
  offers_disliked: number;
  applications_sent: number;
  interviews_reached: number;
  offers_received: number;
  weekly_feedback: { week: string; liked: number; disliked: number }[];
}

export interface StoredEvaluation {
  job_id: string;
  description: string;
  match_score: number;
  recommendation: string;
  strengths: string[];
  concerns: string[];
  red_flags: string[];
  key_questions: string[];
  verdict: string;
  summary: string;
  dimension_scores: Record<string, number>;
  job_analysis: JobAnalysis | Record<string, never>;
  candidate_profile: Record<string, unknown>;
  evaluation_reasoning: EvaluationReasoning | Record<string, never>;
  evaluation_id: string;
  model: string;
  evaluated_at: string;
}

export interface EvaluationFeedbackData {
  evaluation_id: string;
  helpful: boolean;
  comment: string;
  match_score: number | null;
}

export interface TraceRecord {
  id: number;
  stage: string;
  timestamp: string;
  provider: string;
  model: string;
  system_prompt: string;
  user_prompt: string;
  raw_input: string;
  raw_output: string;
  parsed_output: unknown;
  input_tokens: number | null;
  output_tokens: number | null;
  duration_ms: number;
  success: boolean;
  error_message: string | null;
}

export interface RunSummary {
  evaluation_id: string;
  job_id: string | null;
  job_title: string | null;
  timestamp: string;
  provider: string;
  model: string;
  stages: number;
  duration_ms: number;
  input_tokens: number;
  output_tokens: number;
  success: boolean;
  helpful: boolean | null;
}

export interface RunPage {
  total: number;
  runs: RunSummary[];
}

export interface RunDetail {
  summary: RunSummary;
  traces: TraceRecord[];
}

export interface DiagnosticsSettings {
  keep_last: number;
  auto_cleanup: boolean;
}

export interface TraceStats {
  runs: number;
  traces: number;
  size_bytes: number;
}

export interface ScoredSignal {
  score: number;
  confidence: "high" | "medium" | "low";
  reason: string;
  evidence: string[];
}

export interface JobAnalysis {
  role_summary: string;
  title_level: string;
  career_level: string;
  scope: string;
  scope_evidence: string[];
  signals: Record<string, ScoredSignal>;
  unknowns: string[];
}

export interface CareerPathAlignment {
  strong_alignment: string[];
  potential_misalignment: string[];
  fit_with_path: string;
  skills_developed: string[];
  influence_vs_depth: string;
  breadth_vs_specialization: string;
  leadership_vs_individual: string;
  platform_vs_consulting: string;
  outlook_3_5_years: string;
  trajectory_assessment: string;
}

export interface ApplyDecision {
  reasons_to_apply: string[];
  reasons_not_to_apply: string[];
  unknowns: string[];
}

export interface LeverageAssessment {
  category: "A" | "B" | "C" | "";
  category_label: string;
  reasoning: string;
  evidence_for_influence: string[];
  evidence_for_implementation: string[];
  operational_load_note: string;
  dominant_effect: string;
  career_direction: string;
  deepens: string;
}

export interface EvaluationReasoning {
  leverage_assessment?: LeverageAssessment;
  career_path_alignment?: CareerPathAlignment;
  would_i_apply?: ApplyDecision;
  trajectory: string;
  trade_offs: string[];
  hands_on_assessment: string;
  scope_vs_title: string;
  management_assessment: string;
  uncertainties: string[];
  dimension_notes: Record<string, string>;
  pipeline_version?: number;
  signals_used?: Record<string, number>;
}

export interface Named {
  name: string;
  count: number;
}

export interface Learning {
  metrics: {
    total: number;
    interesting: number;
    rejected: number;
    accepted_pct: number;
    rejected_pct: number;
    remote_ratio_pct: number;
    hands_on_rejections: number;
    avg_score_when_rated: Record<Feedback, number | null>;
  };
  patterns: { kind: "positive" | "negative"; text: string; evidence: number }[];
  liked_titles: Named[];
  rejected_titles: Named[];
  liked_companies: Named[];
  rejected_companies: Named[];
  preferred_locations: Named[];
  liked_reasons: Named[];
  rejected_reasons: Named[];
  role_families: { family: string; liked: number; rejected: number }[];
  recent: {
    job_id: string;
    title: string;
    company: string | null;
    feedback: Feedback;
    reasons: string[];
    timestamp: string;
    score_when_rated: number | null;
  }[];
}

// Reason tags offered after a decision (mirrors backend/models/job_feedback.py).
export const REASONS: Record<Feedback, { value: string; label: string }[]> = {
  INTERESTING: [
    { value: "LEVEL", label: "Right level" },
    { value: "COMPANY", label: "Company" },
    { value: "REMOTE", label: "Remote" },
    { value: "STACK", label: "Stack" },
  ],
  NOT_INTERESTING: [
    { value: "HANDS_ON", label: "Too hands-on" },
    { value: "CONSULTING", label: "Consulting" },
    { value: "COMPANY", label: "Company" },
    { value: "LOCATION", label: "Location" },
    { value: "ONSITE", label: "On-site / hybrid" },
    { value: "TOO_JUNIOR", label: "Too junior" },
    { value: "SALARY", label: "Salary" },
    { value: "STACK", label: "Stack" },
    { value: "CLOSED", label: "No longer accepting applications" },
  ],
};
