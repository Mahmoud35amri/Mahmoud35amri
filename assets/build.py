#!/usr/bin/env python3
"""Builds README.md and every SVG panel in assets/ from the data below.

Run from anywhere:  python assets/build.py
Each text call checks its estimated width and each SVG is parsed back as XML,
so a line that would overflow its panel fails the build instead of the page.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from textwrap import wrap
from xml.sax.saxutils import escape, quoteattr
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
RAW = "https://raw.githubusercontent.com/Mahmoud35amri/Mahmoud35amri/output"

MONO = "ui-monospace,'SF Mono','Cascadia Mono','JetBrains Mono',Menlo,Consolas,'Liberation Mono',monospace"
# shortcut: assumes a 0.62em monospace advance (system monospace fonts sit at 0.55-0.60); embed a font if exact fit matters
CHAR_W = 0.62
C = {
    "bg": "#0a1628", "grid": "#0f2135", "grid2": "#14304d", "line": "#36628c",
    "ink": "#e2ecf6", "soft": "#a7bdd3", "dim": "#6d89a6", "amber": "#ffb547", "green": "#4ade80",
}
REV = "2026.12"
EMAIL = "amrimahmoud35@gmail.com"
GH = "https://github.com/Mahmoud35amri"

# ---------------------------------------------------------------- content
CONTACTS = [
    ("portfolio", "PORTFOLIO", "mahmoudamri.me", "https://www.mahmoudamri.me/"),
    ("linkedin", "LINKEDIN", "in/mahmoud-amri", "https://www.linkedin.com/in/mahmoud-amri-273065263"),
    ("email", "EMAIL", EMAIL, f"mailto:{EMAIL}"),
]

PROJECTS = [
    dict(slug="trustiny", title="Trustiny", kicker="Multi-agent fintech",
         meta="TechX hackathon · Nov 2026 · team of 3",
         desc="Six LLM agents confirm COD orders, push buyers to prepaid and block fake orders. "
              "No money moves without two agents and the shop owner.",
         stack="Next.js · Gemini · Groq · Cloudflare Workers",
         url="https://jasmine-lab.amrimahmoud35.workers.dev", live=True),
    dict(slug="ekri", title="ekri.app", kicker="P2P rental marketplace",
         meta="Live in Grand Tunis",
         desc="Rent tools and construction equipment from people nearby. WhatsApp sign-in, images on "
              "Cloudflare R2, Prisma and Supabase behind it.",
         stack="Next.js 16 · Prisma · Supabase · R2",
         url="https://www.ekri.app", live=True),
    dict(slug="enigov", title="EniGov", kicker="Student governance",
         meta="In production at ENICarthage · team project",
         desc="Student governance platform designed and built as a team, deployed in production for "
              "ENICarthage at enigov.tn.",
         stack="JavaScript · Java · Docker",
         url="https://enigov.tn", live=True),
    dict(slug="spendly", title="Spendly DevOps", kicker="Delivery pipeline",
         meta="Running on k3s · spendly.mahmoudamri.me",
         desc="Expense tracker shipped through a full pipeline: CI/CD, Kubernetes, Prometheus, "
              "Grafana, OpenTelemetry, CodeQL and OWASP ZAP.",
         stack="Node.js · Docker · Kubernetes · Actions",
         url=f"{GH}/spendly-devops", live=False),
    dict(slug="smart-health", title="Smart Healthcare", kicker="Service-oriented platform",
         meta="SOC course project · health.mahmoudamri.me",
         desc="SOAP, REST, GraphQL and gRPC microservices plus an AI clinical assistant behind one "
              "API gateway, traced end to end.",
         stack="Node.js · PostgreSQL · OpenTelemetry · k8s",
         url="https://health.mahmoudamri.me", live=True),
    dict(slug="teriak", title="Teriak Planner", kicker="Job-shop scheduling",
         meta="LeanX 1.0 hackathon · built in 24 h",
         desc="Production load planner solved with a genetic algorithm, with an interactive Gantt "
              "chart and Excel import/export.",
         stack="Next.js · Prisma · SQLite",
         url=f"{GH}/teriak-planner", live=False),
]

MORE = [
    ("InfluBoost", f"{GH}/influboost"),
    ("GOLivraison", f"{GH}/GOLivraison"),
    ("NJ Pièces ERP", f"{GH}/nj-pieces-automobile-erp"),
    ("Carthabot Dashboard", "https://carthabot-dashboard.vercel.app"),
    ("Rely", f"{GH}/Rely"),
    ("IASTAM decision engine", f"{GH}/iastam-process-or-transmit"),
]

# (rev, date, headline, detail) — the last row is the open slot
REVISIONS = [
    ("A", "JUL 2025", "Tunisie Télécom — software developer intern",
     "Internal business-process app in React/TypeScript + Node.js, spec through deployment."),
    ("B", "APR 2026", "LeanX 1.0 hackathon — Teriak production planner",
     "Job-shop scheduler with a genetic algorithm and interactive Gantt chart, in 24 h."),
    ("C", "JUL 2026", "Fab619 — software developer intern",
     "Offline G41/G42/G40 cutter-radius and tool-wear compensation in C#/.NET (ioSender)."),
    ("D", "NOV 2026", "TechX hackathon + NVIDIA Deep Learning Institute",
     "Built Trustiny. Certified in agentic AI with LLMs and generative diffusion models."),
    ("E", "FEB 2027", "PFE graduation internship — open slot",
     f"4–6 months, full-time, on-site or remote. {EMAIL}"),
]

CERTS = [
    ("Agentic AI with LLMs", "https://learn.nvidia.com/certificates?id=uvHvuWN3RLiSpmMwJ3WhZQ"),
    ("Generative AI with Diffusion Models", "https://learn.nvidia.com/certificates?id=86xvEwjEQaePQk9BRflr9A"),
]

BOM = [
    ("LANGUAGES", "Python · TypeScript · Java · C#/.NET · SQL"),
    ("WEB", "Next.js · React · Angular · Node.js · Spring Boot · Tailwind"),
    ("MOBILE", "Android · Retrofit · Firebase Cloud Messaging"),
    ("AI / ML", "PyTorch · TensorFlow · CUDA · Gemini · Groq · multi-agent LLMs"),
    ("DATA", "PostgreSQL · Oracle · MySQL · SQLite · MongoDB · Supabase · Prisma"),
    ("INFRA", "Docker · Kubernetes · GitHub Actions · Prometheus · Grafana · OTel"),
    ("HOSTING", "Vercel · Cloudflare Workers + R2 · k3s on Oracle Cloud · Apache TLS"),
]


# ---------------------------------------------------------------- primitives
def t(x: float, y: float, s: str, size: float, fill: str, weight: int = 400, anchor: str = "start",
      ls: float = 0.0, maxw: float | None = None, cls: str = "", rot: float | None = None) -> str:
    if maxw is not None:
        need = len(s) * (CHAR_W * size + ls)
        assert need <= maxw, f"text overflows ({need:.0f} > {maxw:.0f}): {s!r}"
    extra = (f' class="{cls}"' if cls else "") + (f' transform="rotate({rot} {x} {y})"' if rot else "")
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" letter-spacing="{ls}"{extra}>{escape(s)}</text>')


def svg(w: int, h: int, label: str, body: str, css: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label={quoteattr(label)}><title>{escape(label)}</title>'
            f'<style>text{{font-family:{MONO}}}{css}</style>{body}</svg>\n')


def grid(x: float, y: float, w: float, h: float) -> str:
    return ('<defs><pattern id="g1" width="20" height="20" patternUnits="userSpaceOnUse">'
            f'<path d="M20 0H0V20" fill="none" stroke="{C["grid"]}"/></pattern>'
            '<pattern id="g2" width="100" height="100" patternUnits="userSpaceOnUse">'
            '<rect width="100" height="100" fill="url(#g1)"/>'
            f'<path d="M100 0H0V100" fill="none" stroke="{C["grid2"]}"/></pattern></defs>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#g2)"/>')


def corners(x0: float, y0: float, x1: float, y1: float, n: int = 10) -> str:
    d = (f"M{x0} {y0 + n}V{y0}H{x0 + n}M{x1 - n} {y0}H{x1}V{y0 + n}"
         f"M{x1} {y1 - n}V{y1}H{x1 - n}M{x0 + n} {y1}H{x0}V{y1 - n}")
    return f'<path d="{d}" fill="none" stroke="{C["amber"]}" stroke-width="2"/>'


def panel(w: int, h: int, m: int = 12) -> str:
    return (f'<rect width="{w}" height="{h}" rx="14" fill="{C["bg"]}"/>' + grid(m, m, w - 2 * m, h - 2 * m)
            + f'<rect x="{m}" y="{m}" width="{w - 2 * m}" height="{h - 2 * m}" rx="4" fill="none" '
              f'stroke="{C["line"]}" stroke-opacity=".7"/>' + corners(m, m, w - m, h - m))


def heading(num: str, title: str, x: float, y: float, right: str, rx: float) -> str:
    return (t(x, y, f"§{num}", 13, C["amber"], 700, ls=1) + t(x + 48, y, title, 18, C["ink"], 700, ls=3)
            + t(rx, y, right, 11, C["dim"], anchor="end", ls=1.5))


def hline(x0: float, x1: float, y: float, dash: str | None = None, opacity: str = ".7") -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x0:g} {y:g}H{x1:g}" stroke="{C["line"]}" stroke-opacity="{opacity}"{d}/>'


# ---------------------------------------------------------------- panels
HEADER_CSS = (".tp{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 7s cubic-bezier(.65,0,.35,1) infinite}"
              "@keyframes draw{0%{stroke-dashoffset:1}55%,80%{stroke-dashoffset:0}100%{stroke-dashoffset:-1}}"
              ".dot{animation:pulse 2.4s ease-in-out infinite}@keyframes pulse{50%{opacity:.3}}"
              "@media (prefers-reduced-motion:reduce){.tp{animation:none;stroke-dashoffset:0}.dot{animation:none}}")


def header_zones(W: int, H: int, M: int, cols: int = 6, rows: int = 4) -> str:
    out = ""
    for i in range(cols):
        cx = M + (W - 2 * M) * (i + .5) / cols
        out += t(cx, 27, str(i + 1), 10, C["dim"], anchor="middle") + t(cx, H - 15, str(i + 1), 10, C["dim"], anchor="middle")
        if i:
            x = M + (W - 2 * M) * i / cols
            out += f'<path d="M{x:.1f} 16V{M}M{x:.1f} {H - M}V{H - 16}" stroke="{C["line"]}"/>'
    for i in range(rows):
        cy = M + (H - 2 * M) * (i + .5) / rows + 4
        out += t(22, cy, "ABCD"[i], 10, C["dim"], anchor="middle") + t(W - 22, cy, "ABCD"[i], 10, C["dim"], anchor="middle")
        if i:
            y = M + (H - 2 * M) * i / rows
            out += f'<path d="M16 {y:.1f}H{M}M{W - M} {y:.1f}H{W - 16}" stroke="{C["line"]}"/>'
    return out


def header_drawing() -> str:
    part = ("M706 70H767A28 28 0 0 0 823 70H884A16 16 0 0 1 900 86V204A16 16 0 0 1 884 220"
            "H706A16 16 0 0 1 690 204V86A16 16 0 0 1 706 70Z")
    # offset outward by the tool radius (10): corners grow to R26, the R28 notch shrinks to R18
    # and meets the offset edge at x = 795 ± sqrt(18² - 10²)
    path = ("M706 60H780.03A18 18 0 1 0 809.97 60H884A26 26 0 0 1 910 86V204A26 26 0 0 1 884 230"
            "H706A26 26 0 0 1 680 204V86A26 26 0 0 1 706 60Z")
    a, s, ink, dim = C["amber"], C["soft"], C["ink"], C["dim"]
    out = f'<path d="{part}" fill="{C["grid2"]}" fill-opacity=".55" stroke="{ink}" stroke-width="1.6"/>'
    for cx in (740, 850):
        out += (f'<circle cx="{cx}" cy="165" r="12" fill="{C["bg"]}" stroke="{ink}" stroke-width="1.4"/>'
                f'<path d="M{cx - 22} 165H{cx + 22}M{cx} 143V187" stroke="{dim}" stroke-dasharray="10 3 2 3"/>')
    out += f'<path d="{path}" fill="none" stroke="{a}" stroke-opacity=".28" stroke-dasharray="4 5"/>'
    out += f'<path class="tp" pathLength="1" d="{path}" fill="none" stroke="{a}" stroke-width="2"/>'
    out += t(795, 116, "R28", 10, s, anchor="middle")
    # tool, tangent to the left edge, with its callout
    out += (f'<circle cx="680" cy="150" r="10" fill="{a}" fill-opacity=".15" stroke="{a}" stroke-width="1.5"/>'
            f'<path d="M676 150h8M680 146v8" stroke="{a}"/>'
            f'<path d="M673 143L650 118H545" fill="none" stroke="{a}" stroke-width="1"/>')
    out += t(548, 111, "T1 · G42 · R10", 11, a, 700, ls=1, maxw=120)
    # dimensions: 210 wide, 150 tall
    out += (f'<path d="M690 234V274M900 234V274M914 70H950M914 220H950" stroke="{dim}"/>'
            f'<path d="M690 268H900M944 70V220" stroke="{s}"/>'
            f'<path d="M690 268l9-3.5v7zM900 268l-9-3.5v7zM944 70l-3.5 9h7zM944 220l-3.5-9h7z" fill="{s}"/>')
    out += t(795, 261, "210", 11, s, anchor="middle") + t(937, 145, "150", 11, s, anchor="middle", rot=-90)
    return out


def header_title_block(W: int, M: int, ty: int = 308, th: int = 56) -> str:
    out = f'<rect x="{M}" y="{ty}" width="{W - 2 * M}" height="{th}" fill="{C["bg"]}" stroke="{C["line"]}" stroke-width="1.5"/>'
    cells = [("DRAWN BY", "M. AMRI", 130), ("INSTITUTION", "ENICARTHAGE", 170),
             ("DISCIPLINE", "COMPUTER ENG.", 170), ("REV", REV, 100), ("STATUS", "OPEN TO PFE · FEB–JUN 2027", None)]
    x = M
    for label, value, w in cells:
        w = w or W - M - x
        status = label == "STATUS"
        pad = 14 if status else 0
        if x > M:
            out += f'<path d="M{x} {ty}V{ty + th}" stroke="{C["line"]}"/>'
        out += t(x + 16, ty + 19, label, 9, C["dim"], ls=2)
        out += t(x + 16 + pad, ty + 42, value, 14, C["amber"] if status else C["ink"], 700, ls=.5, maxw=w - 32 - pad)
        if status:
            out += f'<circle class="dot" cx="{x + 20}" cy="{ty + 37}" r="4" fill="{C["green"]}"/>'
        x += w
    return out


def header() -> tuple[str, str]:
    W, H, M = 1000, 400, 36
    body = (f'<rect width="{W}" height="{H}" rx="16" fill="{C["bg"]}"/>' + grid(M, M, W - 2 * M, H - 2 * M)
            + f'<rect x="10" y="10" width="{W - 20}" height="{H - 20}" rx="10" fill="none" stroke="{C["grid2"]}"/>'
            + header_zones(W, H, M)
            + f'<rect x="{M}" y="{M}" width="{W - 2 * M}" height="{H - 2 * M}" fill="none" stroke="{C["line"]}" stroke-width="1.5"/>'
            + header_drawing()
            + t(64, 84, "DWG MA-2026 · PROFILE", 12, C["amber"], 700, ls=2)
            + t(62, 152, "MAHMOUD AMRI", 60, C["ink"], 700, ls=1, maxw=470)
            + f'<rect x="64" y="170" width="56" height="3" fill="{C["amber"]}"/>'
            + t(64, 210, "Final-year computer engineering student", 18, C["soft"], maxw=470)
            + t(64, 236, "AI agents · full-stack · infrastructure", 18, C["soft"], maxw=470)
            + t(64, 280, "ENICARTHAGE · TUNIS, TN", 12, C["dim"], ls=2)
            + header_title_block(W, M))
    label = ("Mahmoud Amri, final-year computer engineering student at ENICarthage: AI agents, full-stack, "
             "infrastructure. Open to a PFE internship, February to June 2027.")
    return svg(W, H, label, body, HEADER_CSS), label


def card(i: int, p: dict) -> tuple[str, str]:
    W, H = 480, 260
    lines = wrap(p["desc"], 46)
    assert len(lines) <= 3, f"{p['slug']}: description wraps to {len(lines)} lines, max 3"
    body = panel(W, H)
    body += t(30, 44, f"P-{i:02d}", 12, C["amber"], 700, ls=2)
    body += t(92, 44, p["kicker"].upper(), 11, C["dim"], ls=1.5, maxw=270)
    body += t(450, 44, "LIVE ↗" if p["live"] else "SOURCE ↗", 11, C["amber"], 700, "end", ls=1.5)
    body += hline(30, 450, 58)
    body += t(30, 100, p["title"], 28, C["ink"], 700, ls=.5, maxw=420)
    body += t(30, 124, p["meta"], 12, C["soft"], maxw=420)
    for n, line in enumerate(lines):
        body += t(30, 158 + 22 * n, line, 14.5, C["soft"], maxw=420)
    body += hline(30, 450, 216, dash="4 4")
    body += t(30, 240, p["stack"].upper(), 11, C["amber"], ls=1, maxw=420)
    label = f"{p['title']}: {p['kicker']}. {p['desc']} Stack: {p['stack']}."
    return svg(W, H, label, body), label


def section(num: str, title: str, right: str) -> tuple[str, str]:
    W, H = 1000, 64
    x0 = 28 + 48 + len(title) * (CHAR_W * 18 + 3) + 14
    x1 = W - 28 - len(right) * (CHAR_W * 11 + 1.5) - 14
    body = (f'<rect width="{W}" height="{H}" rx="12" fill="{C["bg"]}"/>' + heading(num, title, 28, 38, right, W - 28)
            + hline(x0, x1, 33, dash="2 5", opacity="1"))
    label = f"Section {num}: {title.title()}"
    return svg(W, H, label, body), label


def table(num: str, title: str, right: str, cols: list[tuple[int, str]], rows: list[tuple],
          rh: int, draw_row: Callable[[int, int, tuple], str]) -> str:
    """Shared frame for the revision and bill-of-materials panels."""
    W, top = 1000, 108
    H = top + rh * len(rows) + 36
    body = panel(W, H) + heading(num, title, 36, 58, right, W - 36)
    body += f'<rect x="36" y="80" width="{W - 72}" height="28" fill="{C["grid2"]}" fill-opacity=".6"/>'
    for x, label in cols:
        body += t(x + 14, 98, label, 10, C["dim"], ls=2)
        if x > 36:
            body += f'<path d="M{x} 80V{top + rh * len(rows)}" stroke="{C["line"]}" stroke-opacity=".7"/>'
    for n, row in enumerate(rows):
        y = top + rh * n
        body += draw_row(n, y, row) + hline(36, W - 36, y + rh)
    return svg(W, H, f"{title.title()}", body)


def revisions() -> tuple[str, str]:
    last = len(REVISIONS) - 1

    def row(n: int, y: int, r: tuple) -> str:
        rev, date, head, detail = r
        hot = n == last
        out = (f'<rect x="42" y="{y + 5}" width="916" height="52" rx="4" fill="{C["amber"]}" fill-opacity=".06" '
               f'stroke="{C["amber"]}" stroke-dasharray="5 4"/>') if hot else ""
        return (out + t(71, y + 38, rev, 16, C["amber"] if hot else C["ink"], 700, "middle")
                + t(120, y + 37, date, 12, C["soft"], ls=1)
                + t(244, y + 27, head, 15, C["amber"] if hot else C["ink"], 700, maxw=700)
                + t(244, y + 49, detail, 13, C["soft"], maxw=700))

    body = table("02", "REVISION HISTORY", "EXPERIENCE · EVENTS · CERTIFICATIONS",
                 [(36, "REV"), (106, "DATE"), (226, "CHANGE")], REVISIONS, 62, row)
    label = "Revision history. " + " ".join(f"{d.title()}: {h}. {x}" for _, d, h, x in REVISIONS)
    return body, label


def bom() -> tuple[str, str]:
    def row(n: int, y: int, r: tuple) -> str:
        group, parts = r
        return (t(71, y + 28, f"{n + 1:02d}", 13, C["amber"], 700, "middle")
                + t(122, y + 28, group, 12, C["ink"], 700, ls=1.5, maxw=140)
                + t(292, y + 28, parts, 14, C["soft"], maxw=656))

    body = table("03", "BILL OF MATERIALS", "WHAT I BUILD WITH",
                 [(36, "ITEM"), (106, "GROUP"), (276, "PARTS")], BOM, 44, row)
    label = "Bill of materials (stack). " + " ".join(f"{g.title()}: {p}." for g, p in BOM)
    return body, label


def contact(label: str, value: str) -> str:
    W, H = 310, 64
    body = (f'<rect width="{W}" height="{H}" rx="12" fill="{C["bg"]}"/>'
            f'<rect x="6" y="6" width="{W - 12}" height="{H - 12}" rx="8" fill="none" stroke="{C["line"]}" stroke-opacity=".7"/>'
            + t(22, 28, label, 10, C["dim"], ls=2) + t(22, 48, value, 14, C["ink"], 700, maxw=W - 66)
            + t(W - 22, 46, "↗", 16, C["amber"], 700, "end"))
    return svg(W, H, f"{label.title()}: {value}", body)


def footer() -> str:
    W, H = 1000, 56
    body = (f'<rect width="{W}" height="{H}" rx="12" fill="{C["bg"]}"/>'
            + t(28, 34, "END OF SHEET", 11, C["dim"], ls=3)
            + t(W / 2, 34, "DRAWN IN SVG · python assets/build.py", 11, C["dim"], anchor="middle", ls=1)
            + t(W - 28, 34, f"REV {REV} · MAHMOUDAMRI.ME", 11, C["amber"], 700, "end", ls=2))
    return svg(W, H, "End of sheet", body)


# ---------------------------------------------------------------- readme
def img(src: str, width: str, alt: str, href: str | None = None) -> str:
    tag = f'<img src="{src}" width="{width}" alt={quoteattr(alt)}/>'
    return f'<a href="{href}">{tag}</a>' if href else tag


def readme(alts: dict[str, str]) -> str:
    contacts = "\n".join(img(f"assets/contact-{slug}.svg", "32%", f"{label.title()}: {value}", url)
                         for slug, label, value, url in CONTACTS)
    rows = []
    for i in range(0, len(PROJECTS), 2):
        pair = "\n".join(img(f"assets/card-{p['slug']}.svg", "49%", alts[p["slug"]], p["url"]) for p in PROJECTS[i:i + 2])
        rows.append(f'<p align="center">\n{pair}\n</p>')
    more = " · ".join(f'<a href="{u}">{n}</a>' for n, u in MORE)
    certs = " · ".join(f'<a href="{u}">{n}</a>' for n, u in CERTS)
    rows_md = "\n\n".join(rows)
    return f"""<!-- Generated by assets/build.py. Edit the data there, then run: python assets/build.py -->
