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

W, H = 1100, 860

THEMES = {
    "light": dict(
        bg="#ffffff", text="#1f2328", muted="#59636e", card="#ffffff", line="#59636e",
        cloud=("#ffffff", "#d1d9e0"), node=("#f6f8fa", "#818b98"),
        k3s=("#fff8e5", "#d4a72c"), apps=("#ffffff", "#9ab6ef"),
        cluster=("#eef4fe", "#326ce5"), admin=("#f8f5ff", "#8250df"),
        loop="#bf8700", pull="#326ce5", github="#181717",
    ),
    "dark": dict(
        bg="#0d1117", text="#f0f6fc", muted="#9198a1", card="#151b23", line="#9198a1",
        cloud=("#161b22", "#3d444d"), node=("#10151c", "#656c76"),
        k3s=("#272115", "#d29922"), apps=("#0b1628", "#2f5bb0"),
        cluster=("#0f1d33", "#4f84ec"), admin=("#1a1430", "#a371f7"),
        loop="#d29922", pull="#4f84ec", github="#f0f6fc",
    ),
}

BRAND = {
    "kubernetes": "#326CE5", "k3s": "#FFC61C", "argo": "#EF7B4D", "helm": "#0F1689",
    "ansible": "#EE0000", "githubactions": "#2088FF", "renovate": "#1A1F6C",
    "git": "#F05032", "linux": "#FCC624", "postgresql": "#4169E1", "keycloak": "#4D4D4D",
    "prometheus": "#E6522C", "grafana": "#F46800", "envoyproxy": "#AC6199",
}
# Brand colours too dark to read on a dark background.
DARK_OVERRIDE = {"helm": "#8b9cf4", "renovate": "#7f8cf0", "keycloak": "#c9d1d9", "postgresql": "#6f93f0",
                 "envoyproxy": "#d08bc4"}
# Brand colours too pale to read on a light background (contrast below 3:1).
LIGHT_OVERRIDE = {"k3s": "#9a6700", "linux": "#1f2328", "argo": "#c4501e", "grafana": "#c2410c"}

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
        if not self.dark and name in LIGHT_OVERRIDE:
            return LIGHT_OVERRIDE[name]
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
        self.text(tx, y + 27, title, size=14, weight=600, fill=self.t["text"] if kind in ("cloud", "node") else stroke)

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
        d = points if isinstance(points, str) else "M" + " L".join(f"{x} {y}" for x, y in points)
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


# Material Design "build" icon (Apache 2.0), 24x24.
WRENCH = ("M22.7 19l-9.1-9.1c.9-2.3.4-5-1.5-6.9-2-2-5-2.4-7.4-1.3L9 6 6 9 1.6 4.7C.4 7.1.9 10.1 2.9 12.1"
          "c1.9 1.9 4.6 2.4 6.9 1.5l9.1 9.1c.4.4 1 .4 1.4 0l2.3-2.3c.5-.4.5-1.1.1-1.4z")
# Material Design "cloud" icon (Apache 2.0), 24x24.
CLOUD = ("M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14"
         "c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96z")


def tile(c, x, y, w, h, logo, name, sub=None):
    c.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{c.t["card"]}" '
          f'stroke="{c.t["cloud"][1]}" filter="url(#shadow)"/>')
    c.logo(logo, x + w / 2 - 13, y + 10, 26)
    c.text(x + w / 2, y + 54, name, size=12.5, weight=600, anchor="middle")
    if sub:
        c.text(x + w / 2, y + 69, sub, size=11, fill=c.t["muted"], anchor="middle")


def more_tile(c, x, y, w, h):
    c.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="none" '
          f'stroke="{c.t["muted"]}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    c.text(x + w / 2, y + h / 2 + 5, "… and more", size=13.5, weight=600, anchor="middle")


def step(c, x, y, n):
    c.add(f'<circle cx="{x}" cy="{y}" r="14" fill="{c.t["admin"][1]}"/>')
    c.text(x, y + 5.5, str(n), size=16, weight=700, fill=c.t["bg"], anchor="middle")


def layer(c, x, y, w, h, kind, logo, title, dashed=False, size=13):
    fill, stroke = c.t[kind]
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    c.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" '
          f'stroke-width="1.4"{dash}/>')
    k = size / 13
    c.logo(logo, x + 10, y + h / 2 - 10 * k, 20 * k)
    c.text(x + 10 + 26 * k, y + h / 2 + 5, title, size=size, weight=600)


