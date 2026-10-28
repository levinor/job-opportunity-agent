import html
from pathlib import Path

from models.job_analysis import LISTING_ONLY_MESSAGE
from models.job_feedback import Feedback
from models.job_opportunity import ContentType, JobOpportunity
from services.dashboard_state_service import DashboardStateService
from services.feedback_widgets import (
    FEEDBACK_CSS,
    FEEDBACK_JS,
    render_feedback_buttons,
    render_preference_pill,
    render_why,
)
from services.page_nav import NAV_CSS, render_header
from services.page_utils import safe_http_url
from services.preference_learning_service import JobInsight, PreferenceLearningService

# Keyword pre-filter bands (JobScorer score).
STRONG_MINIMUM = 80
POSSIBLE_MINIMUM = 50


class ReviewPageService:

    # Private artifact: reports/ is git-ignored and must not be published.
    OUTPUT_FILE = Path("reports/review.html")

    def __init__(
        self,
        dashboard: DashboardStateService,
        learning: PreferenceLearningService | None = None,
    ) -> None:
        self.dashboard = dashboard
        self.learning = learning

    def render_review_page(self) -> str:
        jobs = self.dashboard.get_discovered_jobs()
        insights = self.learning.insights_for(jobs) if self.learning else {}
        strong = self._jobs_for_score(jobs, minimum=STRONG_MINIMUM, insights=insights)
        possible = self._jobs_for_score(
            jobs, minimum=POSSIBLE_MINIMUM, maximum=STRONG_MINIMUM - 1, insights=insights
        )
        weak = self._jobs_for_score(jobs, maximum=POSSIBLE_MINIMUM - 1, insights=insights)
        return self._render_page(len(jobs), strong, possible, weak, insights)

    def generate_review_page(self) -> Path:
        self.OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        self.OUTPUT_FILE.write_text(self.render_review_page(), encoding="utf-8")
        return self.OUTPUT_FILE

    @staticmethod
    def _jobs_for_score(
        jobs: list[JobOpportunity],
        minimum: int | None = None,
        maximum: int | None = None,
        insights: dict[str, JobInsight] | None = None,
    ) -> list[JobOpportunity]:
        insights = insights or {}
        minimum_score = minimum if minimum is not None else 0
        matching_jobs = [
            job
            for job in jobs
            if (job.score if job.score is not None else 0) >= minimum_score
            and (
                maximum is None
                or (job.score if job.score is not None else 0) <= maximum
            )
        ]

        def rank(job: JobOpportunity) -> int:
            insight = insights.get(str(job.job_id))
            if insight is not None:
                return insight.final_score
            return job.score if job.score is not None else -1

        return sorted(
            matching_jobs,
            key=lambda job: (rank(job), job.title.casefold()),
            reverse=True,
        )

    @classmethod
    def _render_page(
        cls,
        total_jobs: int,
        strong_jobs: list[JobOpportunity],
        possible_jobs: list[JobOpportunity],
        weak_jobs: list[JobOpportunity],
        insights: dict[str, JobInsight] | None = None,
    ) -> str:
        insights = insights or {}
        liked = sum(1 for i in insights.values() if i.feedback == Feedback.INTERESTING)
        disliked = sum(1 for i in insights.values() if i.feedback == Feedback.NOT_INTERESTING)
        unrated = total_jobs - liked - disliked
        header = render_header(
            "review",
            "Job opportunity review",
            "Jobs are pre-filtered by title keywords. Mark each one 👍 or 👎 so the system learns your preferences.",
        )
        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>Job opportunity review</title>
  <style>
    :root {{
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      color: #182230;
      background: #f4f6fa;
      font-synthesis: none;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-width: 320px; }}
    {NAV_CSS}
    main {{ width: min(1180px, calc(100% - 40px)); margin: 26px auto 60px; }}
    .summary {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 22px;
    }}
    .metric, .toolbar, .job-card {{
      background: #fff;
      border: 1px solid #e3e8f0;
      border-radius: 12px;
      box-shadow: 0 2px 8px #1822300a;
    }}
    .metric {{ padding: 16px 18px; }}
    .metric strong {{ display: block; font-size: 25px; }}
    .metric span {{ color: #667085; font-size: 13px; }}
    .metric.liked strong {{ color: #15803d; }}
    .metric.disliked strong {{ color: #b42318; }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
      padding: 14px;
      margin-bottom: 28px;
    }}
    .toolbar input[type="search"] {{
      flex: 1;
      min-width: 160px;
      padding: 11px 13px;
      border: 1px solid #cfd6e2;
      border-radius: 8px;
      font: inherit;
    }}
    .filters {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .filters button {{
      padding: 8px 14px; border: 1px solid #cfd6e2; border-radius: 999px;
      color: #344054; background: #fff; font: inherit; font-weight: 600; cursor: pointer;
    }}
    .filters button:hover {{ background: #eef0ff; }}
    .filters button[aria-pressed="true"] {{ color: #fff; background: #4338ca; border-color: #4338ca; }}
    section {{ margin: 28px 0; }}
    .sync-banner {{
      display: none;
      align-items: center;
      gap: 12px;
      margin-bottom: 18px;
      padding: 12px 16px;
      border-radius: 12px;
      background: #eef0ff;
      border: 1px solid #c7cbf5;
      color: #3730a3;
      font-weight: 600;
    }}
    .sync-banner button {{
      border: 0; border-radius: 8px; padding: 8px 14px; color: #fff;
      background: #4338ca; font: inherit; font-weight: 650; cursor: pointer;
    }}
    .sync-banner.visible {{ display: flex; }}
    .sync-banner.done {{ background: #dcfce7; border-color: #86efac; color: #166534; }}
    .sync-banner.failed {{ background: #fee4e2; border-color: #fda29b; color: #b42318; }}
    .sync-banner .sync-text {{ margin-right: auto; }}
    .sync-spinner {{
      width: 14px;
      height: 14px;
      border: 2px solid #c7cbf5;
      border-top-color: #4338ca;
      border-radius: 50%;
      animation: sync-spin 1s linear infinite;
    }}
    .sync-banner:not(.running) .sync-spinner {{ display: none; }}
    @keyframes sync-spin {{ to {{ transform: rotate(360deg); }} }}
    .section-heading {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .section-heading h2 {{ margin: 0; font-size: 21px; }}
    .section-count {{ color: #667085; font-size: 14px; }}
    .job-list {{ display: grid; gap: 10px; }}
    .job-card {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: start;
      gap: 14px;
      padding: 16px;
    }}
    .job-card[hidden], section[hidden] {{ display: none; }}
    .job-card[data-feedback="INTERESTING"] {{ border-color: #86efac; background: #f6fef9; }}
    .job-card[data-feedback="NOT_INTERESTING"] {{ border-color: #fda29b; background: #fffbfa; }}
    .job-title {{ margin: 0 0 6px; font-size: 16px; line-height: 1.45; }}
    .job-title a {{ color: #253b80; text-decoration: none; }}
    .job-title a:hover {{ text-decoration: underline; }}
    .job-company {{ margin: 0; color: #475467; font-weight: 600; }}
    .job-details {{ display: flex; flex-wrap: wrap; gap: 7px 14px; margin-top: 8px; color: #667085; font-size: 13px; }}
    .listing-only {{ padding: 1px 8px; border-radius: 999px; color: #92400e; background: #fef3c7; font-size: 12px; font-weight: 600; }}
    .score {{
      min-width: 70px;
      padding: 6px 9px;
      border-radius: 999px;
      text-align: center;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }}
    .score-high {{ color: #166534; background: #dcfce7; }}
    .score-mid {{ color: #92400e; background: #fef3c7; }}
    .score-low {{ color: #475467; background: #eaecf0; }}
    .empty {{ padding: 20px; color: #667085; background: #fff; border-radius: 10px; }}
    .score-col {{ display: grid; gap: 6px; justify-items: end; }}
    {FEEDBACK_CSS}
    @media (max-width: 700px) {{
      .summary {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .toolbar {{ align-items: stretch; flex-direction: column; }}
    }}
  </style>
</head>
<body>
  {header}
  <main>
    <div id="sync-banner" class="sync-banner" role="status">
      <span class="sync-spinner"></span>
      <span id="sync-text" class="sync-text"></span>
      <button id="sync-update" type="button" hidden>Update dashboard</button>
      <button id="sync-dismiss" type="button" hidden>Dismiss</button>
    </div>
    <div class="summary" aria-label="Opportunity totals">
      <div class="metric"><strong id="metric-total">{total_jobs}</strong><span>Jobs</span></div>
      <div class="metric"><strong id="metric-unrated">{unrated}</strong><span>Not rated yet</span></div>
      <div class="metric liked"><strong id="metric-liked">{liked}</strong><span>👍 Interesting</span></div>
      <div class="metric disliked"><strong id="metric-disliked">{disliked}</strong><span>👎 Not interesting</span></div>
    </div>
    <div class="toolbar">
      <input id="job-search" type="search" placeholder="Search by title or company..." aria-label="Search by title or company">
      <div class="filters" role="group" aria-label="Filter by feedback">
        <button type="button" data-filter="all" aria-pressed="true">All</button>
        <button type="button" data-filter="unrated" aria-pressed="false">Not rated</button>
        <button type="button" data-filter="INTERESTING" aria-pressed="false">👍</button>
        <button type="button" data-filter="NOT_INTERESTING" aria-pressed="false">👎</button>
      </div>
    </div>
    {cls._render_section("🔥 Strong keyword match", "strong", strong_jobs, insights)}
    {cls._render_section("🤔 Possible match", "possible", possible_jobs, insights)}
    {cls._render_section("Weak keyword match", "weak", weak_jobs, insights)}
  </main>
  <script>
    (() => {{
      const cards = Array.from(document.querySelectorAll(".job-card"));
      const sections = Array.from(document.querySelectorAll("main section"));
      const searchInput = document.getElementById("job-search");
      const filterButtons = Array.from(document.querySelectorAll(".filters button"));
      let filter = "all";

      const matchesFilter = (card) => {{
        const value = card.dataset.feedback || "";
        if (filter === "all") return true;
        if (filter === "unrated") return value === "";
        return value === filter;
      }};

      const applyFilters = () => {{
        const query = searchInput.value.trim().toLocaleLowerCase();
        cards.forEach((card) => {{
          const searchable = `${{card.dataset.title}} ${{card.dataset.company}}`.toLocaleLowerCase();
          card.hidden = !(searchable.includes(query) && matchesFilter(card));
        }});
        sections.forEach((section) => {{
          const visible = section.querySelectorAll(".job-card:not([hidden])").length;
          section.querySelector(".section-count").textContent = `${{visible}} jobs`;
          section.hidden = visible === 0 && cards.length > 0;
        }});
      }};

      const updateMetrics = () => {{
        const liked = cards.filter((card) => card.dataset.feedback === "INTERESTING").length;
        const disliked = cards.filter((card) => card.dataset.feedback === "NOT_INTERESTING").length;
        document.getElementById("metric-liked").textContent = liked;
        document.getElementById("metric-disliked").textContent = disliked;
        document.getElementById("metric-unrated").textContent = cards.length - liked - disliked;
      }};

      searchInput.addEventListener("input", applyFilters);
      filterButtons.forEach((button) => {{
        button.addEventListener("click", () => {{
          filter = button.dataset.filter;
          filterButtons.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
          applyFilters();
        }});
      }});

      // Keeps the card state, counters and active filter in sync with each 👍 / 👎.
      document.addEventListener("feedback-changed", (event) => {{
        const card = event.target.closest(".job-card");
        if (card) card.dataset.feedback = event.detail.value || "";
        updateMetrics();
        applyFilters();
      }});
    }})();
    (() => {{
      const banner = document.getElementById("sync-banner");
      const text = document.getElementById("sync-text");
      const updateButton = document.getElementById("sync-update");
      const dismissButton = document.getElementById("sync-dismiss");
      let sawRunning = false;
      let timer = null;

      const show = (kind, message, actions) => {{
        banner.className = `sync-banner visible ${{kind}}`;
        text.textContent = message;
        updateButton.hidden = !actions;
        dismissButton.hidden = !actions;
      }};

      const poll = async () => {{
        try {{
          const response = await fetch("/sync/status", {{ cache: "no-store" }});
          const status = await response.json();
          if (status.state === "running") {{
            sawRunning = true;
            show("running", `Syncing Gmail... ${{status.message}} (${{status.new_jobs}} new job(s) so far)`, false);
            return;
          }}
          clearInterval(timer);
          if (!sawRunning) return;
          if (status.state === "failed") {{
            show("failed", status.message, false);
          }} else if (status.new_jobs > 0) {{
            show("done", `Sync finished: ${{status.new_jobs}} new job(s) found. Update the dashboard to see them?`, true);
          }} else {{
            show("done", "Sync finished: no new jobs.", false);
          }}
        }} catch (error) {{
          console.warn("Could not read the sync status.", error);
        }}
      }};

      updateButton.addEventListener("click", () => window.location.reload());
      dismissButton.addEventListener("click", () => {{ banner.className = "sync-banner"; }});
      timer = setInterval(poll, 2000);
      poll();
    }})();
    {FEEDBACK_JS}
  </script>
</body>
</html>
"""

    @classmethod
    def _render_section(
        cls,
        title: str,
        category: str,
        jobs: list[JobOpportunity],
        insights: dict[str, JobInsight],
    ) -> str:
        cards = "".join(
            cls._render_card(job, insights.get(str(job.job_id))) for job in jobs
        )
        if not cards:
            cards = '<p class="empty">No opportunities in this category.</p>'

        return f"""<section aria-labelledby="{category}-heading">
      <div class="section-heading">
        <h2 id="{category}-heading">{title}</h2>
        <span class="section-count">{len(jobs)} jobs</span>
      </div>
      <div class="job-list">{cards}</div>
    </section>"""

    @classmethod
    def _render_card(
        cls,
        job: JobOpportunity,
        insight: JobInsight | None = None,
    ) -> str:
        score = job.score if job.score is not None else 0
        score_class = "score-high" if score >= 80 else "score-mid" if score >= 50 else "score-low"
        title = html.escape(job.title, quote=True)
        company = html.escape(job.company or "", quote=True)
        job_id = html.escape(str(job.job_id), quote=True)
        feedback = insight.feedback if insight else None
        feedback_value = feedback.value if feedback else ""

        title_content = title
        safe_url = safe_http_url(job.url)
        if safe_url is not None:
            title_content = (
                f'<a href="{html.escape(safe_url, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer">{title}</a>'
            )

        details = []
        if job.content_type == ContentType.JOB_LIST:
            details.append(f'<span class="listing-only">{LISTING_ONLY_MESSAGE}</span>')
        if job.location:
            details.append(f"<span>{html.escape(job.location)}</span>")
        if job.salary:
            details.append(f"<span>{html.escape(job.salary)}</span>")
        if company:
            details.append(f'<p class="job-company">{company}</p>')
        detail_content = "".join(details)
        return f"""<article class="job-card" data-job-id="{job_id}" data-title="{title}" data-company="{company}" data-feedback="{feedback_value}">
        <div class="job-content">
          <h3 class="job-title">{title_content}</h3>
          {detail_content}
          {render_feedback_buttons(job.job_id, feedback, insight.feedback_reasons if insight else ())}
          {render_why(insight)}
        </div>
        <div class="score-col">
          <span class="score {score_class}" title="Keyword pre-filter score">Score {score}</span>
          {render_preference_pill(insight)}
        </div>
      </article>"""
