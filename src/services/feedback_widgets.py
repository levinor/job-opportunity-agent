import html

from models.job_feedback import (
    REASONS_BY_FEEDBACK,
    Feedback,
    Reason,
    reason_label,
)
from services.preference_learning_service import JobInsight

FEEDBACK_CSS = """
    .feedback-block { margin-top: 10px; }
    .feedback { display: inline-flex; gap: 6px; }
    .feedback button {
      padding: 4px 10px; border: 1px solid #cfd6e2; border-radius: 999px;
      color: #344054; background: #fff; font-size: 13px; font-weight: 600; cursor: pointer;
    }
    .feedback button:hover { background: #eef0ff; }
    .feedback button.active[data-feedback="INTERESTING"] { color: #166534; background: #dcfce7; border-color: #86efac; }
    .feedback button.active[data-feedback="NOT_INTERESTING"] { color: #b42318; background: #fee4e2; border-color: #fda29b; }
    .reasons { display: none; flex-wrap: wrap; gap: 5px; margin-top: 8px; align-items: center; }
    .feedback-block[data-feedback="INTERESTING"] .reasons[data-for="INTERESTING"],
    .feedback-block[data-feedback="NOT_INTERESTING"] .reasons[data-for="NOT_INTERESTING"] { display: flex; }
    .reasons .reasons-label { color: #667085; font-size: 12px; margin-right: 2px; }
    .reasons button {
      padding: 2px 9px; border: 1px dashed #cfd6e2; border-radius: 999px;
      color: #475467; background: #fff; font-size: 12px; cursor: pointer;
    }
    .reasons button:hover { background: #f2f4f7; }
    .reasons button.active { border-style: solid; color: #3730a3; background: #e0e7ff; border-color: #a5b4fc; }
    .pref-pill { padding: 6px 9px; border-radius: 999px; color: #3730a3; background: #e0e7ff; font-size: 12px; font-weight: 700; white-space: nowrap; }
    .why { margin-top: 10px; font-size: 13px; color: #475467; }
    .why summary { cursor: pointer; font-weight: 600; color: #3730a3; }
    .why ul { margin: 6px 0 0; padding-left: 18px; line-height: 1.5; }
    .why .cautions li { color: #92400e; }
"""

FEEDBACK_JS = """
    (() => {
      const post = async (jobId, feedback, reasons) => {
        const response = await fetch(`/feedback/${encodeURIComponent(jobId)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ feedback, reasons })
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
      };

      document.querySelectorAll(".feedback-block").forEach((block) => {
        const jobId = block.dataset.jobId;
        const buttons = Array.from(block.querySelectorAll(".feedback button"));
        const chips = () => Array.from(block.querySelectorAll(".reasons button"));
        const setBusy = (busy) => block.querySelectorAll("button").forEach((item) => { item.disabled = busy; });

        buttons.forEach((button) => {
          button.addEventListener("click", async () => {
            const value = button.classList.contains("active") ? null : button.dataset.feedback;
            setBusy(true);
            try {
              await post(jobId, value, []);
              buttons.forEach((item) => item.classList.toggle("active", item.dataset.feedback === value));
              chips().forEach((chip) => chip.classList.remove("active"));
              block.dataset.feedback = value || "";
              block.dispatchEvent(new CustomEvent("feedback-changed", {
                bubbles: true,
                detail: { jobId, value }
              }));
            } catch (error) {
              console.warn("Could not save the feedback.", error);
              window.alert("Could not save the feedback. Try again.");
            } finally {
              setBusy(false);
            }
          });
        });

        // Reason tags refine the active feedback; they never change it.
        chips().forEach((chip) => {
          chip.addEventListener("click", async () => {
            const value = block.dataset.feedback;
            if (!value) return;
            chip.classList.toggle("active");
            const reasons = chips()
              .filter((item) => item.dataset.for === value && item.classList.contains("active"))
              .map((item) => item.dataset.reason);
            setBusy(true);
            try {
              await post(jobId, value, reasons);
            } catch (error) {
              chip.classList.toggle("active");
              console.warn("Could not save the reasons.", error);
              window.alert("Could not save the reasons. Try again.");
            } finally {
              setBusy(false);
            }
          });
        });
      });
    })();
"""


def render_feedback_buttons(
    job_id: object,
    feedback: Feedback | None,
    reasons: tuple[Reason, ...] = (),
) -> str:
    def button(value: Feedback, label: str) -> str:
        active = ' class="active"' if feedback == value else ""
        return f'<button type="button"{active} data-feedback="{value.value}">{label}</button>'

    def reason_group(value: Feedback) -> str:
        chips = "".join(
            '<button type="button"{active} data-for="{value}" data-reason="{reason}">{label}</button>'.format(
                active=' class="active"' if feedback == value and reason in reasons else "",
                value=value.value,
                reason=reason.value,
                label=html.escape(reason_label(reason, value)),
            )
            for reason in REASONS_BY_FEEDBACK[value]
        )
        return (
            f'<span class="reasons" data-for="{value.value}">'
            f'<span class="reasons-label">Why? (optional)</span>{chips}</span>'
        )

    return (
        f'<div class="feedback-block" data-job-id="{html.escape(str(job_id), quote=True)}" '
        f'data-feedback="{feedback.value if feedback else ""}">'
        f'<span class="feedback">{button(Feedback.INTERESTING, "👍 Interesting")}'
        f'{button(Feedback.NOT_INTERESTING, "👎 Not Interesting")}</span>'
        f"{reason_group(Feedback.INTERESTING)}{reason_group(Feedback.NOT_INTERESTING)}"
        "</div>"
    )


def render_why(insight: JobInsight | None) -> str:
    if insight is None or not (insight.reasons or insight.cautions):
        return ""
    reasons = "".join(f"<li>{html.escape(item)}</li>" for item in insight.reasons)
    cautions = "".join(f"<li>{html.escape(item)}</li>" for item in insight.cautions)
    parts = []
    if reasons:
        parts.append(f"<strong>Recommended because:</strong><ul>{reasons}</ul>")
    if cautions:
        parts.append(f'<strong>Watch out:</strong><ul class="cautions">{cautions}</ul>')
    return (
        '<details class="why"><summary>Why this job was recommended</summary>'
        + "".join(parts)
        + "</details>"
    )


def render_preference_pill(insight: JobInsight | None) -> str:
    if insight is None or insight.preference_score is None:
        return ""
    return (
        f'<span class="pref-pill" title="final = 70% original + 30% preference">'
        f"Pref {insight.preference_score} · Final {insight.final_score}</span>"
    )
