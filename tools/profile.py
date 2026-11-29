"""Everything the profile shows, in one place.

Edit the text here, then run `python tools/build.py` (or let the GitHub
Action do it). Colours live in THEMES; every SVG reads from them.
"""

from pathlib import Path

LOGIN = "venus999999"
SITE = "venus-dev.fr"

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE = ROOT / "cache"
DATA = CACHE / "data.json"
ASCII = ASSETS / "avatar_ascii.json"

# key   = titles, keys, Pac-Man (the avatar's red)
# value = what each key is set to
# dots  = dot leaders and other quiet marks
THEMES = {
    "dark": {
        "page": "#0d1117",
        "bg": "#161b22",
        "border": "#30363d",
        "fg": "#c9d1d9",
        "key": "#ff4b3e",
        "value": "#a5d6ff",
        "dots": "#616e7f",
        "art": "#ff4b3e",
    },
    "light": {
        "page": "#ffffff",
        "bg": "#f6f8fa",
        "border": "#d0d7de",
        "fg": "#24292f",
        "key": "#cf222e",
        "value": "#0a3069",
        "dots": "#8c959f",
        "art": "#cf222e",
    },
}

# Claude's own colour: the chasers keep it in both themes.
CLAUDE_CORAL = "#d97757"

# The neofetch block, top to bottom. None draws an empty line.
# ("section", title) draws a ruled heading.
SYSTEM = [
    ("OS", "Windows 11"),
    ("Uptime", "Sur GitHub depuis {since}"),
    ("Shell", "PowerShell, Git Bash"),
    ("Kernel", "Full-stack JavaScript"),
    ("IDE", "VS Code, Claude Code"),
    None,
    ("Langages.Code", "TypeScript, JavaScript, Python"),
    ("Langages.Web", "HTML, CSS, SQL, Go, Lua"),
    ("Stack.Front", "React, Next.js, Vite, Tailwind"),
    ("Stack.Back", "Node.js, Express, Socket.io"),
    ("Stack.Data", "PostgreSQL, Prisma, SQLite"),
    ("Langues", "Français"),
    None,
    ("Focus.Web", "Streaming, SaaS, API"),
    ("Focus.Jeux", "FiveM, Roblox"),
    ("Focus.Bots", "Discord, automatisation"),
    ("Focus.Créa", "Blender, motion design"),
    ("section", "Contact"),
    ("Site", SITE),
    ("GitHub", f"github.com/{LOGIN}"),
    ("section", "Stats GitHub"),
]

# Stats rows: two (label, data key) pairs per row.
STATS = [
    (("Contributions", "total"), ("Activité privée", "private")),
    (("12 derniers mois", "year"), ("Série record", "streak")),
    (("Jours actifs", "active_days"), ("Abonnés", "followers")),
]

# Buttons under the card: (label, url, icon)
LINKS = [
    ("PORTFOLIO", f"https://{SITE}", "terminal"),
    ("PROJETS", f"https://github.com/{LOGIN}?tab=repositories", "folder"),
    ("GITHUB", f"https://github.com/{LOGIN}", "github"),
]