def node(c, x, y, w, h, title, role, planned=False):
    fill, stroke = c.t["node"]
    dash = ' stroke-dasharray="7 5"' if planned else ""
    c.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" '
          f'stroke-width="1.5"{dash}/>')
    c.text(x + 14, y + 24, title, size=14, weight=600)
    layer(c, x + 12, y + 40, w - 24, 40, "k3s", "k3s", f"k3s {role}", dashed=planned)
    layer(c, x + 12, y + 90, w - 24, 76, "cloud", "linux", "hardened Linux", dashed=planned)


def small_node(c, x, y, w, h, title):
    fill, stroke = c.t["node"]
    c.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" '
          f'stroke-width="1.5"/>')
    c.text(x + 12, y + 24, title, size=14, weight=600)
    # Same stack as Node 1, shown by its symbols only
    for ly, lh, kind, logo in [(y + 40, 40, "k3s", "k3s"), (y + 90, 76, "cloud", "linux")]:
        fill, stroke = c.t[kind]
        c.add(f'<rect x="{x + 10}" y="{ly}" width="{w - 20}" height="{lh}" rx="8" fill="{fill}" '
              f'stroke="{stroke}" stroke-width="1.4"/>')
        c.logo(logo, x + w / 2 - 12, ly + lh / 2 - 12, 24)


