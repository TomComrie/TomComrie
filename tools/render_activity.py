#!/usr/bin/env python3
"""Render the public GitHub contribution calendar as a standalone SVG."""
import argparse
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree

LOGO = (
    "https://images.ctfassets.net/eag9z2l5md8w/47naG2KjljOlgTdhCtp0BM/"
    "07ccff54ecc074ee4a85f1fd8bf55e5f/fe492-formula-e-logo-lockup.svg"
)
PALETTE = ("#22252b", "#624632", "#a66d46", "#e5b85f", "#e5f341")


class ContributionDays(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.heading = []
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "h2" and fields.get("id") == "js-contribution-activity-description":
            self.in_heading = True
        if tag == "td" and "data-date" in fields and fields.get("data-level") in ("0", "1", "2", "3", "4"):
            self.days[date.fromisoformat(fields["data-date"])] = int(fields["data-level"])

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_heading = False

    def handle_data(self, text):
        if self.in_heading:
            self.heading.append(text)


def gen4_lockup(artwork):
    logo = ElementTree.fromstring(artwork)
    paths = []
    for shape in logo.iter():
        if shape.tag.rsplit("}", 1)[-1] == "path":
            attrs = " ".join(f'{key}="{escape(value, quote=True)}"' for key, value in shape.attrib.items()
                             if key in {"d", "fill", "fill-rule", "clip-rule", "transform"})
            paths.append(f"<path {attrs}/>")
    if not paths:
        raise ValueError("Formula E logo contains no SVG paths")
    viewbox = escape(logo.attrib["viewBox"], quote=True)
    return f'<svg x="691" y="38" width="200" height="21" viewBox="{viewbox}">{"".join(paths)}</svg>'


def render(document, username, artwork):
    parser = ContributionDays()
    parser.feed(document)
    total_match = re.fullmatch(r"\s*(\d[\d,]*)\s+contributions?\s+in the last year\s*", "".join(parser.heading))
    if not total_match:
        raise ValueError("Could not read GitHub’s contribution total")
    total = int(total_match[1].replace(",", ""))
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
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="276" viewBox="0 0 1040 276" role="img" aria-labelledby="title desc">
<title id="title">@{username} · Formula E GEN4 contribution calendar</title>
<desc id="desc">GitHub reports {total:,} contributions in the last year for @{username}, with {active_days} active days between {start} and {end}. Copper to lime shows increasing activity.</desc>
<rect x=".5" y=".5" width="1039" height="275" rx="16" fill="#0e0f13" stroke="#353941"/>
<path d="M35 42h23" stroke="#e5f341" stroke-width="3" stroke-linecap="round"/>
<rect x="679" y="28" width="224" height="41" rx="7" fill="#f4f2ea"/>
{gen4_lockup(artwork)}
<g font-family="Arial, Helvetica, sans-serif">
<text x="71" y="50" font-size="28" font-weight="700" fill="#f1eee8">@{username}</text>
<text x="34" y="77" font-size="14" fill="#b4b5bc"><tspan font-size="20" font-weight="700" fill="#e5f341">{total:,}</tspan> contributions in the last year</text>
<text x="921" y="57" font-size="24" font-weight="800" letter-spacing="2" fill="#e5f341">GEN4</text>
<g font-size="12" fill="#b4b5bc">{''.join(months)}<text x="34" y="131">Mon</text><text x="34" y="165">Wed</text><text x="34" y="199">Fri</text></g>
<text x="34" y="245" font-size="13" fill="#b4b5bc">{start} to {end} · {active_days} active days</text>
<text x="840" y="245" font-size="12" fill="#b4b5bc">Less</text><text x="971" y="245" font-size="12" fill="#b4b5bc">More</text>
</g>
<path d="M34 224h972" stroke="#30333a"/>
{''.join(cells)}{legend}
</svg>
'''


def fetch(url):
    request = Request(url, headers={"User-Agent": "TomComrie-profile-card"})
    with urlopen(request, timeout=20) as response:
        return response.read()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--user", default="TomComrie-Kiro", help="GitHub account name")
    cli.add_argument("--calendar", type=Path, help="Saved copy of the account’s public calendar HTML")
    cli.add_argument("--logo", type=Path, help="Saved copy of the official Formula E SVG lockup")
    cli.add_argument("--output", type=Path, help="Output SVG path (default: assets/contributions-<user>-gen4.svg)")
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z\d](?:[A-Za-z\d-]{0,37}[A-Za-z\d])?", args.user, re.ASCII):
        cli.error("invalid GitHub username")
    if args.calendar:
        calendar = args.calendar.read_text(encoding="utf-8")
    else:
        calendar = fetch(f"https://github.com/users/{args.user}/contributions").decode("utf-8")
    artwork = args.logo.read_bytes() if args.logo else fetch(LOGO)
    default = Path(__file__).resolve().parents[1] / "assets" / f"contributions-{args.user.lower()}-gen4.svg"
    (args.output or default).write_text(render(calendar, args.user, artwork), encoding="utf-8")
