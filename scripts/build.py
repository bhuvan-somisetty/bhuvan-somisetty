"""Build the SVG cards used in the profile README.

Section titles come from the data in this file. The stats card uses live numbers
from the GitHub search API; without a token they fall back to data/stats.json.
The profile card keeps the ASCII portrait from gh.crafter.run and puts the quote
next to it, set in Playfair Display (subset in data/fonts, SIL OFL).

    python scripts/build.py            # live numbers if GH_TOKEN is set
    python scripts/build.py --offline  # cached numbers only
"""

import base64
import collections
import re
import datetime
import json
import math
import os
import pathlib
import sys
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

USER = "bhuvan-somisetty"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE = ROOT / "data" / "stats.json"
FONTS = ROOT / "data" / "fonts"

BG = "#0B0B0C"
PANEL = "#111113"
LINE = "#26262B"
INK = "#F2ECE4"
MUTED = "#A39C93"
FAINT = "#6E6862"
RED = "#E5242A"
RED_DIM = "#5C1114"

SERIF = "Georgia, 'Times New Roman', serif"
SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, 'SF Mono', Consolas, 'Liberation Mono', Menlo, monospace"

W = 880


def svg(width, height, body, defs="", style="", title=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
        f"<defs>{defs}</defs>"
        + (f"<style>{style}</style>" if style else "")
        + body
        + "</svg>\n"
    )


def panel(width, height, radius=14):
    return (
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{radius}" '
        f'fill="{PANEL}" stroke="{LINE}"/>'
    )


def text(x, y, value, size, color=INK, family=SANS, weight=400, anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
        f'fill="{color}" text-anchor="{anchor}" {extra}>{escape(value)}</text>'
    )


def write(name, content):
    path = ASSETS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------
# section titles


SECTIONS = [
    ("01", "Open source", "section-open-source.svg"),
    ("02", "Projects", "section-projects.svg"),
    ("03", "Tools I use", "section-stack.svg"),
    ("04", "Connect", "section-connect.svg"),
]


def build_sections():
    h = 64
    for number, title, name in SECTIONS:
        body = (
            text(2, 40, number, 13, RED, MONO, 600, extra='letter-spacing="2"')
            + text(40, 42, title, 28, INK, SERIF)
            + f'<rect x="40" y="56" width="{W - 40}" height="1" fill="{LINE}"/>'
            + f'<rect x="40" y="56" width="36" height="1" fill="{RED}"/>'
        )
        write(name, svg(W, h, body, title=title))


# --------------------------------------------------------------------------
# live numbers


def search_count(query, token):
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": query, "per_page": 1}
    )
    return api(url, token)["total_count"]


def search_repos(query, token):
    repos = []
    for page in range(1, 11):
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
            {"q": query, "per_page": 100, "page": page}
        )
        items = api(url, token)["items"]
        repos += [i["repository_url"].split("/repos/", 1)[1] for i in items]
        if len(items) < 100:
            break
    return repos