def draw(theme):
    c = Canvas(theme)
    t = c.t
    adm, ops = t["admin"][1], t["pull"]

    # GitHub
    c.group(330, 20, 740, 160, "cloud", "GitHub", logo="github")
    c.add(f'<path transform="translate(1028 28) scale(1.2)" fill="{t["muted"]}" d="{CLOUD}"/>')
    c.card(440, 76, 250, 66, "git", "Git repository", "desired state, single source")
    c.card(800, 76, 250, 66, "githubactions", "CI checks", "lint, scan, validate")
    c.arrow([(800, 109), (690, 109)], color=ops)
    c.label(745, 102, "merge", fill=ops)

    # The cluster: one logical layer across all nodes
    c.group(330, 236, 740, 350, "cluster", "Kubernetes cluster", logo="kubernetes")
    c.card(650, 280, 214, 60, "argo", "Argo CD", "syncs the cluster to Git")

    fill, stroke = t["apps"]
    c.add(f'<rect x="346" y="356" width="708" height="216" rx="12" fill="{fill}" stroke="{stroke}" '
          f'stroke-width="1.2"/>')
    c.logo("helm", 360, 366, 18)
    c.text(386, 381, "Platform & apps", size=13.5, weight=600, fill=ops)
    cols = [360, 534, 708, 882]
    row1 = [("postgresql", "CloudNativePG", "Postgres operator"), ("keycloak", "Keycloak", "login, OIDC"),
            ("envoyproxy", "Envoy Gateway", "Gateway API"), ("renovate", "Renovate", "updates via PR")]
    row2 = [("k3s", "Upgrade controller", "upgrades k3s"), ("prometheus", "Prometheus", "metrics, alerts"),
            ("grafana", "Grafana", "dashboards")]
    for x, (logo, name, sub) in zip(cols, row1):
        tile(c, x, 396, 162, 78, logo, name, sub)
    for x, (logo, name, sub) in zip(cols, row2):
        tile(c, x, 484, 162, 78, logo, name, sub)
    more_tile(c, cols[3], 484, 162, 78)

    # Nodes: each runs its own k3s on its own OS; together they form the cluster
    ny = 656
    node(c, 330, ny, 240, 180, "Node 1", "server")
    small_node(c, 586, ny, 150, 180, "Node 2")
    small_node(c, 753, ny, 150, 180, "Node 3")
    c.add(f'<rect x="920" y="{ny}" width="150" height="180" rx="12" fill="none" stroke="{t["node"][1]}" '
          f'stroke-width="1.5" stroke-dasharray="7 5"/>')
    c.text(995, ny + 86, "+ more", size=14, weight=600, anchor="middle")
    c.text(995, ny + 106, "same way", size=12, fill=t["muted"], anchor="middle")
    # Each node joins the cluster
    grey = t["node"][1]
    for x in (400, 620, 787, 995):
        dash = ' stroke-dasharray="5 4"' if x == 995 else ""
        c.add(f'<path d="M{x} {ny} V586" stroke="{grey}" stroke-width="2"{dash}/>'
              f'<circle cx="{x}" cy="586" r="4" fill="{grey}"/><circle cx="{x}" cy="{ny}" r="4" fill="{grey}"/>')

    # Continuous, all through Git
    c.arrow([(670, 142), (670, 280)], color=ops, width=3)
    c.label(676, 206, "pulls desired state", fill=ops, anchor="start", weight=600)
    c.arrow([(757, 340), (757, 356)], color=ops)
    c.arrow([(963, 396), (963, 142)], color=ops)
    c.label(969, 206, "pull request", fill=ops, anchor="start")
    # Upgrade controller reaches the k3s of every node; hops over the join lines
    bus, up = 618, t["loop"]
    c.add(f'<path d="M490 562 V{bus} H614 A6 6 0 0 1 626 {bus} H781 A6 6 0 0 1 793 {bus} H868" '
          f'fill="none" stroke="{up}" stroke-width="2"/>')
    for x in (490, 700, 868):
        c.arrow([(x, bus), (x, ny + 40)], color=up, width=2)
    c.arrow(f"M868 {bus} H989 A6 6 0 0 1 1001 {bus} H1035 V{ny}", color=up, width=2, dashed=True)
    c.label(704, bus - 8, "node by node", fill=up, weight=600)

    # Admin machine: 1 to 3 per node, 4 once per cluster, built bottom up
    c.group(20, 572, 230, 282, "admin", "Admin machine", dashed=True)
    c.add(f'<rect x="36" y="612" width="198" height="230" rx="10" fill="{t["card"]}" '
          f'stroke="{t["cloud"][1]}" filter="url(#shadow)"/>')
    c.logo("ansible", 50, 622, 22)
    c.text(82, 639, "Ansible", size=15, weight=600)
    for y, icon, line, scope in [(670, "argo", "bootstrap Argo CD", "once per cluster"),
                                 (716, "k3s", "install k3s", "per node"),
                                 (762, "wrench", "configure the node", "per node"),
                                 (816, "disk", "flash the OS", "per node")]:
        if icon == "wrench":
            c.add(f'<path transform="translate(50 {y - 12}) scale(0.85)" fill="{adm}" d="{WRENCH}"/>')
        elif icon == "disk":
            c.add(f'<g fill="none" stroke="{adm}" stroke-width="1.8">'
                  f'<rect x="51" y="{y - 12}" width="18" height="21" rx="2.5"/>'
                  f'<path d="M55 {y - 12} v5 h10 v-5"/><circle cx="60" cy="{y + 2}" r="2.6"/></g>')
        else:
            c.logo(icon, 50, y - 12, 20)
        c.text(80, y, line, size=13)
        c.text(80, y + 15, scope, size=11.5, fill=t["muted"])
    c.arrow([(222, 816), (342, 816)], color=adm, dashed=True)
    c.arrow([(222, 762), (342, 762)], color=adm, dashed=True)
    c.arrow([(222, 716), (342, 716)], color=adm, dashed=True)
    c.arrow([(222, 670), (296, 670), (296, 310), (650, 310)], color=adm, dashed=True)
    for n, y in [(1, 816), (2, 762), (3, 716), (4, 670)]:
        step(c, 222, y, n)

    # Legend, top left, where reading starts
    c.add(f'<path d="M24 44 H64" stroke="{adm}" stroke-width="1.8" stroke-dasharray="5 4"/>')
    c.text(74, 49, "Once", size=15, weight=700, fill=adm)
    c.text(74, 68, "flash & bootstrap → cluster ready", size=13, fill=t["muted"])
    c.add(f'<path d="M24 100 H64" stroke="{ops}" stroke-width="3"/>')
    c.text(74, 105, "Continuously", size=15, weight=700, fill=ops)
    c.text(74, 124, "managed by GitOps", size=13, fill=t["muted"])
    grey = t["node"][1]
    c.add(f'<path d="M24 156 H64" stroke="{grey}" stroke-width="2"/>'
          f'<circle cx="24" cy="156" r="4" fill="{grey}"/><circle cx="64" cy="156" r="4" fill="{grey}"/>')
    c.text(74, 161, "Nodes", size=15, weight=700)
    c.text(74, 180, "join and form the cluster", size=13, fill=t["muted"])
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
