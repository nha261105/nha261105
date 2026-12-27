"""Draw the GitHub contribution calendar as an animated neural network (SVG).

Each day is a node, each week a layer. Busier days are bigger, brighter nodes.
A signal sweeps left to right along the links between busy days, then fires
through a small hidden layer into one output node labelled "AI Engineer".

Usage:
  GITHUB_TOKEN=... python3 neural.py <user> <out_dir>
  python3 neural.py --sample <calendar.json> <out_dir>   (offline test)
"""
import json
import os
import sys
import urllib.request

QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { weekday contributionLevel } }
      }
    }
  }
}"""

LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

THEMES = {
    "dark": {"idle": "#21262d", "core": "#c7d2fe", "edge": "#6366F1", "link": "#58a6ff", "text": "#c7d2fe", "spark": "#e0e7ff"},
    "light": {"idle": "#d0d7de", "core": "#818cf8", "edge": "#4338ca", "link": "#2563eb", "text": "#4338ca", "spark": "#4338ca"},
}

SX, SY, PAD = 13.6, 17, 16      # column step, row step, margin
WAVE, SWEEP = 5.0, 3.8           # loop length, time for the signal to cross the grid
HIDDEN_X, OUT_X, WIDTH = 748, 792, 840
FONT = "'JetBrains Mono','SFMono-Regular',Consolas,Menlo,monospace"


def fetch(user, token):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = json.load(res)
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def grid(weeks):
    """Return a list of columns, each a list of 7 levels (None where the day does not exist)."""
    cols = []
    for week in weeks:
        col = [None] * 7
        for day in week["contributionDays"]:
            col[day["weekday"]] = LEVEL.get(day["contributionLevel"], 0)
        cols.append(col)
    return cols


def blink(begin, low, high, attr="opacity"):
    return (f'<animate attributeName="{attr}" values="{low};{high};{low};{low}" keyTimes="0;.06;.24;1" '
            f'dur="{WAVE}s" begin="{begin:.2f}s" repeatCount="indefinite"/>')


def spark(x1, y1, x2, y2, begin, color, r=1.6, travel=0.35):
    """A small dot that runs along a link once per loop."""
    k = travel / WAVE
    return (f'<circle r="{r}" fill="{color}" opacity="0">'
            f'<animateMotion path="M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}" keyPoints="0;1;1" keyTimes="0;{k:.3f};1" '
            f'calcMode="linear" dur="{WAVE}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.01;{k:.3f};{k+.01:.3f};1" '
            f'dur="{WAVE}s" begin="{begin:.2f}s" repeatCount="indefinite"/></circle>')


def render(cols, theme):
    t = THEMES[theme]
    n = len(cols)
    h = round(PAD * 2 + 6 * SY + 18)
    mid = PAD + 3 * SY
    xy = lambda c, r: (PAD + c * SX, PAD + r * SY)
    when = lambda c: c / max(n - 1, 1) * SWEEP
    links, nodes, sparks = [], [], []

    for c, col in enumerate(cols):
        for r, lvl in enumerate(col):
            if lvl is None:
                continue
            x, y = xy(c, r)
            if lvl == 0:
                nodes.append(f'<circle cx="{x:.1f}" cy="{y}" r="1.8" fill="{t["idle"]}"/>')
                continue
            nodes.append(f'<circle cx="{x:.1f}" cy="{y}" r="{2 + lvl * 0.9:.2f}" fill="url(#n)" opacity=".3">'
                         f'{blink(when(c), .3, 1)}</circle>')
            if lvl >= 2 and c + 1 < n:
                for r2, lvl2 in enumerate(cols[c + 1]):
                    if lvl2 is not None and lvl2 >= 3 and abs(r2 - r) <= 2:
                        x2, y2 = xy(c + 1, r2)
                        links.append(f'<line x1="{x:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y2}" stroke="{t["link"]}" '
                                     f'stroke-width=".8" opacity=".08">{blink(when(c), .08, .7)}</line>')
                        if lvl >= 3:
                            sparks.append(spark(x, y, x2, y2, when(c), t["spark"], travel=SWEEP / n))

    # last week -> hidden layer -> output node "AI Engineer"
    hidden = [mid - 1.6 * SY, mid, mid + 1.6 * SY]
    fire = SWEEP + 0.1
    last = n - 1
    for r, lvl in enumerate(cols[last] if n else []):
        if lvl:
            x, y = xy(last, r)
            for hy in hidden:
                links.append(f'<line x1="{x:.1f}" y1="{y}" x2="{HIDDEN_X}" y2="{hy:.1f}" stroke="{t["link"]}" '
                             f'stroke-width=".7" opacity=".1">{blink(fire, .1, .6)}</line>')
    for hy in hidden:
        links.append(f'<line x1="{HIDDEN_X}" y1="{hy:.1f}" x2="{OUT_X}" y2="{mid}" stroke="{t["link"]}" '
                     f'stroke-width="1" opacity=".15">{blink(fire + .25, .15, .9)}</line>')
        nodes.append(f'<circle cx="{HIDDEN_X}" cy="{hy:.1f}" r="4.5" fill="url(#n)" opacity=".35">{blink(fire + .15, .35, 1)}</circle>')
        sparks.append(spark(HIDDEN_X, hy, OUT_X, mid, fire + .25, t["spark"], r=2, travel=.3))
    halo = (f'<circle cx="{OUT_X}" cy="{mid}" r="9" fill="none" stroke="{t["edge"]}" stroke-width="2" opacity="0">'
            f'<animate attributeName="r" values="9;9;26;26" keyTimes="0;.001;.3;1" dur="{WAVE}s" begin="{fire + .55:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;.8;0;0" keyTimes="0;.001;.3;1" dur="{WAVE}s" begin="{fire + .55:.2f}s" repeatCount="indefinite"/></circle>')
    out = (f'<circle cx="{OUT_X}" cy="{mid}" r="9" fill="url(#n)" opacity=".55">{blink(fire + .55, .55, 1)}</circle>'
           f'<text x="{OUT_X}" y="{mid + 30}" text-anchor="middle" font-family="{FONT}" font-size="11" '
           f'font-weight="700" fill="{t["text"]}">AI Engineer</text>')
    defs = (f'<defs><radialGradient id="n"><stop offset="0" stop-color="{t["core"]}"/>'
            f'<stop offset="1" stop-color="{t["edge"]}"/></radialGradient></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{h}" viewBox="0 0 {WIDTH} {h}">'
            f'<title>Contribution graph drawn as a neural network that fires into "AI Engineer"</title>{defs}'
            f'{"".join(links)}{"".join(nodes)}{"".join(sparks)}{halo}{out}</svg>\n')


def main(argv):
    if len(argv) == 4 and argv[1] == "--sample":
        with open(argv[2]) as f:
            weeks = json.load(f)
        out = argv[3]
    elif len(argv) == 3:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        weeks = fetch(argv[1], token)
        out = argv[2]
    else:
        raise SystemExit(__doc__)
    cols = grid(weeks)
    os.makedirs(out, exist_ok=True)
    for theme, name in (("dark", "neural-dark.svg"), ("light", "neural.svg")):
        with open(os.path.join(out, name), "w") as f:
            f.write(render(cols, theme))
    print(f"wrote {len(cols)} weeks to {out}")


if __name__ == "__main__":
    main(sys.argv)