def api(url, token):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": USER,
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def load_stats(offline):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if offline or not token:
        return json.loads(CACHE.read_text(encoding="utf-8"))

    query = f"type:pr author:{USER} is:merged -user:{USER}"
    repos = search_repos(query, token)
    counts = collections.Counter(repos)
    stats = {
        "updated": datetime.date.today().isoformat(),
        "merged": search_count(query, token),
        "repos": len(counts),
        "orgs": len({r.split("/")[0] for r in counts}),
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8", newline="\n")
    return stats


# --------------------------------------------------------------------------
# stats


def build_stats(stats):
    h = 168
    cells = [
        (f"{stats['merged']}", "merged pull requests", "in projects I don't own"),
        (f"{stats['repos']}", "repositories", "outside my own account"),
        (f"{stats['orgs']}", "organisations", "on GitHub"),
    ]
    body = panel(W, h)
    col = W / len(cells)
    for i, (number, label, sub) in enumerate(cells):
        x = 32 + i * col
        if i:
            body += f'<rect x="{i * col}" y="28" width="1" height="92" fill="{LINE}"/>'
        body += text(x, 80, number, 46, RED if i == 0 else INK, SANS, 300)
        body += text(x, 106, label, 14, INK)
        body += text(x, 126, sub, 13, MUTED)
    body += text(
        W - 28, h - 18, f"updated {stats['updated']} from the GitHub search API", 11, FAINT, MONO, anchor="end"
    )
    write("stats.svg", svg(W, h, body, title=f"{stats['merged']} merged pull requests in {stats['repos']} repositories"))


def wave(x_from, x_to, mid, amp, length, phase=0.0):
    pts = []
    steps = int(abs(x_to - x_from))
    for k in range(steps + 1):
        x = x_from + (x_to - x_from) * k / steps
        pts.append(f"{x:.1f},{mid + amp * math.sin(2 * math.pi * (x - x_from) / length + phase):.1f}")
    return "M" + " L".join(pts)


def build_portfolio_button():
    # a red clay pill in the middle, with waves running out to both edges
    w, h, bw, bh = W, 96, 300, 62
    x, y = (w - bw) / 2, 14
    mid = y + bh / 2
    serif = "'Playfair', Georgia, serif"
    defs = (
        '<filter id="drop" x="-20%" y="-40%" width="140%" height="190%">'
        '<feDropShadow dx="0" dy="10" stdDeviation="9" flood-color="#000" flood-opacity="0.55"/></filter>'
        '<filter id="clay" x="0" y="0" width="100%" height="100%">'
        '<feOffset dx="5" dy="6" in="SourceAlpha" result="o1"/><feGaussianBlur stdDeviation="5" in="o1" result="b1"/>'
        '<feComposite operator="arithmetic" k2="-1" k3="1" in="b1" in2="SourceAlpha" result="hi"/>'
        '<feFlood flood-color="#FF8A80" flood-opacity="0.9"/><feComposite operator="in" in2="hi" result="light"/>'
        '<feOffset dx="-5" dy="-7" in="SourceAlpha" result="o2"/><feGaussianBlur stdDeviation="6" in="o2" result="b2"/>'
        '<feComposite operator="arithmetic" k2="-1" k3="1" in="b2" in2="SourceAlpha" result="sh"/>'
        '<feFlood flood-color="#7A1416" flood-opacity="0.8"/><feComposite operator="in" in2="sh" result="shade"/>'
        '<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="light"/><feMergeNode in="shade"/></feMerge>'
        "</filter>"
        f'<linearGradient id="fadeL" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{RED}" stop-opacity="0"/><stop offset="1" stop-color="{RED}"/></linearGradient>'
        f'<linearGradient id="fadeR" x1="1" y1="0" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{RED}" stop-opacity="0"/><stop offset="1" stop-color="{RED}"/></linearGradient>'
        f'<linearGradient id="creamL" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{INK}" stop-opacity="0"/><stop offset="1" stop-color="{INK}" stop-opacity="0.45"/></linearGradient>'
        f'<linearGradient id="creamR" x1="1" y1="0" x2="0" y2="0">'
        f'<stop offset="0" stop-color="{INK}" stop-opacity="0"/><stop offset="1" stop-color="{INK}" stop-opacity="0.45"/></linearGradient>'
    )
    gap = 14
    left = (12, x - gap)
    right = (w - 12, x + bw + gap)
    waves = ""
    for (a, b), red, cream in ((left, "fadeL", "creamL"), (right, "fadeR", "creamR")):
        waves += f'<path d="{wave(b, a, mid, 15, 96)}" fill="none" stroke="url(#{red})" stroke-width="3" stroke-linecap="round"/>'
        waves += f'<path d="{wave(b, a, mid, 9, 96, 2.4)}" fill="none" stroke="url(#{cream})" stroke-width="1.4" stroke-linecap="round"/>'
    body = (
        f"<style>{font_face('Playfair', 'playfair-italic.woff', 'italic')}</style>"
        + waves
        + f'<g filter="url(#drop)"><rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="31" fill="{RED}" filter="url(#clay)"/></g>'
        + text(w / 2, y + 40, "Personal portfolio", 25, "#FFF4EA", serif, 500, anchor="middle", extra='font-style="italic"')
    )
    write("portfolio.svg", svg(w, h, body, defs=defs, title="Personal portfolio"))


# --------------------------------------------------------------------------
# connect buttons (logos from Simple Icons, CC0, in data/icons)


CONNECT = [
    ("linkedin", "LinkedIn"),
    ("x", "X"),
    ("instagram", "Instagram"),
    ("gmail", "Email"),
    ("leetcode", "LeetCode"),
    ("orcid", "ORCID"),
]


def build_connect():
    w, h = 200, 52
    for icon, label in CONNECT:
        source = (ROOT / "data" / "icons" / f"{icon}.svg").read_text(encoding="utf-8")
        path = re.search(r'<path[^>]*\sd="([^"]+)"', source).group(1)
        body = (
            f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="26" fill="{PANEL}" stroke="{LINE}"/>'
            f'<g transform="translate(24 15) scale(0.92)"><path d="{path}" fill="{RED}"/></g>'
            + text(62, 32, label, 16, INK, SANS, 500)
            + text(w - 24, 32, "↗", 15, FAINT, SANS, anchor="end")
        )
        write(f"connect/{icon}.svg", svg(w, h, body, title=label))


# --------------------------------------------------------------------------
# profile card


CARD_THEMES = {
    "dark": {"ink": "#F2ECE4", "red": "#E5242A", "muted": "#8B949E", "rule": "#30363D"},
    "light": {"ink": "#1F2328", "red": "#C8191F", "muted": "#57606A", "rule": "#D0D7DE"},
}


def fetch_ascii(theme):
    raw = ROOT / "data" / f"ascii-{theme}.svg"
    url = f"https://gh.crafter.run/{USER}?theme={theme}"
    req = urllib.request.Request(url, headers={"User-Agent": USER})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8")
        if "<svg" in body and 'x="28"' in body:
            raw.write_text(body, encoding="utf-8", newline="\n")
    except OSError as err:
        print(f"keeping cached {theme} card: {err}")
    return raw.read_text(encoding="utf-8")


def font_face(family, file, style):
    data = base64.b64encode((FONTS / file).read_bytes()).decode("ascii")
    return (
        f"@font-face{{font-family:'{family}';font-style:{style};"
        f"src:url(data:font/woff;base64,{data}) format('woff')}}"
    )


def build_card(theme, offline):
    raw = (ROOT / "data" / f"ascii-{theme}.svg").read_text(encoding="utf-8") if offline else fetch_ascii(theme)
    c = CARD_THEMES[theme]
    width = float(re.search(r'<svg[^>]*\bwidth="([\d.]+)"', raw).group(1))
    # keep the frame and the portrait (x="28"), drop the stats panel on the right
    kept = re.sub(r'\s*<text x="(?!28")[^"]*"[^>]*>.*?</text>', "", raw, flags=re.S)
    x = 500
    serif = "'Playfair', Georgia, serif"
    style = (
        font_face("Playfair", "playfair.woff", "normal")
        + font_face("Playfair", "playfair-italic.woff", "italic")
    )
    quote = (
        f"<style>{style}</style>"
        + text(x, 150, "ALWAYS CHOOSE", 14, c["muted"], MONO, 600, extra='letter-spacing="6"')
        + text(x - 4, 226, "the harder right", 66, c["red"], serif, 500, extra='font-style="italic"')
        + text(x, 268, "than", 24, c["muted"], serif, 500, extra='font-style="italic"')
        + f'<rect x="{x + 62}" y="260" width="{width - x - 110:.0f}" height="1" fill="{c["rule"]}"/>'
        + text(x - 4, 334, "the easier wrong", 66, c["ink"], serif, 500, extra='font-style="italic"')
        + f'<rect x="{x}" y="372" width="48" height="2" fill="{c["red"]}"/>'
        + text(x, 412, "Easy choices don’t build legends,", 22, c["muted"], serif)
        + text(x, 442, "but hard choices do.", 22, c["red"], serif)
    )
    out = kept.replace("</svg>", quote + "\n</svg>")
    out = out.replace('aria-label="ASCII GitHub profile card for bhuvan-somisetty"',
                      'aria-label="Always choose the harder right than the easier wrong"')
    (ROOT / f"{theme}_mode.svg").write_text(out, encoding="utf-8", newline="\n")


def main():
    offline = "--offline" in sys.argv
    stats = load_stats(offline)
    build_sections()
    build_stats(stats)
    build_portfolio_button()
    build_connect()
    build_card("dark", offline)
    build_card("light", offline)
    print(f"built cards: {stats['merged']} merged PRs, {stats['repos']} repos, {stats['orgs']} orgs")


if __name__ == "__main__":
    main()
