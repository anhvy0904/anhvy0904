"""Generate the profile chart using the GitHub Actions token and GitHub CLI."""
import calendar
import json
import os
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""
OUTPUT = Path(__file__).resolve().parents[1] / "assets/activity.svg"


def fetch_calendar(login):
    result = subprocess.check_output([
        "gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "login=" + login
    ])
    payload = json.loads(result)
    if payload.get("errors"):
        raise RuntimeError("GitHub returned incomplete contribution data")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {date.fromisoformat(day["date"]): day["contributionCount"]
            for week in weeks for day in week["contributionDays"]}


def render(counts, today):
    month = today.replace(day=1)
    months = [month]
    for _ in range(2):
        months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))

    cards = []
    total = 0
    for index, start in enumerate(months):
        length = calendar.monthrange(start.year, start.month)[1]
        cells = []
        subtotal = 0
        for offset in range(length):
            day = start + timedelta(days=offset)
            # Leave future days empty. GitHub may still be on yesterday in UTC.
            if day > today or (day == today and day not in counts):
                break
            n = counts[day]  # Fail before publishing if any past day is missing.
            if type(n) is not int or n < 0:
                raise ValueError(f"Invalid count for {day}")
            subtotal += n
            x, y = 24 + (offset % 8) * 39, 61 + (offset // 8) * 32
            color = ("#d6edf7" if not n else "#A0E0EF" if n < 4
                     else "#60C1E5" if n < 8 else "#005A9C")
            delay = (day - months[0]).days * 0.05
            effect = f' class="lit" style="animation-delay:{delay:.2f}s"' if n else ""
            cells.append(
                f'<rect x="{x}" y="{y}" width="31" height="25" rx="6" fill="{color}"{effect}>'
                f'<title>{day} · {n}</title></rect>'
            )
        total += subtotal
        label = start.strftime("%B %Y")
        print(f"{label}: {subtotal}")
        cards.extend([
            f'<g transform="translate({364 * index} 0)">',
            '<rect width="352" height="201" rx="22" fill="#eefaff"/>',
            f'<text x="24" y="42" font-size="24" font-weight="600">{label}</text>',
            f'<text x="328" y="42" font-size="24" text-anchor="end" font-weight="700">{subtotal}</text>',
            *cells, "</g>"
        ])
    content = "\n".join(cards)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="201" viewBox="0 0 1080 201" role="img">
<title>{total} GitHub contributions from {months[0]:%B %Y} to {today:%B %Y}</title>
<style>
text{{font-family:"Segoe UI",Arial,sans-serif;fill:#005A9C}}
@media(prefers-reduced-motion:no-preference){{.lit{{animation:ripple 8s ease-in-out infinite}}}}
@keyframes ripple{{0%,15%,100%{{opacity:1}}7%{{opacity:.52}}}}
</style>
{content}
</svg>
"""


if __name__ == "__main__":
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "anhvy0904")
    today = datetime.now(timezone(timedelta(hours=7))).date()
    svg = render(fetch_calendar(owner), today)
    ElementTree.fromstring(svg)
    OUTPUT.write_text(svg, encoding="utf-8", newline="\n")
