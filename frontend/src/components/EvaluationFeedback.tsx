import { useEffect, useState } from "react";
import { api, useApi } from "../api";
import { EvaluationFeedbackData } from "../types";

// "Was this evaluation helpful?" — stored against the evaluation run, for future learning.
export function EvaluationFeedback({ evaluationId }: { evaluationId: string }) {
  const resource = useApi<EvaluationFeedbackData | null>(`/api/evaluations/${evaluationId}/feedback`);
  const [helpful, setHelpful] = useState<boolean | null>(null);
  const [comment, setComment] = useState("");
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    setHelpful(resource.data?.helpful ?? null);
    setComment(resource.data?.comment ?? "");
    setStatus(null);
  }, [resource.data, evaluationId]);

  if (!evaluationId) return null; // evaluations made before traces existed have no id

  async function save(value: boolean, text: string) {
    setStatus("Saving...");
    try {
      await api(`/api/evaluations/${evaluationId}/feedback`, {
        method: "PUT",
        body: JSON.stringify({ helpful: value, comment: text }),
      });
      setHelpful(value);
      setStatus("Thanks, saved.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not save");
    }
  }

  return (
    <section className="eval-feedback">
      <h3>Was this evaluation helpful?</h3>
      <div className="row">
        <button type="button" className={`button ghost ${helpful === true ? "active" : ""}`} onClick={() => save(true, comment)}>
          👍
        </button>
        <button type="button" className={`button ghost ${helpful === false ? "active" : ""}`} onClick={() => save(false, comment)}>
          👎
        </button>
        {status && <span className="muted small">{status}</span>}
      </div>
      {helpful !== null && (
        <>
          <textarea
            rows={2}
            maxLength={2000}
            value={comment}
            placeholder="What was wrong with this evaluation? (optional)"
            onChange={(event) => setComment(event.target.value)}
          />
          <button type="button" className="button ghost" onClick={() => save(helpful, comment)}>
            Save comment
          </button>
        </>
      )}
    </section>
  );
}
