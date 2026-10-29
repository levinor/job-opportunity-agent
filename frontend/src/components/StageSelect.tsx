import { useState } from "react";
import { api } from "../api";
import { Stage, STAGE_LABELS, STAGES } from "../types";

interface Props {
  jobId: string;
  stage: Stage;
  onChange: (stage: Stage) => void;
}

export function StageSelect({ jobId, stage, onChange }: Props) {
  const [busy, setBusy] = useState(false);

  async function change(next: Stage) {
    setBusy(true);
    try {
      await api(`/api/pipeline/${encodeURIComponent(jobId)}`, {
        method: "PUT",
        body: JSON.stringify({ stage: next }),
      });
      onChange(next);
    } catch {
      window.alert("Could not change the stage. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <select
      className={`select stage stage-${stage}`}
      value={stage}
      disabled={busy}
      onClick={(event) => event.stopPropagation()}
      onChange={(event) => change(event.target.value as Stage)}
    >
      {STAGES.map((item) => (
        <option key={item} value={item}>
          {STAGE_LABELS[item]}
        </option>
      ))}
    </select>
  );
}
