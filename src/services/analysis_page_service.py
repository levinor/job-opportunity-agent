import html
from pathlib import Path

from models.job_analysis import JobAnalysis
from models.job_opportunity import JobOpportunity
from reporting.analysis_repository import AnalysisRepository
from services.dashboard_state_service import DashboardStateService
from services.page_utils import safe_http_url


class AnalysisPageService:

    # Private artifact: reports/ is git-ignored and must not be published.
    OUTPUT_FILE = Path("reports/analysis.html")

    def __init__(
        self,
        dashboard: DashboardStateService,
        analysis_repository: AnalysisRepository,
    ) -> None:
        self.dashboard = dashboard
        self.analysis_repository = analysis_repository

    def render_analysis_page(self) -> str:
        # Only jobs whose status is ANALYZED are shown.
        analyses_by_job = {
            analysis.job_id: analysis
            for analysis in self.analysis_repository.get_all()
        }
        entries = [
            (job, analyses_by_job[str(job.job_id)])
            for job in self.dashboard.get_analyzed_jobs()
            if str(job.job_id) in analyses_by_job
        ]
        entries.sort(
            key=lambda entry: (
                entry[1].deep_score if entry[1].deep_score is not None else -1,
                entry[0].title.casefold(),
            ),
            reverse=True,
        )
        return self._render_page(entries)

    def generate_analysis_page(self) -> Path:
        self.OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        self.OUTPUT_FILE.write_text(self.render_analysis_page(), encoding="utf-8")
        return self.OUTPUT_FILE

    @classmethod
    def _render_page(
        cls,
        entries: list[tuple[JobOpportunity, JobAnalysis]],
    ) -> str:
        cards = "".join(cls._render_card(job, analysis) for job, analysis in entries)
        if not cards:
            cards = '<p class="empty">No analyzed opportunities yet.</p>'

        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>Job analysis</title>
  <style>
    :root {{
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      color: #182230;
      background: #f4f6fa;
      font-synthesis: none;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-width: 320px; }}
    header {{
      padding: 34px max(24px, calc((100vw - 1180px) / 2));
      color: #fff;
      background: linear-gradient(120deg, #172554, #312e81 68%, #4338ca);
    }}
    header h1 {{ margin: 0 0 8px; font-size: clamp(25px, 4vw, 34px); }}
    header p {{ margin: 0; color: #dbe4ff; }}
    main {{ width: min(1180px, calc(100% - 40px)); margin: 26px auto 60px; display: grid; gap: 14px; }}
    .analysis-card {{
      padding: 20px;
      background: #fff;
      border: 1px solid #e3e8f0;
      border-radius: 12px;
      box-shadow: 0 2px 8px #1822300a;
    }}
    .card-header {{ display: flex; justify-content: space-between; gap: 16px; align-items: start; }}
    .card-header h2 {{ margin: 0 0 4px; font-size: 19px; }}
    .card-header a {{ color: #253b80; text-decoration: none; }}
    .card-header a:hover {{ text-decoration: underline; }}
    .company {{ margin: 0; color: #475467; font-weight: 600; }}
    .job-id {{ margin: 4px 0 0; color: #667085; font-size: 12px; }}
    .score {{
      padding: 6px 12px;
      border-radius: 999px;
      color: #166534;
      background: #dcfce7;
      font-weight: 700;
      white-space: nowrap;
    }}
    .summary {{ margin: 14px 0; line-height: 1.55; }}
    .columns {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
    h3 {{ margin: 0 0 6px; font-size: 13px; text-transform: uppercase; color: #667085; }}
    ul {{ margin: 0; padding-left: 18px; line-height: 1.5; }}
    .pros h3 {{ color: #15803d; }}
    .cons h3 {{ color: #b42318; }}
    .empty {{ padding: 20px; color: #667085; background: #fff; border-radius: 10px; }}
    .actions {{ display: flex; gap: 10px; margin-top: 16px; padding-top: 14px; border-top: 1px solid #eaecf0; }}
    .actions button {{
      padding: 9px 16px;
      border: 1px solid #cfd6e2;
      border-radius: 8px;
      color: #344054;
      background: #fff;
      font: inherit;
      font-weight: 600;
    }}
    .actions button:disabled {{ opacity: .55; cursor: not-allowed; }}
    @media (max-width: 700px) {{ .columns {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <header>
    <h1>Job analysis</h1>
    <p>Deep analysis results, ordered by deep score.</p>
    <p><a href="/review" style="color:#fff;font-weight:600;text-decoration:underline">Back to review</a></p>
  </header>
  <main>{cards}</main>
</body>
</html>
"""

    @classmethod
    def _render_card(cls, job: JobOpportunity, analysis: JobAnalysis) -> str:
        title = html.escape(job.title)
        safe_url = safe_http_url(job.url)
        original_link = ""
        if safe_url is not None:
            original_link = (
                f'<a href="{html.escape(safe_url, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer">Original job offer</a>'
            )
        if safe_url is not None:
            title = (
                f'<a href="{html.escape(safe_url, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer">{title}</a>'
            )

        score = analysis.deep_score if analysis.deep_score is not None else "n/a"
        summary = html.escape(analysis.summary or "No summary available.")
        columns = "".join(
            [
                cls._render_list("Technologies", analysis.technologies),
                cls._render_list("Responsibilities", analysis.responsibilities),
                cls._render_list("Pros", analysis.pros, "pros"),
                cls._render_list("Cons", analysis.cons, "cons"),
            ]
        )
        return f"""<article class="analysis-card">
    <div class="card-header">
      <div>
        <h2>{title}</h2>
        <p class="company">{html.escape(job.company or "")} · {html.escape(job.location or "")}</p>
        <p class="job-id">job_id: <code>{html.escape(str(job.job_id))}</code></p>
      </div>
      <span class="score">Deep score {score}</span>
    </div>
    <p class="summary">{summary}</p>
    <div class="columns">{columns}</div>
    <p>{original_link}</p>
    <div class="actions">
      <button type="button" disabled title="Not available yet">Apply</button>
      <button type="button" disabled title="Not available yet">Reject</button>
    </div>
  </article>"""

    @staticmethod
    def _render_list(title: str, items: list[str], css_class: str = "") -> str:
        if items:
            content = "".join(f"<li>{html.escape(item)}</li>" for item in items)
        else:
            content = "<li>Not available</li>"
        return f'<div class="{css_class}"><h3>{title}</h3><ul>{content}</ul></div>'
