import html
import json
from pathlib import Path

from models.job_analysis import LISTING_ONLY_MESSAGE
from models.job_opportunity import ContentType, JobOpportunity
from services.dashboard_state_service import DashboardStateService
from services.page_utils import safe_http_url


class ReviewPageService:

    # Private artifact: reports/ is git-ignored and must not be published.
    OUTPUT_FILE = Path("reports/review.html")

    COMPLETE_ENDPOINT = "/review/complete"

    def __init__(self, dashboard: DashboardStateService) -> None:
        self.dashboard = dashboard

    def render_review_page(self) -> str:
        # Only jobs awaiting a human decision are ever reviewed.
        jobs = self.dashboard.get_discovered_jobs()
        auto_jobs = self._jobs_for_score(jobs, minimum=80)
        review_jobs = self._jobs_for_score(jobs, minimum=50, maximum=79)
        rejected_jobs = self._jobs_for_score(jobs, maximum=49)

        return self._render_page(
            len(jobs),
            auto_jobs,
            review_jobs,
            rejected_jobs,
            self.COMPLETE_ENDPOINT,
            len(self.dashboard.get_selected_jobs()),
        )

    def generate_review_page(self) -> Path:
        self.OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        self.OUTPUT_FILE.write_text(self.render_review_page(), encoding="utf-8")
        return self.OUTPUT_FILE

    @staticmethod
    def _jobs_for_score(
        jobs: list[JobOpportunity],
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> list[JobOpportunity]:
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
        return sorted(
            matching_jobs,
            key=lambda job: (
                job.score if job.score is not None else -1,
                job.title.casefold(),
            ),
            reverse=True,
        )

    @classmethod
    def _render_page(
        cls,
        total_jobs: int,
        auto_jobs: list[JobOpportunity],
        review_jobs: list[JobOpportunity],
        rejected_jobs: list[JobOpportunity],
        persist_endpoint: str | None,
        selected_count: int,
    ) -> str:
        endpoint_json = json.dumps(persist_endpoint).replace("</", "<\\/")
        send_disabled = " disabled" if total_jobs == 0 else ""
        analyze_disabled = " disabled" if selected_count == 0 else ""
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
    header {{
      padding: 34px max(24px, calc((100vw - 1180px) / 2));
      color: #fff;
      background: linear-gradient(120deg, #172554, #312e81 68%, #4338ca);
    }}
    header h1 {{ margin: 0 0 8px; font-size: clamp(25px, 4vw, 34px); }}
    header p {{ margin: 0; color: #dbe4ff; }}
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
    .metric.auto strong {{ color: #15803d; }}
    .metric.review strong {{ color: #b45309; }}
    .metric.rejected strong {{ color: #667085; }}
    .toolbar {{
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 14px;
      margin-bottom: 28px;
    }}
    .toolbar input[type="search"] {{
      flex: 1;
      min-width: 120px;
      padding: 11px 13px;
      border: 1px solid #cfd6e2;
      border-radius: 8px;
      font: inherit;
    }}
    button {{
      border: 0;
      border-radius: 8px;
      padding: 12px 16px;
      color: #fff;
      background: #4338ca;
      font: inherit;
      font-weight: 650;
      cursor: pointer;
    }}
    button:hover {{ background: #3730a3; }}
    section {{ margin: 28px 0; }}
    .send-bar {{
      display: flex;
      align-items: center;
      justify-content: flex-end;
      gap: 16px;
      padding: 16px 18px;
      margin: 28px 0;
      background: #eef0ff;
      border: 1px solid #c7cbf5;
      border-radius: 12px;
    }}
    .selected-count {{ color: #3730a3; font-weight: 600; }}
    .save-status {{ margin-right: auto; color: #475467; font-size: 13px; }}
    .save-status.success {{ color: #15803d; font-weight: 600; }}
    .save-status.error {{ color: #b42318; }}
    button:disabled {{ opacity: .6; cursor: not-allowed; }}
    .nav-link {{ color: #fff; font-weight: 600; text-decoration: underline; }}
    .analyze-bar {{ margin-bottom: 22px; }}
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
      grid-template-columns: auto minmax(0, 1fr) auto;
      align-items: start;
      gap: 14px;
      padding: 16px;
    }}
    .job-card[hidden] {{ display: none; }}
    .job-card.selectable {{ cursor: pointer; }}
    .job-card.selectable:hover {{ border-color: #a5b4fc; }}
    .job-card:has(.job-select:checked) {{ border-color: #6366f1; background: #f5f6ff; }}
    .job-select {{ width: 18px; height: 18px; margin: 4px 0 0; accent-color: #4338ca; }}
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
    @media (max-width: 700px) {{
      .summary {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .toolbar {{ align-items: stretch; flex-direction: column; }}
      .send-bar {{ flex-direction: column; align-items: stretch; text-align: center; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>Job opportunity review</h1>
    <p>Only new opportunities awaiting your decision are listed. Unchecked jobs are dismissed for good.</p>
    <p><a class="nav-link" href="/analysis">Analysis Results</a></p>
  </header>
  <main>
    <div id="sync-banner" class="sync-banner" role="status">
      <span class="sync-spinner"></span>
      <span id="sync-text" class="sync-text"></span>
      <button id="sync-update" type="button" hidden>Update dashboard</button>
      <button id="sync-dismiss" type="button" hidden>Dismiss</button>
    </div>
    <div class="send-bar analyze-bar">
      <span class="selected-count">{selected_count} selected job(s) waiting for analysis</span>
      <span id="analyze-status" class="save-status" role="status"></span>
      <button id="analyze-selected" type="button"{analyze_disabled}>Analyze Selected</button>
    </div>
    <div class="summary" aria-label="Opportunity totals">
      <div class="metric"><strong>{total_jobs}</strong><span>Pending jobs</span></div>
      <div class="metric auto"><strong>{len(auto_jobs)}</strong><span>AUTO candidates</span></div>
      <div class="metric review"><strong>{len(review_jobs)}</strong><span>REVIEW candidates</span></div>
      <div class="metric rejected"><strong>{len(rejected_jobs)}</strong><span>REJECTED candidates</span></div>
    </div>
    <div class="toolbar">
      <input id="job-search" type="search" placeholder="Search by title or company..." aria-label="Search by title or company">
    </div>
    {cls._render_section("🔥 Auto IA", "auto", auto_jobs, checked=True)}
    {cls._render_section("🤔 Revisión manual", "review", review_jobs, checked=False)}
    <div class="send-bar">
      <span id="selected-count" class="selected-count"></span>
      <span id="save-status" class="save-status" role="status"></span>
      <button id="send-to-ai" type="button"{send_disabled}>Send to AI</button>
    </div>
    {cls._render_section("❌ Descartadas", "rejected", rejected_jobs, checked=False)}
  </main>
  <script>
    (() => {{
      const completeEndpoint = {endpoint_json};
      const storageKey = "job-opportunity-review-selection-v2";
      const checkboxes = Array.from(document.querySelectorAll(".job-select:not(:disabled)"));
      const selectedCount = document.getElementById("selected-count");
      const saveStatus = document.getElementById("save-status");

      const readDraft = () => {{
        try {{
          const saved = JSON.parse(localStorage.getItem(storageKey) || "{{}}");
          return saved && typeof saved === "object" ? saved : {{}};
        }} catch (error) {{
          console.warn("Could not restore the draft selection.", error);
          return {{}};
        }}
      }};

      const writeDraft = () => {{
        const draft = {{}};
        checkboxes.forEach((checkbox) => {{
          draft[checkbox.dataset.jobId] = checkbox.checked;
        }});
        try {{
          localStorage.setItem(storageKey, JSON.stringify(draft));
        }} catch (error) {{
          console.warn("Could not save the draft selection.", error);
        }}
      }};

      const clearDraft = () => {{
        try {{
          localStorage.removeItem(storageKey);
        }} catch (error) {{
          console.warn("Could not clear the draft selection.", error);
        }}
      }};

      const updateSelectedCount = () => {{
        const total = checkboxes.filter((checkbox) => checkbox.checked).length;
        selectedCount.textContent = `${{total}} selected`;
      }};

      // Body accepted by POST /review/complete: every job on the page was
      // reviewed, and the checked ones are sent to AI.
      const reviewPayload = () => ({{
        selected: checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => checkbox.dataset.jobId),
        reviewed: Array.from(document.querySelectorAll(".job-card")).map((card) => card.dataset.jobId)
      }});

      const setStatus = (message, kind = "") => {{
        saveStatus.textContent = message;
        saveStatus.className = kind ? `save-status ${{kind}}` : "save-status";
      }};

      const draft = readDraft();
      checkboxes.forEach((checkbox) => {{
        const jobId = checkbox.dataset.jobId;
        if (Object.prototype.hasOwnProperty.call(draft, jobId)) {{
          checkbox.checked = draft[jobId] === true;
        }}
        checkbox.addEventListener("change", () => {{
          writeDraft();
          updateSelectedCount();
          setStatus("");
        }});
      }});
      updateSelectedCount();

      // Clicking anywhere on a card toggles its checkbox (links keep working).
      document.querySelectorAll(".job-card").forEach((card) => {{
        const checkbox = card.querySelector(".job-select:not(:disabled)");
        if (!checkbox) return;
        card.classList.add("selectable");
        card.addEventListener("click", (event) => {{
          if (event.target.closest("a, input, button")) return;
          if (String(window.getSelection()).length > 0) return;
          checkbox.checked = !checkbox.checked;
          checkbox.dispatchEvent(new Event("change"));
        }});
      }});

      document.getElementById("job-search").addEventListener("input", (event) => {{
        const query = event.target.value.trim().toLocaleLowerCase();
        document.querySelectorAll(".job-card").forEach((card) => {{
          const searchable = `${{card.dataset.title}} ${{card.dataset.company}}`.toLocaleLowerCase();
          card.hidden = !searchable.includes(query);
        }});
      }});

      const sendButton = document.getElementById("send-to-ai");
      sendButton.addEventListener("click", async () => {{
        if (sendButton.disabled) {{
          return;
        }}

        const payload = reviewPayload();
        const dismissed = payload.reviewed.length - payload.selected.length;
        const confirmed = window.confirm(
          `Send ${{payload.selected.length}} job(s) to AI and permanently dismiss ${{dismissed}} other job(s)?`
        );
        if (!confirmed) {{
          return;
        }}

        sendButton.disabled = true;
        setStatus("Processing...");
        try {{
          const response = await fetch(completeEndpoint, {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(payload)
          }});
          if (!response.ok) {{
            throw new Error(`HTTP ${{response.status}}`);
          }}
          clearDraft();
          checkboxes.forEach((checkbox) => {{ checkbox.disabled = true; }});
          setStatus("Review saved successfully.", "success");
        }} catch (error) {{
          console.warn("Could not save the review.", error);
          sendButton.disabled = false;
          setStatus(
            window.location.protocol === "file:"
              ? "Open this page from the running API (/review) to save the review."
              : "Could not save the review. Try again.",
            "error"
          );
        }}
      }});

      const analyzeButton = document.getElementById("analyze-selected");
      const analyzeStatus = document.getElementById("analyze-status");
      analyzeButton.addEventListener("click", async () => {{
        analyzeButton.disabled = true;
        analyzeStatus.className = "save-status";
        analyzeStatus.textContent = "Analyzing... this can take several minutes, keep this page open.";
        try {{
          const response = await fetch("/analysis/run", {{ method: "POST" }});
          if (!response.ok) {{
            const detail = await response.json().catch(() => ({{}}));
            throw new Error(detail.detail || `HTTP ${{response.status}}`);
          }}
          const result = await response.json();
          analyzeStatus.className = "save-status success";
          analyzeStatus.textContent =
            `Analyzed ${{result.analyzed}} job(s), ${{result.failed.length}} failed (kept as selected). ` +
            "Open Analysis Results.";
        }} catch (error) {{
          analyzeButton.disabled = false;
          analyzeStatus.className = "save-status error";
          analyzeStatus.textContent = `Analysis failed: ${{error.message}}`;
        }}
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

      // Selections are kept in localStorage, so reloading loses nothing.
      updateButton.addEventListener("click", () => window.location.reload());
      dismissButton.addEventListener("click", () => {{ banner.className = "sync-banner"; }});
      timer = setInterval(poll, 2000);
      poll();
    }})();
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
        checked: bool,
    ) -> str:
        cards = "".join(
            cls._render_card(job, category, checked)
            for job in jobs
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
        category: str,
        checked: bool,
    ) -> str:
        score = job.score if job.score is not None else 0
        score_class = "score-high" if score >= 80 else "score-mid" if score >= 50 else "score-low"
        title = html.escape(job.title, quote=True)
        company = html.escape(job.company or "", quote=True)
        job_id = html.escape(str(job.job_id), quote=True)
        checkbox = ""
        if category in ("auto", "review"):
            checked_attribute = " checked" if checked else ""
            checkbox = (
                f'<input class="job-select" type="checkbox" aria-label="Select {title}" '
                f'data-job-id="{job_id}"{checked_attribute}>'
            )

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
        return f"""<article class="job-card" data-job-id="{job_id}" data-title="{title}" data-company="{company}">
        {checkbox}
        <div class="job-content">
          <h3 class="job-title">{title_content}</h3>
          {detail_content}
        </div>
        <span class="score {score_class}">Score {score}</span>
      </article>"""
