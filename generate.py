#!/usr/bin/env python3
"""Génère profile-card.svg : art ASCII coloré + terminal animé (identité, stats, langages, projets récents)."""
import os, json, datetime, urllib.request
from html import escape
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

USER  = os.environ.get("GH_USER", "Amgt2302")
TOKEN = os.environ.get("GH_TOKEN", "")
IMAGE = "profile.jpg"

NAME  = "Anthony Mignot"
ROLE  = "Developer · Systems & security"
SITE  = "anthonymignot.fr"

COMMAND = "github-profile --user Amgt2302 --all"
SEGMENTS = 25                # segments d'une barre de langage (1 segment = 4 %)
SEG_STEP = 0.045             # délai entre deux segments (effet « chargement »)
LOAD_TIME = 1.5             # durée de l'écran de chargement (s)
DOT_COLS = 190              # résolution du portrait (points en largeur)
PITCH = 3.0                  # espacement des points en px
DOT_W = 2.0                  # diamètre d'un point
BAND = 6                     # lignes de points révélées ensemble
COLORS = 24                  # taille de la palette du portrait
FONT_SIZE = 13
PAD = 24
PANEL_W = 580
BAR_W = 240
LABEL_X = 150                # colonne des valeurs (identité / stats)

LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "HTML": "#e34c26", "CSS": "#563d7c", "Java": "#b07219", "C": "#555555",
    "C++": "#f34b7d", "C#": "#178600", "Go": "#00ADD8", "Rust": "#dea584",
    "Shell": "#89e051", "PHP": "#4F5D95", "Ruby": "#701516", "Kotlin": "#A97BFF",
    "Swift": "#F05138", "Dart": "#00B4AB", "Vue": "#41b883",
    "Jupyter Notebook": "#DA5B0B", "Dockerfile": "#384d54",
}


