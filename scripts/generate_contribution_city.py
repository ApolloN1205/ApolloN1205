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
                match = re.search(r"(\d+) contributions?", label, re.IGNORECASE)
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
            match = re.search(r"(\d+) contributions?", data, re.IGNORECASE)
            if match:
                self.days[self.active_date] = int(match.group(1))
            elif "no contributions" in data.lower():
                self.days[self.active_date] = 0

    def handle_endtag(self, tag):
        if tag in ("title", "tool-tip"):
            self.capture_text = False


def fetch_contributions(login, today):
    url = f"https://github.com/users/{login}/contributions?to={today.isoformat()}"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 contribution-city-renderer"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        source = response.read().decode("utf-8", errors="replace")

    parser = ContributionParser()
    parser.feed(source)

    if len(parser.days) < 300:
        raise RuntimeError(
            f"GitHub returned an incomplete contribution calendar ({len(parser.days)} days parsed)."
        )

    return parser.days


def contribution_colour(count):
    if count == 0:
        return "#241019", "#160b10", "#351321", "#5b2638"
    if count <= 2:
        return "#762039", "#491225", "#a62a48", "#e84a68"
    if count <= 5:
        return "#bd294b", "#74172f", "#ed3c5b", "#ff7188"
    if count <= 12:
        return "#df3154", "#851b36", "#ff526f", "#ff9aaa"
    return "#fa4264", "#a51d40", "#ff8298", "#ffc0cb"


