import html

NAV_ITEMS = (
    ("review", "/review", "Review"),
    ("preferences", "/preferences", "Learned Preferences"),
)

NAV_CSS = """
    .page-header {
      padding: 22px max(24px, calc((100vw - 1180px) / 2)) 28px;
      color: #fff;
      background: linear-gradient(120deg, #172554, #312e81 68%, #4338ca);
    }
    .page-header h1 { margin: 14px 0 6px; font-size: clamp(25px, 4vw, 34px); }
    .page-header p { margin: 0; color: #dbe4ff; }
    .page-nav { display: flex; flex-wrap: wrap; gap: 6px; }
    .page-nav a {
      padding: 7px 14px; border-radius: 999px; color: #dbe4ff;
      font-weight: 600; text-decoration: none; background: #ffffff1f;
    }
    .page-nav a:hover { background: #ffffff33; }
    .page-nav a[aria-current="page"] { color: #312e81; background: #fff; }
"""


def render_header(active: str, title: str, subtitle: str) -> str:
    links = "".join(
        '<a href="{}"{}>{}</a>'.format(
            href, ' aria-current="page"' if key == active else "", label
        )
        for key, href, label in NAV_ITEMS
    )
    return (
        '<header class="page-header">'
        f'<nav class="page-nav" aria-label="Pages">{links}</nav>'
        f"<h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></header>"
    )
