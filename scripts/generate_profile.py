import json
import os
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

USERNAME = os.environ.get("GH_USERNAME", "Ayyan-Kaito-Kid")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_github_stats() -> dict:
    if not TOKEN:
        raise RuntimeError("Missing GH_TOKEN or GITHUB_TOKEN environment variable.")

    payload = json.dumps({
        "query": GRAPHQL_QUERY,
        "variables": {"login": USERNAME},
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-updater",
        },
        method="POST",
    )

    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    return data["data"]["user"]


def compute_monthly_totals(weeks: list) -> list[tuple[str, int]]:
    monthly = defaultdict(int)
    for week in weeks:
        for day in week["contributionDays"]:
            month_key = day["date"][:7]
            monthly[month_key] += day["contributionCount"]

    sorted_months = sorted(monthly.items())[-12:]
    result = []
    for ym, count in sorted_months:
        label = datetime.strptime(ym, "%Y-%m").strftime("%b")
        result.append((label, count))
    return result


def build_stats_svg(total_contribs: int, private_contribs: int, repo_count: int) -> str:
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="120" viewBox="0 0 800 120">
  <style>
    .bg {{ fill: #ffffff; stroke: #d0d7de; }}
    .title {{ font: 600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #57606a; }}
    .value {{ font: 700 28px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #24292f; }}
    .meta {{ font: 400 11px ui-monospace, SFMono-Regular, Menlo, monospace; fill: #6e7781; }}
    .divider {{ stroke: #d0d7de; }}
    @media (prefers-color-scheme: dark) {{
      .bg {{ fill: #0d1117; stroke: #30363d; }}
      .title {{ fill: #8b949e; }}
      .value {{ fill: #e6edf3; }}
      .meta {{ fill: #7d8590; }}
      .divider {{ stroke: #30363d; }}
    }}
  </style>
  <rect x="0.5" y="0.5" width="799" height="119" rx="8" class="bg" stroke-width="1"/>

  <text x="36" y="42" class="title">CONTRIBUTIONS (12M)</text>
  <text x="36" y="78" class="value">{total_contribs:,}</text>

  <line x1="270" y1="24" x2="270" y2="96" class="divider" stroke-width="1"/>

  <text x="306" y="42" class="title">PRIVATE ACTIVITY</text>
  <text x="306" y="78" class="value">{private_contribs:,}</text>

  <line x1="540" y1="24" x2="540" y2="96" class="divider" stroke-width="1"/>

  <text x="576" y="42" class="title">OWNED REPOS</text>
  <text x="576" y="78" class="value">{repo_count:,}</text>

  <text x="776" y="106" text-anchor="end" class="meta">Updated {updated}</text>
</svg>
"""


def build_monthly_chart_svg(monthly_data: list[tuple[str, int]]) -> str:
    width, height = 800, 210
    pad_left, pad_right, pad_top, pad_bottom = 44, 24, 44, 36
    chart_w = width - pad_left - pad_right
    chart_h = height - pad_top - pad_bottom

    max_val = max((v for _, v in monthly_data), default=1) or 1
    bar_slot = chart_w / max(len(monthly_data), 1)
    bar_w = bar_slot * 0.56

    bars_svg = []
    for idx, (label, val) in enumerate(monthly_data):
        bar_h = (val / max_val) * chart_h
        x = pad_left + idx * bar_slot + (bar_slot - bar_w) / 2
        y = pad_top + (chart_h - bar_h)
        cx = x + bar_w / 2

        bars_svg.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{max(bar_h, 2):.1f}" rx="3" class="bar"/>'
            f'<text x="{cx:.1f}" y="{y - 6:.1f}" text-anchor="middle" class="count">{val}</text>'
            f'<text x="{cx:.1f}" y="{height - 14}" text-anchor="middle" class="label">{label}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <style>
    .bg {{ fill: #ffffff; stroke: #d0d7de; }}
    .heading {{ font: 600 13px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #57606a; }}
    .bar {{ fill: #0969da; }}
    .count {{ font: 500 11px ui-monospace, SFMono-Regular, Menlo, monospace; fill: #57606a; }}
    .label {{ font: 500 11px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #57606a; }}
    .axis {{ stroke: #d0d7de; }}
    @media (prefers-color-scheme: dark) {{
      .bg {{ fill: #0d1117; stroke: #30363d; }}
      .heading {{ fill: #8b949e; }}
      .bar {{ fill: #2f81f7; }}
      .count {{ fill: #8b949e; }}
      .label {{ fill: #8b949e; }}
      .axis {{ stroke: #30363d; }}
    }}
  </style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" class="bg" stroke-width="1"/>
  <text x="24" y="26" class="heading">CONTRIBUTIONS PER MONTH (LAST 12 MONTHS)</text>
  <line x1="{pad_left}" y1="{pad_top + chart_h}" x2="{width - pad_right}" y2="{pad_top + chart_h}" class="axis" stroke-width="1"/>
  {"".join(bars_svg)}
</svg>
"""


def main():
    os.makedirs("assets", exist_ok=True)
    user = fetch_github_stats()

    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    private_contribs = user["contributionsCollection"]["restrictedContributionsCount"]
    repo_count = user["repositories"]["totalCount"]
    monthly_data = compute_monthly_totals(cal["weeks"])

    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(build_stats_svg(total_contribs, private_contribs, repo_count))

    with open("assets/monthly-activity.svg", "w", encoding="utf-8") as f:
        f.write(build_monthly_chart_svg(monthly_data))

    print("Generated assets/stats.svg and assets/monthly-activity.svg")


if __name__ == "__main__":
    main()