def render_city(days, login, today):
    current_sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    first_sunday = current_sunday - timedelta(weeks=52)
    dates = [first_sunday + timedelta(days=offset) for offset in range((today - first_sunday).days + 1)]
    total = sum(days.get(day.isoformat(), 0) for day in dates)
    week_count = (len(dates) + 6) // 7

    width, height = 1240, 570
    origin_x, origin_y = 112.0, 392.0
    week_dx, week_dy = 19.5, -2.15
    day_dx, day_dy = -8.0, 15.0

    def point(week, weekday):
        return origin_x + week * week_dx + weekday * day_dx, origin_y + week * week_dy + weekday * day_dy

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="city-title city-desc">',
        '<title id="city-title">Crimson contribution city</title>',
        f'<desc id="city-desc">A live isometric city showing {html.escape(login)}\'s GitHub contributions for each day across the latest {week_count} calendar weeks. Each building represents one date.</desc>',
        '<defs>',
        '<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#160812"/><stop offset=".58" stop-color="#0d080e"/><stop offset="1" stop-color="#08070b"/></linearGradient>',
        '<linearGradient id="horizon" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#3b1022" stop-opacity="0"/><stop offset=".5" stop-color="#ff315c" stop-opacity=".35"/><stop offset="1" stop-color="#3b1022" stop-opacity="0"/></linearGradient>',
        '<filter id="soft-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="3"/></filter>',
        '</defs>',
        f'<rect width="{width}" height="{height}" rx="18" fill="url(#bg)"/>',
        '<path d="M28 62 H1212" stroke="#4a172a" stroke-width="1"/>',
        '<text x="34" y="38" fill="#ff526f" font-family="monospace" font-size="16" letter-spacing="3">CRIMSON / CONTRIBUTION CITY</text>',
        f'<text x="1206" y="38" fill="#d17a8c" font-family="monospace" font-size="12" text-anchor="end">{total:,} CONTRIBUTIONS  /  {week_count} WEEKS</text>',
        '<text x="34" y="82" fill="#8d5262" font-family="monospace" font-size="10" letter-spacing="1">DAILY ACTIVITY // OLDEST → LATEST</text>',
        '<path d="M30 510 H1210" stroke="url(#horizon)" stroke-width="1"/>'
    ]

    corners = [point(0, 0), point(week_count - 1, 0), point(week_count - 1, 6), point(0, 6)]
    plane = " ".join(f"{x:.1f},{y:.1f}" for x, y in corners)
    svg.append(f'<polygon points="{plane}" fill="#120a12" fill-opacity=".72" stroke="#572036" stroke-width="1"/>')

    for week in range(week_count):
        x1, y1 = point(week, 0)
        x2, y2 = point(week, 6)
        svg.append(f'<path d="M{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f}" stroke="#421729" stroke-width=".65" opacity=".8"/>')

    for weekday in range(7):
        x1, y1 = point(0, weekday)
        x2, y2 = point(week_count - 1, weekday)
        svg.append(f'<path d="M{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f}" stroke="#421729" stroke-width=".65" opacity=".65"/>')

    month_seen = set()
    for index, day in enumerate(dates):
        week = index // 7
        weekday = index % 7
        x, base_y = point(week, weekday)
        count = days.get(day.isoformat(), 0)
        tower_height = 3 if count == 0 else min(92, 8 + round((count ** 0.58) * 11))
        front, side, roof, window = contribution_colour(count)

        left = x
        top_y = base_y - tower_height
        svg.append(f'<g><title>{html.escape(day.strftime("%A %d %B %Y"))}: {count} contributions</title>')

        svg.append(f'<path d="M{left:.1f} {top_y:.1f} l10 -5 v{tower_height} l-10 5 Z" fill="{front}" stroke="#ff526f" stroke-opacity=".22" stroke-width=".45"/>')
        svg.append(f'<path d="M{left+10:.1f} {top_y-5:.1f} l6 4 v{tower_height} l-6 -4 Z" fill="{side}"/>')
        svg.append(f'<path d="M{left:.1f} {top_y:.1f} l6 -4 l10 -1 l-6 5 Z" fill="{roof}"/>')

        if count > 0 and tower_height >= 19:
            window_y = base_y - 9
            while window_y > top_y + 5:
                svg.append(f'<path d="M{left+2:.1f} {window_y:.1f} l4 -2 v3 l-4 2 Z" fill="{window}" opacity=".9"/>')
                window_y -= 9
            svg.append(f'<path d="M{left+12:.1f} {top_y+5:.1f} v{max(4, tower_height-12)}" stroke="#ff6b86" stroke-width=".8" opacity=".8"/>')

        if count >= 13:
            mast_top = top_y - 12
            svg.append(f'<path d="M{left+5:.1f} {top_y:.1f} V{mast_top:.1f}" stroke="#ff526f" stroke-width="1" opacity=".9"/>')
            svg.append(f'<circle cx="{left+5:.1f}" cy="{mast_top:.1f}" r="2" fill="#ff8da0"/>')
            svg.append(f'<circle cx="{left+5:.1f}" cy="{mast_top:.1f}" r="5" fill="#ff315c" opacity=".35" filter="url(#soft-glow)"/>')

        svg.append('</g>')

        month_key = day.strftime("%Y-%m")
        if day.day == 1 and month_key not in month_seen:
            month_seen.add(month_key)
            label_x, _ = point(week, 0)
            svg.append(f'<text x="{label_x:.1f}" y="105" fill="#d17a8c" font-family="monospace" font-size="10" text-anchor="middle">{day.strftime("%b").upper()}</text>')
            svg.append(f'<path d="M{label_x:.1f} 112 v8" stroke="#8e2945" stroke-width="1"/>')

    for weekday, label in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")):
        x, y = point(0, weekday)
        svg.append(f'<text x="28" y="{y+3:.1f}" fill="#a15b70" font-family="monospace" font-size="9">{label}</text>')

    legend_y = 540
    svg.append(f'<text x="34" y="{legend_y}" fill="#8d5262" font-family="monospace" font-size="9">ACTIVITY</text>')
    legend = [("#241019", "0"), ("#762039", "1–2"), ("#bd294b", "3–5"), ("#df3154", "6–12"), ("#fa4264", "13+")]
    for i, (colour, label) in enumerate(legend):
        lx = 112 + i * 86
        svg.append(f'<rect x="{lx}" y="{legend_y-9}" width="10" height="10" rx="1" fill="{colour}" stroke="#ff526f" stroke-opacity=".35"/>')
        svg.append(f'<text x="{lx+16}" y="{legend_y}" fill="#b8798a" font-family="monospace" font-size="9">{label}</text>')

    svg.append(f'<text x="1206" y="{legend_y}" fill="#704252" font-family="monospace" font-size="9" text-anchor="end">{first_sunday:%d %b %Y} — {today:%d %b %Y}</text>')
    svg.append('</svg>')
    return "\n".join(svg)


def main():
    login = "ApolloN1205"
    today = date.today()
    contributions = fetch_contributions(login, today)
    content = render_city(contributions, login, today)
    with open("assets/contribution-city.svg", "w", encoding="utf-8") as file:
        file.write(content + "\n")


if __name__ == "__main__":
    main()
