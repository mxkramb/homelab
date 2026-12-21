#!/usr/bin/env python3
"""Draw the architecture diagram of the README as SVG, one light and one dark.

Logos come from Simple Icons (CC0), stored in docs/diagram/icons/. Run:
    python3 -I tools/diagram.py            # writes docs/diagram/*.svg
    python3 -I tools/diagram.py --check    # fails if the files are out of date
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "diagram"
ICONS = OUT / "icons"

W, H = 1100, 680

THEMES = {
    "light": dict(
        bg="#ffffff", text="#1f2328", muted="#59636e", card="#ffffff", line="#59636e",
        cloud=("#f6f8fa", "#d1d9e0"), node=("#f6f8fa", "#818b98"),
        cluster=("#eef4fe", "#326ce5"), admin=("#f8f5ff", "#8250df"),
        loop="#bf8700", pull="#326ce5", github="#181717",
    ),
    "dark": dict(
        bg="#0d1117", text="#f0f6fc", muted="#9198a1", card="#151b23", line="#9198a1",
        cloud=("#151b23", "#3d444d"), node=("#10151c", "#656c76"),
        cluster=("#0f1d33", "#4f84ec"), admin=("#1a1430", "#a371f7"),
        loop="#d29922", pull="#4f84ec", github="#f0f6fc",
    ),
}

BRAND = {
    "kubernetes": "#326CE5", "k3s": "#FFC61C", "argo": "#EF7B4D", "helm": "#0F1689",
    "ansible": "#EE0000", "githubactions": "#2088FF", "renovate": "#1A1F6C",
    "git": "#F05032", "linux": "#FCC624",
}
# Brand colours too dark to read on a dark background.
DARK_OVERRIDE = {"helm": "#8b9cf4", "renovate": "#7f8cf0"}

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def icon_path(name):
    svg = (ICONS / f"{name}.svg").read_text()
    match = re.search(r'<path d="([^"]+)"', svg)
    if not match:
        raise SystemExit(f"no path in {name}.svg")
    return match.group(1)


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Canvas:
    def __init__(self, theme):
        self.t = THEMES[theme]
        self.dark = theme == "dark"
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def color(self, name):
        if name == "github":
            return self.t["github"]
        if self.dark and name in DARK_OVERRIDE:
            return DARK_OVERRIDE[name]
        return BRAND[name]

    def logo(self, name, x, y, size):
        k = size / 24
        self.add(f'<path transform="translate({x} {y}) scale({k:g})" fill="{self.color(name)}" '
                 f'd="{icon_path(name)}"/>')

    def text(self, x, y, s, size=14, weight=400, fill=None, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{fill or self.t["text"]}" text-anchor="{anchor}">{esc(s)}</text>')

    def group(self, x, y, w, h, kind, title, logo=None, dashed=False):
        fill, stroke = self.t[kind]
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="1.5"{dash}/>')
        tx = x + 16
        if logo:
            self.logo(logo, x + 14, y + 12, 18)
            tx = x + 40
        self.text(tx, y + 27, title, size=14, weight=600, fill=stroke if kind != "cloud" and kind != "node" else self.t["text"])

    def card(self, x, y, w, h, logo, title, sub):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{self.t["card"]}" '
                 f'stroke="{self.t["cloud"][1]}" stroke-width="1" filter="url(#shadow)"/>')
        lines = sub if isinstance(sub, list) else [sub]
        top = y + h / 2 - 9 * len(lines) + 6
        self.logo(logo, x + 14, y + h / 2 - 14, 28)
        self.text(x + 54, top, title, size=15, weight=600)
        for i, line in enumerate(lines):
            self.text(x + 54, top + 18 + 16 * i, line, size=12, fill=self.t["muted"])

    def arrow(self, points, color=None, width=1.6, dashed=False, marker="end"):
        color = color or self.t["line"]
        d = "M" + " L".join(f"{x} {y}" for x, y in points)
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        mid = marker + color.lstrip("#")
        self.add(f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" '
                 f'markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" '
                 f'fill="{color}"/></marker>')
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round"{dash} marker-end="url(#{mid})"/>')

    def label(self, x, y, s, fill=None, anchor="middle", weight=500):
        pad = 5
        width = len(s) * 6.6 + 2 * pad
        left = {"middle": x - width / 2, "start": x - pad, "end": x - width + pad}[anchor]
        self.add(f'<rect x="{left:.1f}" y="{y - 13}" width="{width:.1f}" height="18" rx="4" '
                 f'fill="{self.t["bg"]}"/>')
        self.text(x, y, s, size=12, weight=weight, fill=fill or self.t["muted"], anchor=anchor)

    def svg(self):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
                f'height="{H}" font-family="{FONT}" role="img" aria-label="Architecture: Git '
                f'repository on GitHub, Argo CD in the cluster pulls it, admin machine '
                f'bootstraps the node, the cluster upgrades its own k3s">'
                f'<defs><filter id="shadow" x="-5%" y="-10%" width="110%" height="130%">'
                f'<feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-opacity="'
                f'{0.5 if self.dark else 0.12}"/></filter></defs>'
                f'<rect width="{W}" height="{H}" fill="{self.t["bg"]}"/>')
        return head + "\n".join(self.parts) + "</svg>\n"


def draw(theme):
    c = Canvas(theme)
    t = c.t

    # Cloud: GitHub
    c.group(330, 20, 740, 140, "cloud", "GitHub", logo="github")
    c.card(370, 66, 260, 66, "git", "Git repository", "desired state, single source")
    c.card(770, 66, 260, 66, "githubactions", "CI checks", "lint, scan, validate")

    # Node with its cluster
    c.group(330, 230, 740, 380, "node", "Node", logo="linux")
    c.group(355, 275, 690, 225, "cluster", "Kubernetes cluster", logo="kubernetes")
    c.card(370, 325, 260, 66, "argo", "Argo CD", "syncs the cluster to Git")
    c.card(370, 410, 260, 80, "helm", "Platform & apps",
           ["CloudNativePG, Keycloak,", "Prometheus, Envoy Gateway, …"])
    c.card(770, 325, 260, 66, "renovate", "Renovate", "proposes updates")
    c.card(770, 415, 260, 66, "k3s", "Upgrade controller", "rolls out new k3s")
    c.card(355, 520, 690, 66, "k3s", "k3s", "lightweight Kubernetes on a hardened OS")

    # Admin machine: steps on demand
    c.group(20, 230, 230, 300, "admin", "Admin machine", dashed=True)
    c.text(36, 278, "on demand", size=12, fill=t["muted"])
    c.add(f'<rect x="36" y="300" width="198" height="66" rx="10" fill="{t["card"]}" '
          f'stroke="{t["cloud"][1]}" filter="url(#shadow)"/>')
    # simple disk glyph for "flash"
    c.add(f'<g fill="none" stroke="{t["admin"][1]}" stroke-width="2">'
          f'<rect x="51" y="319" width="26" height="28" rx="3"/>'
          f'<path d="M57 319 v8 h14 v-8"/><circle cx="64" cy="337" r="4"/></g>')
    c.text(90, 330, "Flash", size=15, weight=600)
    c.text(90, 348, "OS image, first boot", size=12, fill=t["muted"])
    c.card(36, 410, 198, 66, "ansible", "Ansible", "configure, bootstrap")

    # GitOps: repo -> Argo CD (pull), Argo CD -> apps
    c.arrow([(500, 132), (500, 325)], color=t["pull"], width=3)
    c.label(506, 220, "pulls desired state", fill=t["pull"], anchor="start", weight=600)
    c.arrow([(500, 391), (500, 410)])
    # Update path: Renovate -> pull request -> CI -> merge -> repo
    c.arrow([(900, 325), (900, 132)])
    c.label(906, 220, "pull request", anchor="start")
    c.arrow([(770, 99), (630, 99)])
    c.label(700, 92, "merge")

    # Steps from the admin machine
    adm = t["admin"][1]
    c.arrow([(234, 333), (330, 333)], color=adm, dashed=True)
    c.arrow([(234, 428), (300, 428), (300, 372), (370, 372)], color=adm, dashed=True)
    c.arrow([(234, 458), (290, 458), (290, 545), (355, 545)], color=adm, dashed=True)
    c.label(282, 326, "flash", fill=adm)
    c.label(262, 421, "bootstrap", fill=adm)
    c.label(262, 497, "install", fill=adm)

    # Upgrade loop: out on the right, under the node, back in on the left
    c.arrow([(1030, 448), (1090, 448), (1090, 650), (270, 650), (270, 565), (355, 565)],
            color=t["loop"], width=2.4)
    c.label(680, 655, "upgrade loop: the cluster keeps its own k3s current", fill=t["loop"], weight=600)
    return c.svg()


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for theme in THEMES:
        path = OUT / f"architecture-{theme}.svg"
        svg = draw(theme)
        if check:
            if not path.exists() or path.read_text() != svg:
                stale.append(path.relative_to(ROOT))
        else:
            path.write_text(svg)
    if stale:
        print("out of date, run python3 -I tools/diagram.py:", *stale)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
