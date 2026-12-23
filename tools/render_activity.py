#!/usr/bin/env python3
"""Render the public GitHub contribution calendar as a standalone SVG."""
import argparse
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

PALETTE = ("#21262d", "#0e4429", "#006d32", "#26a641", "#39d353")


class ContributionDays(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "data-date" in fields and fields.get("data-level") in ("0", "1", "2", "3", "4"):
            self.days[date.fromisoformat(fields["data-date"])] = int(fields["data-level"])


def render(document, username):
    parser = ContributionDays()
    parser.feed(document)
    days = parser.days
    if not 350 <= len(days) <= 380:
        raise ValueError(f"Expected roughly a year of contribution days; got {len(days)}")
    start, end = min(days), max(days)
    if (end - start).days + 1 != len(days):
        raise ValueError("Contribution calendar has missing days")

    sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    months, cells = [], []
    for day, level in sorted(days.items()):
        col, row = divmod((day - sunday).days, 7)
        x, y = 72 + col * 17, 104 + row * 17
        hint = f"{day.isoformat()}: GitHub activity level {level} of 4"
        cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="2" fill="{PALETTE[level]}"><title>{hint}</title></rect>')
        if day.day == 1 or (day == start and day.day <= 14):
            months.append(f'<text x="{x}" y="94">{escape(day.strftime("%b"))}</text>')

    active_days = sum(level > 0 for level in days.values())
    username = escape(username)
    legend = "".join(f'<rect x="{877+i*17}" y="234" width="13" height="13" rx="2" fill="{color}"/>'
                     for i, color in enumerate(PALETTE))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="266" viewBox="0 0 1040 266" role="img" aria-labelledby="title desc">
<title id="title">@{username} · GitHub contributions</title>
<desc id="desc">Public contribution calendar for @{username}, with {active_days} active days between {start} and {end}. Brighter green means more activity.</desc>
<rect x=".5" y=".5" width="1039" height="265" rx="16" fill="#0d1117" stroke="#30363d"/>
<g font-family="Arial, Helvetica, sans-serif">
<text x="34" y="45" font-size="26" font-weight="700" fill="#f0f6fc">@{username}</text>
<text x="34" y="68" font-size="13" fill="#b1bac4">Public GitHub contributions</text>
<g font-size="12" fill="#b1bac4">{''.join(months)}<text x="34" y="131">Mon</text><text x="34" y="165">Wed</text><text x="34" y="199">Fri</text></g>
<text x="34" y="245" font-size="13" fill="#b1bac4">{start} to {end} · {active_days} active days</text>
<text x="840" y="245" font-size="12" fill="#b1bac4">Less</text><text x="971" y="245" font-size="12" fill="#b1bac4">More</text>
</g>
<path d="M34 224h972" stroke="#30363d"/>
{''.join(cells)}{legend}
</svg>
'''


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--user", default="TomComrie-Kiro", help="GitHub account name")
    cli.add_argument("--calendar", type=Path, help="Saved copy of the account’s public calendar HTML")
    cli.add_argument("--output", type=Path, help="Output SVG path (default: assets/contributions-<user>.svg)")
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z\d](?:[A-Za-z\d-]{0,37}[A-Za-z\d])?", args.user, re.ASCII):
        cli.error("invalid GitHub username")
    if args.calendar:
        calendar = args.calendar.read_text(encoding="utf-8")
    else:
        request = Request(f"https://github.com/users/{args.user}/contributions", headers={"User-Agent": "TomComrie-profile-card"})
        with urlopen(request, timeout=20) as response:
            calendar = response.read().decode("utf-8")
    default = Path(__file__).resolve().parents[1] / "assets" / f"contributions-{args.user.lower()}.svg"
    (args.output or default).write_text(render(calendar, args.user), encoding="utf-8")
