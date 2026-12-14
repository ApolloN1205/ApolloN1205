from datetime import date, timedelta
from html.parser import HTMLParser
import html
import re
import urllib.request


class ContributionParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.active_date = None
        self.capture_text = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        day = attrs.get("data-date")
        if day:
            self.active_date = day
            count = attrs.get("data-count")
            label = attrs.get("aria-label", "")
            if count is None:
                match = re.search(r"(\d+) contributions?", label)
                if match:
                    count = match.group(1)
                elif "no contributions" in label.lower() or attrs.get("data-level") == "0":
                    count = "0"
            if count is not None:
                self.days[day] = int(count)
        if self.active_date and tag in ("title", "tool-tip"):
            self.capture_text = True

    def handle_data(self, data):
        if self.active_date and self.capture_text:
            match = re.search(r"(\d+) contributions?", data)
            if match:
                self.days[self.active_date] = int(match.group(1))

    def handle_endtag(self, tag):
        if tag in ("title", "tool-tip"):
            self.capture_text = False


def fetch_contributions(login, today):
    url = f"https://github.com/users/{login}/contributions?to={today.isoformat()}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 crimson-contribution-city"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        source = response.read().decode("utf-8", errors="replace")
    parser = ContributionParser()
    parser.feed(source)
    if len(parser.days) < 300:
        raise RuntimeError(
            f"Could not read the public contribution calendar ({len(parser.days)} days parsed)."
        )
    return parser.days


def render_city(days, login, today):
    sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    start = sunday - timedelta(weeks=52)
    dates = [start + timedelta(days=i) for i in range((today - start).days + 1)]
    total = sum(days.get(day.isoformat(), 0) for day in dates)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 390" role="img" aria-labelledby="city-title city-desc">',
        '<title id="city-title">Crimson contribution city</title>',
        f'<desc id="city-desc">Daily GitHub contributions for {html.escape(login)}, arranged by date over the last 53 calendar weeks.</desc>',
        '<defs><linearGradient id="background" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#130910"/><stop offset="1" stop-color="#08070a"/></linearGradient><filter id="glow"><feGaussianBlur stdDeviation="4"/></filter></defs>',
        '<rect width="1120" height="390" rx="14" fill="url(#background)"/>',
        '<text x="34" y="34" fill="#ff526b" font-family="monospace" font-size="15" letter-spacing="2">CONTRIBUTION CITY</text>',
        f'<text x="1084" y="34" fill="#b86a7c" font-family="monospace" font-size="12" text-anchor="end">{total:,} CONTRIBUTIONS · 53 WEEKS</text>',
        '<g fill="none" stroke="#431626" stroke-width="1" opacity=".8"><path d="M55 286 L575 62 L1095 286 L575 365 Z"/></g>'
    ]

    month_seen = set()
    for index, day in enumerate(dates):
        week = index // 7
        weekday = index % 7
        x = 58 + week * 19 - weekday * 5
        base_y = 286 - week * 1.45 + weekday * 10
        count = days.get(day.isoformat(), 0)
        height = 0 if count == 0 else min(70, 8 + round((count ** 0.5) * 10))
        if count == 0:
            front, side, top = "#241019", "#160b10", "#351321"
        elif count <= 2:
            front, side, top = "#762039", "#491225", "#a62a48"
        elif count <= 5:
            front, side, top = "#bd294b", "#74172f", "#ed3c5b"
        else:
            front, side, top = "#f04459", "#8c1833", "#ff8291"

        label = day.strftime("%a %d %b %Y")
        tooltip = html.escape(f"{label} — {count} contributions", quote=True)
        svg.append(
            f'<g><title>{tooltip}</title>'
            f'<path d="M{x} {base_y-height} l10 -5 v{height} l-10 5Z" fill="{front}"/>'
            f'<path d="M{x+10} {base_y-height-5} l6 4 v{height} l-6 -4Z" fill="{side}"/>'
            f'<path d="M{x} {base_y-height} l6 -4 l10 -1 l-6 5Z" fill="{top}"/>'
            f'</g>'
        )

        if day.day == 1 and day.strftime("%Y-%m") not in month_seen:
            month_seen.add(day.strftime("%Y-%m"))
            month_x = 58 + week * 19 - 8
            svg.append(
                f'<text x="{month_x}" y="58" fill="#d17a8c" font-family="monospace" font-size="10">{day.strftime("%b").upper()}</text>'
            )

    for row, label in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")):
        y = 286 + row * 10 - 4
        svg.append(f'<text x="18" y="{y}" fill="#8d5262" font-family="monospace" font-size="9">{label}</text>')

    svg.append('</svg>')
    return "".join(svg)


def main():
    login = "ApolloN1205"
    today = date.today()
    contributions = fetch_contributions(login, today)
    content = render_city(contributions, login, today)
    with open("assets/contribution-city.svg", "w", encoding="utf-8") as file:
        file.write(content + "\n")


if __name__ == "__main__":
    main()
