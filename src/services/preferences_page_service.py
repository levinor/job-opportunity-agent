import html

from models.job_feedback import Feedback, reason_label
from services.page_nav import NAV_CSS, render_header
from services.preference_learning_service import (
    HANDS_ON_FAMILIES,
    PreferenceLearningService,
    PreferenceProfile,
)


class PreferencesPageService:

    def __init__(self, learning: PreferenceLearningService) -> None:
        self.learning = learning

    def render_preferences_page(self) -> str:
        return self._render_page(self.learning.build_profile())

    @staticmethod
    def _list(items: list[tuple[str, int]], empty: str = "No data yet") -> str:
        if not items:
            return f'<p class="empty">{empty}</p>'
        rows = "".join(
            f"<li>{html.escape(name)} <span class=\"count\">{count}</span></li>"
            for name, count in items
        )
        return f"<ol>{rows}</ol>"

    @classmethod
    def _render_page(cls, profile: PreferenceProfile) -> str:
        families = profile.family_distribution()
        learned = profile.learned_families()
        preferred_families = [
            (name, liked - rejected) for name, liked, rejected in learned if liked > rejected
        ]
        preferred_families.sort(key=lambda item: (-item[1], item[0]))
        rejected_families = [
            (name, rejected - liked) for name, liked, rejected in learned if rejected > liked
        ]
        rejected_families.sort(key=lambda item: (-item[1], item[0]))

        liked_reasons = [
            (reason_label(r, Feedback.INTERESTING), n) for r, n in profile.top_reasons(False)
        ]
        rejected_reasons = [
            (reason_label(r, Feedback.NOT_INTERESTING), n) for r, n in profile.top_reasons(True)
        ]

        distribution_rows = "".join(
            f"<tr><td>{html.escape(name)}</td><td>{liked}</td><td>{rejected}</td>"
            f"<td>{100 * liked / (liked + rejected):.0f}%</td></tr>"
            for name, liked, rejected in families
        ) or '<tr><td colspan="4">No decisions yet</td></tr>'

        hands_on_rejected = sum(
            rejected for name, _liked, rejected in families if name in HANDS_ON_FAMILIES
        )

        return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Learned preferences</title>
  <style>
    :root {{ font-family: Inter, "Segoe UI", Arial, sans-serif; color: #182230; background: #f4f6fa; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; }}
    {NAV_CSS}
    main {{ width: min(1180px, calc(100% - 40px)); margin: 26px auto 60px; display: grid; gap: 16px; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }}
    .card {{ padding: 18px; background: #fff; border: 1px solid #e3e8f0; border-radius: 12px; }}
    .metric strong {{ display: block; font-size: 26px; }}
    .metric span {{ color: #667085; font-size: 13px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
    h2 {{ margin: 0 0 10px; font-size: 17px; }}
    ol {{ margin: 0; padding-left: 22px; line-height: 1.7; }}
    .count {{ margin-left: 6px; padding: 1px 8px; border-radius: 999px; background: #e0e7ff; color: #3730a3; font-size: 12px; font-weight: 700; }}
    .rejected .count {{ background: #fee4e2; color: #b42318; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ padding: 8px; border-bottom: 1px solid #eaecf0; text-align: left; }}
    .empty {{ color: #667085; }}
  </style>
</head>
<body>
  {render_header("preferences", "Learned preferences", "Heuristic profile built from your 👍 / 👎 decisions (no AI involved).")}
  <main>
    <div class="metrics">
      <div class="card metric"><strong>{profile.total_decisions}</strong><span>Total decisions</span></div>
      <div class="card metric"><strong>{profile.interesting_count}</strong><span>Interesting jobs</span></div>
      <div class="card metric"><strong>{profile.rejected_count}</strong><span>Rejected jobs</span></div>
      <div class="card metric"><strong>{profile.accepted_pct:.0f}%</strong><span>Accepted</span></div>
      <div class="card metric"><strong>{profile.rejected_pct:.0f}%</strong><span>Rejected</span></div>
      <div class="card metric"><strong>{100 * profile.remote_ratio:.0f}%</strong><span>Remote ratio (interesting jobs)</span></div>
    </div>
    <div class="grid">
      <div class="card"><h2>Preferred role family</h2>{cls._list(preferred_families)}</div>
      <div class="card rejected"><h2>Most frequently rejected role family</h2>{cls._list(rejected_families)}
        <p class="empty">Hands-on rejections: {hands_on_rejected}</p></div>
      <div class="card"><h2>Most liked titles</h2>{cls._list(profile.top_titles(profile.liked_jobs))}</div>
      <div class="card rejected"><h2>Most rejected titles</h2>{cls._list(profile.top_titles(profile.rejected_jobs))}</div>
      <div class="card"><h2>Most liked companies</h2>{cls._list(profile.top_liked("company"))}</div>
      <div class="card rejected"><h2>Most rejected companies</h2>{cls._list(profile.top_rejected("company"))}</div>
      <div class="card"><h2>Preferred locations</h2>{cls._list(profile.top_liked("location"))}</div>
      <div class="card"><h2>Most frequent "interesting" reasons</h2>{cls._list(liked_reasons, "No reasons tagged yet")}</div>
      <div class="card rejected"><h2>Most frequent rejection reasons</h2>{cls._list(rejected_reasons, "No reasons tagged yet")}</div>
      <div class="card"><h2>Role family distribution</h2>
        <table><thead><tr><th>Family</th><th>👍</th><th>👎</th><th>Accepted</th></tr></thead>
        <tbody>{distribution_rows}</tbody></table></div>
    </div>
  </main>
</body>
</html>
"""