<p align="center">
{img("assets/header.svg", "100%", alts["header"])}
</p>

<p align="center">
{contacts}
</p>

<p align="center"><i>I build things that have to work for someone other than me:<br/>AI agents with guardrails, platforms in production, and the infrastructure under them.</i></p>

<p align="center">
{img("assets/section-work.svg", "100%", alts["section-work"])}
</p>

{rows_md}

<p align="center"><sub>MORE PARTS → {more}</sub></p>

<p align="center">
{img("assets/revisions.svg", "100%", alts["revisions"])}
</p>

<p align="center"><sub>VERIFY CERTIFICATES → {certs}</sub></p>

<p align="center">
{img("assets/bom.svg", "100%", alts["bom"])}
</p>

<p align="center">
{img("assets/section-activity.svg", "100%", alts["section-activity"])}
</p>

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="{RAW}/snake-blueprint-dark.svg"/>
  <img src="{RAW}/snake-blueprint-light.svg" width="100%" alt="Contribution graph being eaten by a snake"/>
</picture>
</p>

<p align="center">
{img("assets/footer.svg", "100%", "End of sheet")}
</p>
"""


def main() -> None:
    files, alts = {}, {}
    files["header"], alts["header"] = header()
    for i, p in enumerate(PROJECTS, 1):
        files[f"card-{p['slug']}"], alts[p["slug"]] = card(i, p)
    files["section-work"], alts["section-work"] = section("01", "SELECTED WORK", f"{len(PROJECTS):02d} PARTS · CLICK TO OPEN")
    files["section-activity"], alts["section-activity"] = section("04", "COMMIT ACTIVITY", "LAST 12 MONTHS · REDRAWN DAILY")
    files["revisions"], alts["revisions"] = revisions()
    files["bom"], alts["bom"] = bom()
    for slug, label, value, _ in CONTACTS:
        files[f"contact-{slug}"] = contact(label, value)
    files["footer"] = footer()

    for name, content in files.items():
        ET.fromstring(content)  # fails loudly on malformed SVG
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme(alts), encoding="utf-8", newline="\n")
    print(f"wrote {len(files)} SVGs + README.md")


if __name__ == "__main__":
    main()
