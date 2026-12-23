#!/usr/bin/env python3
"""Render a snapshot of the contribution levels visible on the public profile."""
import argparse
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

PROFILE = "https://github.com/users/TomComrie/contributions"
LOGO = (
    "https://images.ctfassets.net/eag9z2l5md8w/47naG2KjljOlgTdhCtp0BM/"
    "07ccff54ecc074ee4a85f1fd8bf55e5f/fe492-formula-e-logo-lockup.svg"
)
PALETTE = ("#22252B", "#624632", "#A66D46", "#E5B85F", "#E5F341")


class ContributionDays(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "data-date" in fields and fields.get("data-level") in "0 1 2 3 4".split():
            self.days[date.fromisoformat(fields["data-date"])] = int(fields["data-level"])


def get(url):
    with urlopen(Request(url, headers={"User-Agent": "TomComrie-profile-card"}), timeout=20) as response:
        return response.read()


def render(document, artwork):
    parser = ContributionDays()
    parser.feed(document)
    days = parser.days
    if not 350 <= len(days) <= 380:
        raise ValueError(f"Expected roughly one year of contribution cells; got {len(days)}")
    start, end = min(days), max(days)
    sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    months, cells = [], []
    last_label = -100
    for day, level in sorted(days.items()):
        col, row = divmod((day - sunday).days, 7)
        x, y = 70 + col * 17, 120 + row * 17
        hint = f"{day.isoformat()}: GitHub activity level {level} of 4"
        cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="2" fill="{PALETTE[level]}"><title>{hint}</title></rect>')
        if (day == start or day.day == 1) and x - last_label >= 36:
            months.append(f'<text x="{x}" y="109">{escape(day.strftime("%b"))}</text>')
            last_label = x

    logo = ElementTree.fromstring(artwork)
    viewbox = logo.attrib["viewBox"]
    # Embed only the shape and styling attributes in the published vector lockup.
    paths = []
    for shape in logo.iter():
        if shape.tag.rsplit("}", 1)[-1] == "path":
            attrs = " ".join(f'{key}="{escape(value, quote=True)}"' for key, value in shape.attrib.items()
                             if key in {"d", "fill", "fill-rule", "clip-rule", "transform"})
            paths.append(f"<path {attrs}/>")
    if not paths:
        raise ValueError("Formula E logo contains no SVG paths")
    legend = "".join(f'<rect x="{867+i*17}" y="250" width="13" height="13" rx="2" fill="{c}"/>'
                     for i,c in enumerate(PALETTE))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="286" viewBox="0 0 1040 286" role="img" aria-labelledby="title desc">
<title id="title">Tom Comrie’s GitHub activity · Formula E GEN4</title>
<desc id="desc">Snapshot of the contribution levels visible on GitHub from {start} to {end}. Dark grey means no activity; copper through lime show increasing levels.</desc>
<rect x=".5" y=".5" width="1039" height="285" rx="16" fill="#0e0f13" stroke="#353941"/>
<path d="M40 49h25" stroke="#e5f341" stroke-width="3" stroke-linecap="round"/>
<g font-family="Arial, Helvetica, sans-serif">
<text x="77" y="59" font-size="30" font-weight="700" fill="#f1eee8">GitHub activity</text>
<text x="42" y="85" font-size="13" fill="#b4b5bc">@TomComrie · Public profile snapshot</text>
<g font-size="12" fill="#b4b5bc">{''.join(months)}<text x="32" y="148">Mon</text><text x="32" y="182">Wed</text><text x="32" y="216">Fri</text></g>
<text x="42" y="260" font-size="12" fill="#b4b5bc">{start.isoformat()} – {end.isoformat()}</text>
<text x="833" y="260" font-size="12" fill="#b4b5bc">Less</text><text x="959" y="260" font-size="12" fill="#b4b5bc">More</text>
</g>
<rect x="675" y="29" width="224" height="41" rx="7" fill="#f4f2ea"/>
<svg x="687" y="39" width="200" height="21" viewBox="{escape(viewbox,quote=True)}">{''.join(paths)}</svg>
<text x="917" y="59" fill="#e5f341" font-family="Arial, Helvetica, sans-serif" font-weight="800" font-size="24" letter-spacing="2">GEN4</text>
<path d="M42 242h956" stroke="#30333a"/>
{''.join(cells)}{legend}
</svg>\n'''


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--calendar", type=Path, help="Saved copy of the public GitHub calendar HTML")
    cli.add_argument("--logo", type=Path, help="Saved copy of the official Formula E SVG lockup")
    args = cli.parse_args()
    calendar = args.calendar.read_text() if args.calendar else get(PROFILE).decode()
    artwork = args.logo.read_bytes() if args.logo else get(LOGO)
    target = Path(__file__).resolve().parents[1] / "assets" / "contributions-gen4.svg"
    target.write_text(render(calendar, artwork), encoding="utf-8")
