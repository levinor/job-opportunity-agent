"""Shared helpers of the pipeline agents."""
import json


class StageOutputError(ValueError):
    """A pipeline stage got an answer it could not use (malformed JSON or empty)."""


def parse_json_object(raw: str, stage: str) -> dict:
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        raise StageOutputError(f"{stage}: the model did not return valid JSON") from None
    if not isinstance(payload, dict):
        raise StageOutputError(f"{stage}: the model did not return a JSON object")
    return payload


def parse_traced(client, parse):
    """Runs ``parse()`` and records its result (or failure) on the client's latest trace."""
    annotate = getattr(client, "annotate", None)
    try:
        result = parse()
    except Exception as exc:
        if annotate:
            annotate(error=f"{type(exc).__name__}: {exc}")
        raise
    if annotate:
        dump = getattr(result, "model_dump", None)
        annotate(parsed=dump(mode="json") if dump else None)
    return result


def clamp_int(value, low: int, high: int, default: int = 0) -> int:
    try:
        return max(low, min(high, int(round(float(value)))))
    except (TypeError, ValueError):
        return default


def string_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