def api(url, data=None):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "User-Agent": "profile-card",
        "Accept": "application/vnd.github+json",
    })
    if data is not None:
        req.data = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def contributions(since, until):
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar { totalContributions }
        }
      }
    }"""
    res = api("https://api.github.com/graphql", {
        "query": query,
        "variables": {"login": USER,
                      "from": since.isoformat() + "Z",
                      "to": until.isoformat() + "Z"},
    })
    return res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]


def get_repos():
    repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    return [r for r in repos if not r.get("fork")]


def get_stats(repos):
    user = api(f"https://api.github.com/users/{USER}")
    now = datetime.datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    year_start = now - datetime.timedelta(days=365)
    return {
        "repos": user["public_repos"],
        "followers": user["followers"],
        "month": contributions(month_start, now),
        "year": contributions(year_start, now),
        "stars": sum(r.get("stargazers_count", 0) for r in repos),
        "since": user["created_at"][:4],
    }


def get_recent(repos, top=3):
    ranked = sorted(repos, key=lambda r: r["pushed_at"], reverse=True)[:top]
    return [(r["name"], r.get("language") or "—", r["pushed_at"][:10]) for r in ranked]


def get_languages(repos, top=5):
    """Additionne les octets par langage sur tous tes dépôts non-forkés."""
    totals = {}
    for repo in repos:
        for lang, size in api(repo["languages_url"]).items():
            totals[lang] = totals.get(lang, 0) + size
    total = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:top]
    return [(name, size * 100 / total) for name, size in ranked]


def dot_art():
    """Portrait en demi-teinte de points : netteté d'une image, rendu terminal.
    Renvoie une liste de lignes ; chaque ligne est la liste des x (en indices) où un point est allumé."""
    src = Image.open(IMAGE).convert("RGB")
    w, h = src.size
    rows = max(1, round(DOT_COLS * h / w))
    src = src.resize((DOT_COLS, rows), Image.LANCZOS)

    # Forme : tramage sur la luminance (net, contrasté)
    gray = ImageOps.autocontrast(src.convert("L"), cutoff=2)
    gray = ImageEnhance.Contrast(gray).enhance(1.25)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=1.2, percent=140, threshold=2))
    on = gray.convert("1").load()               # Floyd–Steinberg

    # Couleur : image d'origine, plus vive, réduite à une palette pour garder un SVG léger
    col = ImageEnhance.Color(src).enhance(1.5)
    col = ImageEnhance.Brightness(col).enhance(1.35)
    col = col.quantize(colors=COLORS, method=Image.MEDIANCUT).convert("RGB").load()

    return [[(x, "#%02x%02x%02x" % col[x, y]) for x in range(DOT_COLS) if on[x, y]]
            for y in range(rows)]


STYLE = """
<style>
  .win   { fill: #0d1117; stroke: #30363d; }
  .t     { fill: #e6edf3; }
  .m     { fill: #8b949e; }
  .k     { fill: #79c0ff; }
  .a     { fill: #7ee787; }
  .track { fill: #21262d; }
  .rule  { stroke: #30363d; }
  .dots  { fill: none; stroke-width: 2; stroke-linecap: round; }
  .l    { opacity: 0; animation: fade 0.4s ease forwards; }
  .bar  { transform-box: fill-box; transform-origin: left center; transform: scaleX(0);
          animation: grow 1.2s cubic-bezier(.2,.8,.2,1) forwards; }
  .cur  { animation: blink 1s steps(1) infinite; }
  .ch   { fill-opacity: 0; animation: chin 0.01s forwards; }
  .load { opacity: 0; animation: loading 1.5s linear forwards; }
  .dot  { fill-opacity: 0.15; animation: dotp 0.9s ease-in-out infinite; }
  .pbar { fill: #7ee787; transform-box: fill-box; transform-origin: left center; transform: scaleX(0);
          animation: grow 1.4s linear forwards; }
  @keyframes chin  { to { fill-opacity: 1; } }
  @keyframes loading { 0% { opacity: 0; } 6% { opacity: 1; } 94% { opacity: 1; } 100% { opacity: 0; } }
  @keyframes dotp  { 50% { fill-opacity: 1; } }
  @keyframes fade  { to { opacity: 1; } }
  @keyframes grow  { to { transform: scaleX(1); } }
  @keyframes blink { 50% { opacity: 0; } }
</style>"""


def build_panel(px, stats, langs, recent, y0, t0):
    """Construit la colonne d'infos ; renvoie (éléments SVG, y final)."""
    out = []
    state = {"delay": t0}

    def prompt(y, text):
        state["delay"] += 0.25
        out.append(f'<text x="{px + 24}" y="{y}" font-size="15" class="l a" '
                   f'style="animation-delay:{state["delay"]:.2f}s">{escape(text)}</text>')

    def row(y, label, value, value_class="t"):
        # pas d'incrément : tout un bloc apparaît d'un coup, pas ligne par ligne
        out.append(f'<g class="l" style="animation-delay:{state["delay"]:.2f}s">'
                   f'<text x="{px + 24}" y="{y}" font-size="14" class="k">{escape(label)}</text>'
                   f'<text x="{px + LABEL_X + 60}" y="{y}" font-size="14" class="{value_class}">{escape(value)}</text>'
                   f'</g>')

    def rule(y):
        out.append(f'<line class="rule" x1="{px + 24}" y1="{y}" x2="{px + PANEL_W - 24}" y2="{y}"/>')

    y = y0 + 12
    prompt(y, "$ whoami")
    y += 30
    row(y, "Name", NAME); y += 26
    row(y, "Role", ROLE); y += 26
    row(y, "Web", SITE); y += 26
    row(y, "Member since", stats["since"]); y += 22
    rule(y); y += 28

    prompt(y, "$ stats")
    y += 30
    row(y, "Public repos", str(stats["repos"])); y += 26
    row(y, "Stars", str(stats["stars"])); y += 26
    row(y, "Followers", str(stats["followers"])); y += 26
    row(y, "This month", f"{stats['month']} contributions"); y += 26
    row(y, "Last 12 months", f"{stats['year']} contributions"); y += 22
    rule(y); y += 28

    prompt(y, "$ languages --top")
    y += 30
    max_pct = max((p for _, p in langs), default=1)
    d = state["delay"]
    for n, (name, pct) in enumerate(langs):
        color = LANG_COLORS.get(name, "#8b949e")
        filled = max(1, round(pct / 100 * SEGMENTS))      # segments allumés = % réel
        seg_pitch = BAR_W / SEGMENTS
        start = d + 0.3 + n * 0.25
        # nom, piste et pourcentage fixes dès le début du bloc ; les segments s'allument un à un
        out.append(
            f'<g class="l" style="animation-delay:{d:.2f}s">'
            f'<text x="{px + 24}" y="{y + 4}" font-size="14" class="t">{escape(name)}</text>'
            f'<text x="{px + 170 + BAR_W + 14}" y="{y + 4}" font-size="14" class="m">{pct:.1f}%</text>'
            + "".join(f'<rect class="track" x="{px + 170 + s * seg_pitch:.1f}" y="{y - 8}" '
                      f'width="{seg_pitch - 2:.1f}" height="12" rx="2"/>' for s in range(SEGMENTS))
            + '</g>'
            + "".join(f'<rect x="{px + 170 + s * seg_pitch:.1f}" y="{y - 8}" width="{seg_pitch - 2:.1f}" '
                      f'height="12" rx="2" fill="{color}" fill-opacity="0">'
                      f'<set attributeName="fill-opacity" to="1" begin="{start + s * SEG_STEP:.2f}s" fill="freeze"/>'
                      f'</rect>' for s in range(filled))
        )
        y += 30
    state["delay"] = d + 0.3 + len(langs) * 0.25 + SEGMENTS * SEG_STEP
    y += -2
    rule(y); y += 28

    prompt(y, "$ git log --recent")
    y += 30
    for name, lang, date in recent:
        out.append(f'<g class="l" style="animation-delay:{state["delay"]:.2f}s">'
                   f'<text x="{px + 24}" y="{y}" font-size="14" class="t">{escape(name)}</text>'
                   f'<text x="{px + 270}" y="{y}" font-size="14" class="m">{escape(lang)}</text>'
                   f'<text x="{px + PANEL_W - 24}" y="{y}" font-size="14" class="m" '
                   f'text-anchor="end">{escape(date)}</text></g>')
        y += 26

    y += 6
    out.append(f'<text x="{px + 24}" y="{y}" font-size="18" class="cur a">▌</text>')
    return out, y + 18


def build_svg(stats, langs, recent):
    art = dot_art()
    art_w = DOT_COLS * PITCH
    art_h = len(art) * PITCH

    # Chronologie (secondes) : frappe de la commande -> chargement -> affichage du profil
    t_type = 0.4
    t_load = t_type + len(COMMAND) * 0.045 + 0.4
    t_show = t_load + LOAD_TIME

    y_cmd, y_load, y0 = 82, 110, 142          # commande, ligne de chargement (fixe), contenu
    px = PAD + art_w + 30                     # colonne d'infos
    panel, panel_end = build_panel(px, stats, langs, recent, y0, t_show)
    H = int(max(y0 + art_h + PAD, panel_end + PAD))
    W = int(px + PANEL_W + PAD)
    art_top = y0 + (H - PAD - y0 - art_h) / 2  # portrait centré dans la zone de contenu
    mono = "font-family=\"Menlo,Consolas,'Courier New',monospace\""

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'viewBox="0 0 {W} {H}" {mono} font-size="{FONT_SIZE}">',
           STYLE,
           f'<rect class="win" x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12"/>',
           f'<line class="rule" x1="0" y1="46" x2="{W}" y2="46"/>']

    # --- Barre de titre ---
    for k, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        out.append(f'<circle cx="{26 + k * 22}" cy="24" r="6" fill="{c}" fill-opacity="0.9"/>')
    out.append(f'<text x="{W / 2}" y="28" font-size="12" class="m" text-anchor="middle">'
               f'{escape(USER)} — zsh — 120×40</text>')

    # --- Commande tapée en direct ---
    chars = "".join(f'<tspan class="ch t" style="animation-delay:{t_type + i * 0.045:.3f}s">{escape(c)}</tspan>'
                    for i, c in enumerate(COMMAND))
    out.append(f'<text x="{PAD}" y="{y_cmd}" font-size="15" xml:space="preserve">'
               f'<tspan class="ch a" style="animation-delay:0.15s">$ </tspan>{chars}</text>')

    # --- Chargement (à emplacement fixe), puis confirmation au même endroit ---
    out.append(
        f'<g class="load" style="animation-delay:{t_load:.2f}s">'
        f'<text x="{PAD}" y="{y_load}" font-size="14" class="m" xml:space="preserve">Loading profile'
        f'<tspan class="dot" style="animation-delay:0s">.</tspan>'
        f'<tspan class="dot" style="animation-delay:.18s">.</tspan>'
        f'<tspan class="dot" style="animation-delay:.36s">.</tspan></text>'
        + "".join(f'<rect class="track" x="{PAD + 160 + s * 9}" y="{y_load - 10}" width="7" height="9" rx="2"/>'
                  for s in range(20))
        + "".join(f'<rect class="a" x="{PAD + 160 + s * 9}" y="{y_load - 10}" width="7" height="9" rx="2" '
                  f'fill-opacity="0"><set attributeName="fill-opacity" to="1" '
                  f'begin="{t_load + 0.05 + s * (LOAD_TIME - 0.2) / 20:.2f}s" fill="freeze"/></rect>'
                  for s in range(20))
        + '</g>')
    out.append(f'<text class="l a" style="animation-delay:{t_show:.2f}s" x="{PAD}" y="{y_load}" '
               f'font-size="14">✔ Profile loaded <tspan class="m">— github.com/{escape(USER)}</tspan></text>')

    # --- Portrait en points (une bande à la fois, de haut en bas) ---
    by_color = {}
    for j, row in enumerate(art):
        y = art_top + (j + 0.5) * PITCH
        for i, c in row:
            by_color.setdefault(c, []).append(f"M{PAD + (i + 0.5) * PITCH:.1f} {y:.1f}h0")
    out.append(f'<g class="l dots" style="animation-delay:{t_show:.2f}s;animation-duration:0.9s">')
    out.extend(f'<path stroke="{c}" d="{"".join(d)}"/>' for c, d in by_color.items())
    out.append("</g>")

    out.extend(panel)
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    if TOKEN:
        repos = get_repos()
        stats = get_stats(repos)
        langs = get_languages(repos)
        recent = get_recent(repos)
    else:
        stats = {"repos": 0, "followers": 0, "month": 0, "year": 0, "stars": 0, "since": "—"}
        langs = [("Python", 50.0), ("JavaScript", 30.0), ("HTML", 20.0)]
        recent = [("My-Portfolio", "CSS", "2026-01-01"), ("Air-Platformer", "JavaScript", "2026-01-01")]
    with open("profile-card.svg", "w", encoding="utf-8") as f:
        f.write(build_svg(stats, langs, recent))
    print("profile-card.svg généré")
