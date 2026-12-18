#!/usr/bin/env python3
"""Builds README.md and every SVG panel in assets/ from the data below.

The look follows mahmoudamri.me: a grey poster with the surname tilted across it, a black reel
for the work, paper for everything after. GitHub shows each SVG as an <img>, which loads nothing
external, so the fonts (subset to the glyphs each file uses) and pictures are embedded as data URIs.

Run from anywhere:  python assets/build.py      (needs fonttools, brotli and Pillow)
Text is measured with the real font metrics, so a line that would overflow its panel fails the
build instead of the page, and each SVG is parsed back as XML before it is written.
"""
from __future__ import annotations

import base64
import math
from functools import cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
import xml.etree.ElementTree as ET

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SRC = ASSETS / "src"
RAW = "https://raw.githubusercontent.com/Mahmoud35amri/Mahmoud35amri/output"

# Tokens from the portfolio's app/globals.css.
C = {
    "grey": "#d1d1d1", "card": "#b1b1b1", "ink": "#090909", "ink2": "#383838", "paper": "#f3f2ef",
    "paper2": "#e6e6e6", "rule": "#b8b8b4", "muted": "#777772", "soft": "#5a5a5a", "black": "#0a0a0a",
    "outline": "#6c6c68", "white": "#ffffff",
}
EDGE = ' stroke="#ffffff" stroke-opacity=".12"'  # only shows on GitHub's dark theme, where black panels would melt in
# key: (file in assets/src/fonts, the variable-font instance to cut)
STYLES = {
    "wide": ("Archivo.woff2", {"wght": 900, "wdth": 125}),
    "heavy": ("Archivo.woff2", {"wght": 900, "wdth": 100}),
    "title": ("Archivo.woff2", {"wght": 800, "wdth": 100}),
    "light": ("Inter.woff2", {"wght": 300}),
    "body": ("Inter.woff2", {"wght": 400}),
    "medium": ("Inter.woff2", {"wght": 500}),
    "semi": ("Inter.woff2", {"wght": 600}),
    "bold": ("Inter.woff2", {"wght": 700}),
    "anton": ("Anton.woff2", None),
    "serif": ("Newsreader.woff2", {"wght": 400}),
}

EMAIL = "amrimahmoud35@gmail.com"
GH = "https://github.com/Mahmoud35amri"
SITE = "https://www.mahmoudamri.me/"

# ---------------------------------------------------------------- content
CONTACTS = [
    ("portfolio", "Portfolio", "mahmoudamri.me", SITE),
    ("linkedin", "LinkedIn", "in/mahmoud-amri", "https://www.linkedin.com/in/mahmoud-amri-273065263"),
    ("email", "Email", EMAIL, f"mailto:{EMAIL}"),
]

# The site's about manifesto. Per line: indent (0-2 steps, or "right") and its parts, where a str
# is set light, ("b", str) bold and ("img", file) is a picture set into the line.
MANIFESTO = [
    (0, ["I build systems", ("img", "portrait.jpg")]),
    (1, ["where ", ("b", "the algorithm")]),
    (2, [("img", "trustiny.webp"), ("b", "is the hard part.")]),
    (0, [("b", "Agents"), " that check"]),
    (0, ["each other, ", ("b", "pipelines"), ("img", "enigov.webp")]),
    ("right", ["that hold, and products"]),
    ("right", [("b", "that ship.")]),
]
SIGNOFF = ["Applied AI and full-stack systems,", "built to last past the demo."]

# The portfolio's six featured projects, in its order.
PROJECTS = [
    dict(slug="trustiny", title="Trustiny", kicker="Multi-agent fintech",
         meta="TechX hackathon · Nov 2026 · team of 3",
         desc="Six LLM agents confirm COD orders, push buyers to prepaid and block fake orders. "
              "No money moves without two agents and the shop owner.",
         stack=["Next.js", "Gemini", "Groq", "Cloudflare"], url="https://trustiny.vercel.app", live=True),
    dict(slug="iastam", title="IASTAM", kicker="Onboard satellite decisions",
         meta="Sentinel-2A orbit · CNES ground station",
         desc="Every 30 s a satellite picks, per data item: process, store, send or drop. Lagrangian "
              "pricing beats the best baseline by 2–20 % in 5 of 6 scenarios.",
         stack=["Python", "Optimisation", "SGP4"], url=f"{GH}/iastam-process-or-transmit", live=False),
    dict(slug="influboost", title="InfluBoost", kicker="Creator scoring for the Maghreb",
         meta="Out of the Brief 2026",
         desc="Four chained engines tell a brand which creators are worth paying. Comments in Darija, "
              "Arabizi, French and MSA each go to their own model.",
         stack=["Python", "Transformers", "FastAPI"], url=f"{GH}/influboost", live=False),
    dict(slug="smarthealth", title="Smart Health", kicker="Connected hospital",
         meta="SOAP · REST · GraphQL · gRPC",
         desc="Four services on four protocols plus an AI clinical assistant behind one API gateway, "
              "traced end to end. Clinical rules take over when the model is down.",
         stack=["Node.js", "PostgreSQL", "OpenTelemetry", "k8s"], url="https://health.mahmoudamri.me", live=True),
    dict(slug="enigov", title="EniGov", kicker="Student governance",
         meta="In production at ENICarthage · team project",
         desc="Delegates publish announcements, polls and decisions; students file complaints and vote. "
              "Designed and built as a team, live at enigov.tn.",
         stack=["JavaScript", "Java", "Docker"], url="https://enigov.tn", live=True),
    dict(slug="ekri", title="ekri.app", kicker="P2P rental marketplace",
         meta="Live in Grand Tunis",
         desc="Rent tools and construction equipment from people nearby. WhatsApp sign-in, images on "
              "Cloudflare R2, Prisma and Supabase behind it.",
         stack=["Next.js 16", "Prisma", "Supabase", "R2"], url="https://www.ekri.app", live=True),
]

MORE = [
    ("Spendly DevOps", f"{GH}/spendly-devops"),
    ("Teriak Planner", f"{GH}/teriak-planner"),
    ("Carthabot Dashboard", "https://carthabot-dashboard.vercel.app"),
    ("Mini-ERP", f"{GH}/Small-ERP-System"),
    ("GOLivraison", f"{GH}/GOLivraison"),
    ("NJ Pièces ERP", f"{GH}/nj-pieces-automobile-erp"),
    ("Rely", f"{GH}/Rely"),
]

# (date, headline, detail) — the last row is the open slot
EXPERIENCE = [
    ("JUL 2025", "Tunisie Télécom — software developer intern",
     "Internal business-process app in React/TypeScript + Node.js, spec through deployment."),
    ("APR 2026", "LeanX 1.0 hackathon — Teriak production planner",
     "Job-shop scheduler with a genetic algorithm and interactive Gantt chart, in 24 h."),
    ("JUL 2026", "Fab619 — software developer intern",
     "Offline G41/G42/G40 cutter-radius and tool-wear compensation in C#/.NET (ioSender)."),
    ("NOV 2026", "TechX hackathon + NVIDIA Deep Learning Institute",
     "Built Trustiny. Certified in agentic AI with LLMs and generative diffusion models."),
    ("FEB 2027", "PFE graduation internship — open slot",
     f"4–6 months, full-time, on-site or remote. {EMAIL}"),
]

CERTS = [
    ("Agentic AI with LLMs", "https://learn.nvidia.com/certificates?id=uvHvuWN3RLiSpmMwJ3WhZQ"),
    ("Generative AI with Diffusion Models", "https://learn.nvidia.com/certificates?id=86xvEwjEQaePQk9BRflr9A"),
]

STACK = [
    ("Languages", "Python · TypeScript · Java · C#/.NET · SQL"),
    ("Web", "Next.js · React · Angular · Node.js · Spring Boot · Tailwind"),
    ("Mobile", "Android · Retrofit · Firebase Cloud Messaging"),
    ("AI / ML", "PyTorch · TensorFlow · CUDA · Gemini · Groq · Multi-agent LLMs"),
    ("Data", "PostgreSQL · Oracle · MySQL · SQLite · MongoDB · Supabase · Prisma"),
    ("Infra", "Docker · Kubernetes · GitHub Actions · Prometheus · Grafana · OTel"),
    ("Hosting", "Vercel · Cloudflare Workers + R2 · k3s on Oracle Cloud · Apache TLS"),
]


# ---------------------------------------------------------------- fonts
@cache
def _ttf(key: str) -> bytes:
    file, axes = STYLES[key]
    font = TTFont(SRC / "fonts" / file)
    if axes:
        font = instancer.instantiateVariableFont(font, axes)
    font.flavor = None
    buf = BytesIO()
    font.save(buf)
    return buf.getvalue()


@cache
def _metrics(key: str) -> tuple[dict[int, str], object, int]:
    font = TTFont(BytesIO(_ttf(key)))
    return font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm


def width(key: str, s: str, size: float, ls: float = 0.0) -> float:
    cmap, hmtx, upm = _metrics(key)
    missing = sorted({c for c in s if ord(c) not in cmap})
    assert not missing, f"{key} has no glyph for {missing!r} in {s!r}"
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / upm + ls * len(s)


def font_face(key: str, chars: set[str]) -> str:
    font = TTFont(BytesIO(_ttf(key)))
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = []  # no kerning or ligatures, so rendered widths equal measured ones
    opts.drop_tables += ["kern"]
    opts.hinting = False
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # keeps the copyright and OFL licence records
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(chars)))
    sub.subset(font)
    buf = BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    data = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:'ma-{key}';src:url(data:font/woff2;base64,{data}) format('woff2')}}"


def wrap(s: str, key: str, size: float, maxw: float) -> list[str]:
    lines: list[str] = []
    for word in s.split():
        if lines and width(key, f"{lines[-1]} {word}", size) <= maxw:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


# ---------------------------------------------------------------- pictures
def data_uri(img: Image.Image, fmt: str = "WEBP", **opts) -> str:
    buf = BytesIO()
    img.save(buf, fmt, **opts)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


def picture(name: str, w: float, h: float, quality: int = 74) -> str:
    """A cover-cropped still at twice its drawn size."""
    img = Image.open(SRC / name).convert("RGB")
    return data_uri(ImageOps.fit(img, (round(w * 2), round(h * 2)), Image.LANCZOS), quality=quality, method=6)


def dot_portrait(w: int = 542, h: int = 471, step: int = 4, dot: float = 3.5, scale: int = 2) -> str:
    """The hero card's dot-field portrait (PortraitParticles.tsx) frozen, at twice its pitch so the
    grid still reads at README size."""
    src = Image.open(SRC / "cutout.webp").convert("RGBA").crop((0, 100, 740, 743))
    cols, rows = math.ceil(w / step), math.ceil(h / step)
    px = src.resize((cols, rows), Image.LANCZOS).load()
    out = Image.new("LA", (w * scale, h * scale), (0, 0))
    draw = ImageDraw.Draw(out)
    d = round(dot * scale)
    for r in range(rows):
        for c in range(cols):
            red, green, blue, alpha = px[c, r]
            if alpha < 128:
                continue
            lum = 0.299 * red + 0.587 * green + 0.114 * blue
            v = min(255, max(0, (lum - 128) * 1.6 + 100))  # the site's steep print curve
            v = round(round(v / 255 * 31) / 31 * 255)  # its 32 grey levels
            x0, y0 = round((c * step + (step - dot) / 2) * scale), round((r * step + (step - dot) / 2) * scale)
            draw.rectangle([x0, y0, x0 + d - 1, y0 + d - 1], fill=(v, 255))
    return data_uri(out, lossless=True, method=6)


# ---------------------------------------------------------------- svg
class Svg:
    def __init__(self, w: float, h: float, label: str, view: str | None = None):
        self.w, self.h, self.label = w, h, label
        self.view = view or f"0 0 {w:g} {h:g}"
        self.parts: list[str] = []
        self.css: list[str] = []
        self.used: dict[str, set[str]] = {}

    def add(self, *xml: str) -> None:
        self.parts.extend(xml)

    def text(self, x: float, y: float, s: str, key: str, size: float, fill: str, *, anchor: str = "start",
             ls: float = 0.0, maxw: float | None = None, attrs: str = "", cls: str = "") -> float:
        w = width(key, s, size, ls)
        if maxw is not None:
            assert w <= maxw, f"text overflows ({w:.0f} > {maxw:.0f}): {s!r}"
        self.used.setdefault(key, set()).update(s)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        spacing = f' letter-spacing="{ls:g}"' if ls else ""
        classes = f"{key} {cls}".strip()
        self.add(f'<text x="{x:g}" y="{y:g}" class="{classes}" font-size="{size:g}" fill="{fill}"{a}{spacing}{attrs}>'
                 f'{escape(s)}</text>')
        return w

    def render(self) -> str:
        faces = "".join(font_face(k, chars) for k, chars in sorted(self.used.items()))
        classes = "".join(f".{k}{{font-family:'ma-{k}'}}" for k in sorted(self.used))
        css = "text{font-kerning:none;font-variant-ligatures:none;white-space:pre}" + classes + faces + "".join(self.css)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:g}" height="{self.h:g}" '
                f'viewBox="{self.view}" role="img" aria-label={quoteattr(self.label)}>'
                f'<title>{escape(self.label)}</title><style>{css}</style>{"".join(self.parts)}</svg>\n')


def arrow(x: float, y: float, s: float, color: str, sw: float = 1.6) -> str:
    """↗ drawn as a path, since the fonts' latin subsets have no arrows."""
    return (f'<path d="M{x:g} {y + s:g}L{x + s:g} {y:g}M{x + s * .3:g} {y:g}H{x + s:g}V{y + s * .7:g}" fill="none" '
            f'stroke="{color}" stroke-width="{sw:g}" stroke-linecap="square"/>')


def pill(s: Svg, x: float, y: float, label: str, key: str, size: float, fg: str, bg: str, *,
         h: float = 28, pad: float = 13, ls: float = 0.0, extra: float = 0.0, stroke: str = "") -> float:
    """Rounded chip; returns its width. `extra` reserves room after the label (for an arrow)."""
    w = width(key, label, size, ls) + 2 * pad + extra
    border = f' stroke="{stroke}"' if stroke else ""
    s.add(f'<rect x="{x:g}" y="{y:g}" width="{w:.1f}" height="{h:g}" rx="{h / 2:g}" fill="{bg}"{border}/>')
    s.text(x + pad, y + h / 2 + size * .36, label, key, size, fg, ls=ls)
    return w


PULSE = ("@keyframes pulse{50%{opacity:.25}}.pulse{animation:pulse 2.4s ease-in-out infinite}"
         "@media (prefers-reduced-motion:reduce){.pulse{animation:none}}")


def tile(x: float, y: float, size: float, tile_fill: str, m_fill: str) -> str:
    """The logo: the hero card as a -5deg tile with the M cut out (the portfolio's app/icon.svg)."""
    k = size / 256
    return (f'<g transform="translate({x:g} {y:g}) scale({k:g}) rotate(-5 128 128)">'
            f'<path d="M22 22h212v212H22z" fill="{tile_fill}"/>'
            f'<path transform="translate(128 128) scale(0.74) translate(-128 -128)" fill="{m_fill}" '
            'd="M24 204V52h72l32 88 32-88h72v152h-48v-86l-32 86h-48l-32-86v86z"/></g>')


# ---------------------------------------------------------------- panels
def header() -> tuple[str, str]:
    """The hero poster, drawn on the site's own 1440×900 stage, shown a little lower than the site
    does so more of the surname reads."""
    X0, Y0, W, H = 0, 110, 1440, 880
    label = ("Mahmoud Amri, final-year computer engineering student at ENICarthage, building agents and "
             "pipelines. Open to a PFE internship, February to June 2027.")
    s = Svg(W, H, label, view=f"{X0} {Y0} {W} {H}")
    s.css.append(PULSE)
    card = "translate(753 500.3) rotate(-5) translate(-271 -267.7)"
    s.add(f'<defs><clipPath id="frame"><rect x="{X0}" y="{Y0}" width="{W}" height="{H}" rx="28"/></clipPath>'
          f'<clipPath id="card"><rect width="542" height="535.4" transform="{card}"/></clipPath>'
          '<filter id="bulk"><feMorphology in="SourceGraphic" operator="dilate" radius="6"/></filter>'
          '<filter id="ring"><feMorphology in="SourceGraphic" operator="dilate" radius="8" result="outer"/>'
          '<feMorphology in="SourceGraphic" operator="dilate" radius="6" result="inner"/>'
          '<feComposite in="outer" in2="inner" operator="out"/></filter></defs>'
          f'<g clip-path="url(#frame)"><rect x="{X0}" y="{Y0}" width="{W}" height="{H}" fill="{C["grey"]}"/>')

    def surname(fill: str, filt: str) -> None:
        s.add('<g transform="translate(-85.5 560)">')
        s.text(853, 490, "AMRI", "wide", 560, fill, anchor="middle", ls=-11.2,
               attrs=f' textLength="1660" lengthAdjust="spacingAndGlyphs" transform="rotate(-6 853 296)" '
                     f'filter="url(#{filt})"')
        s.add("</g>")

    surname(C["ink"], "bulk")
    s.add(f'<g transform="{card}"><rect width="542" height="535.4" fill="{C["card"]}"/>'
          f'<image x="0" y="64.5" width="542" height="471" href="{dot_portrait()}"/></g>')
    s.add('<g clip-path="url(#card)">')  # the letters' outline, passing behind the card
    surname(C["outline"], "ring")
    s.add("</g>")

    # top bar
    s.add(tile(56, 124, 72, C["ink"], C["grey"]))
    s.text(720, 175, "MAHMOUD AMRI", "wide", 42, C["ink"], anchor="middle")
    s.text(1384, 172, "mahmoudamri.me", "medium", 26, C["ink"], anchor="end")
    # left: who
    for n, line in enumerate(["Final-year computer", "engineering student,", "ENICarthage · Tunis"]):
        s.text(60, 300 + 32 * n, line, "medium", 25, C["ink"], maxw=300)
    # caption against the card's left edge, as on the site
    for n, line in enumerate(["SCROLL TO", "SEE WHAT I", "BUILD"]):
        s.text(318, 468 + 27 * n, line, "heavy", 31, C["ink"], ls=-0.3)
    s.text(1064, 262, "AGENTS · PIPELINES", "bold", 19, C["ink"], ls=1.5, attrs=' transform="rotate(90 1064 262)"')
    # right: status
    pw = width("semi", "OPEN TO PFE", 15, 1.6) + 26 + 22
    px = 1384 - pw
    s.add(f'<rect x="{px:g}" y="270" width="{pw:g}" height="40" rx="20" fill="{C["ink"]}"/>'
          f'<circle class="pulse" cx="{px + 22:g}" cy="290" r="5" fill="{C["grey"]}"/>')
    s.text(px + 35, 295.5, "OPEN TO PFE", "semi", 15, C["white"], ls=1.6)
    for n, line in enumerate(["Feb – Jun 2027", "4–6 months", "On-site or remote"]):
        s.text(1384, 348 + 30 * n, line, "medium", 23, C["ink"], anchor="end", maxw=280)
    s.add("</g>")
    return s.render(), label


def contact(label: str, value: str) -> str:
    W, H = 310, 64
    s = Svg(W, H, f"{label}: {value}")
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="31.5" fill="{C["ink"]}"{EDGE}/>')
    s.text(28, 27, label.upper(), "semi", 10, "#9a9a96", ls=2)
    s.text(28, 47, value, "semi", 15, C["white"], maxw=W - 28 - 64)
    s.add(f'<circle cx="{W - 34}" cy="32" r="20" fill="{C["grey"]}"/>' + arrow(W - 40, 26, 12, C["ink"], 1.8))
    return s.render()


def manifesto() -> tuple[str, str]:
    W, PAD, SIZE, LS = 1000, 48, 54, -0.032 * 54
    LH, TOP = SIZE * 1.08, 150
    TW, TH = SIZE * 1.83, SIZE * 1.04  # picture size, as .about-thumb-wrap
    indents = {0: 0, 1: 56, 2: 120}
    words = (p if isinstance(p, str) else p[1] for _, parts in MANIFESTO for p in parts
             if not (isinstance(p, tuple) and p[0] == "img"))
    label = "About: " + " ".join(" ".join(words).split())
    H = round(TOP + LH * (len(MANIFESTO) - 1) + 64)
    s = Svg(W, H, label)
    s.add(f'<rect width="{W}" height="{H}" rx="22" fill="{C["paper"]}"/>')
    lw = s.text(PAD, 66, "ABOUT", "medium", 12, C["ink"], ls=1.3)
    s.add(f'<path d="M{PAD + lw + 22:g} 62H{W - PAD - 40}" stroke="{C["muted"]}"/>')
    s.text(W - PAD, 66, "(01)", "medium", 12, C["ink"], anchor="end", ls=1.3)

    for n, (indent, parts) in enumerate(MANIFESTO):
        y = TOP + LH * n
        pieces = []  # (kind, value, width)
        for p in parts:
            if isinstance(p, tuple) and p[0] == "img":
                pieces.append(("img", p[1], SIZE * .14 + TW + SIZE * .18))
            else:
                key, txt = ("semi", p[1]) if isinstance(p, tuple) else ("light", p)
                pieces.append((key, txt.upper(), width(key, txt.upper(), SIZE, LS)))
        total = sum(w for *_, w in pieces)
        x = W - PAD - total if indent == "right" else PAD + indents[indent]
        assert x >= PAD and x + total <= W - PAD + 1, f"manifesto line {n} overflows: {total:.0f}"
        for kind, value, w in pieces:
            if kind == "img":
                ty = y - SIZE * .36 - TH / 2  # vertical-align: middle against the caps
                s.add(f'<image x="{x + SIZE * .14:.1f}" y="{ty:.1f}" width="{TW:.1f}" height="{TH:.1f}" '
                      f'preserveAspectRatio="xMidYMid slice" href="{picture(value, TW, TH, 70)}"/>')
            else:
                s.text(x, y, value, kind, SIZE, C["ink"], ls=LS)
            x += w
    return s.render(), label


def section(title: str, lines: list[str], dark: bool) -> tuple[str, str]:
    W, H = 1000, 132
    bg, fg, dim = (C["black"], C["white"], "#8c8c88") if dark else (C["paper"], C["ink"], C["soft"])
    s = Svg(W, H, f"Section: {title.title()}")
    s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="21.5" fill="{bg}"{EDGE if dark else ""}/>')
    tw = s.text(40, 108, title, "anton", 96, fg, ls=-1)
    for n, line in enumerate(lines):
        s.text(W - 40, 92 + 18 * n - 18 * (len(lines) - 1), line, "semi", 11.5, dim, anchor="end", ls=1.6)
    lx = W - 40 - max(width("semi", ln, 11.5, 1.6) for ln in lines) - 28
    assert lx > 40 + tw + 28, f"section {title}: label runs into the title"
    s.add(f'<path d="M{40 + tw + 28:g} 104H{lx:g}" stroke="{dim}" stroke-opacity=".6"/>')
    return s.render(), f"Section: {title.title()}"


def card(i: int, p: dict) -> tuple[str, str]:
    W, IH, PAD = 480, 270, 28
    lines = wrap(p["desc"], "body", 14.5, W - 2 * PAD)
    assert len(lines) <= 3, f"{p['slug']}: description wraps to {len(lines)} lines, max 3"
    H = 520
    label = f"{p['title']}: {p['kicker']}. {p['desc']} Stack: {', '.join(p['stack'])}."
    s = Svg(W, H, label)
    s.add(f'<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
          '<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset=".45" stop-color="#0a0a0a" stop-opacity="0"/>'
          '<stop offset="1" stop-color="#0a0a0a"/></linearGradient></defs>'
          f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{C["black"]}"/>'
          f'<image width="{W}" height="{IH}" preserveAspectRatio="xMidYMid slice" href="{picture(p["slug"] + ".webp", W, IH)}"/>'
          f'<rect width="{W}" height="{IH}" fill="url(#fade)"/></g>'
          f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="21.5" fill="none"{EDGE}/>')
    # link chip over the still, as the reel's
    tag = "LIVE" if p["live"] else "SOURCE"
    tw = width("semi", tag, 11, 1.5) + 26 + 18
    s.add(f'<rect x="{W - 20 - tw:g}" y="20" width="{tw:g}" height="30" rx="15" fill="#0f0f0f" fill-opacity=".78"/>')
    s.text(W - 20 - tw + 13, 39, tag, "semi", 11, C["white"], ls=1.5)
    s.add(arrow(W - 20 - 13 - 9, 30.5, 9, C["white"], 1.4))

    s.text(PAD, 302, f"{i:02d} — {p['kicker'].upper()}", "medium", 11.5, "#a3a3a0", ls=1.6, maxw=W - 2 * PAD)
    s.text(PAD, 340, p["title"].upper(), "title", 30, C["white"], ls=-0.6, maxw=W - 2 * PAD)
    s.text(PAD, 365, p["meta"], "body", 12.5, "#8c8c88", maxw=W - 2 * PAD)
    for n, line in enumerate(lines):
        s.text(PAD, 400 + 22 * n, line, "body", 14.5, "#d6d6d3")
    x = PAD
    for item in p["stack"]:
        x += pill(s, x, 466, item.upper(), "medium", 10.5, C["white"], "#262626", h=28, pad=12, ls=1.2) + 8
    assert x - 8 <= W - PAD, f"{p['slug']}: stack chips overflow"
    return s.render(), label


def experience() -> tuple[str, str]:
    W, PAD, TOP, RH = 1000, 40, 140, 82
    H = TOP + RH * len(EXPERIENCE) + 30
    label = "Experience. " + " ".join(f"{d.title()}: {h}. {x}" for d, h, x in EXPERIENCE)
    s = Svg(W, H, label)
    s.css.append(PULSE)
    s.add(f'<rect width="{W}" height="{H}" rx="22" fill="{C["paper"]}"/>')
    s.text(PAD, 104, "EXPERIENCE", "anton", 80, C["ink"], ls=-0.8)
    s.text(W - PAD, 100, "2025 — 2027 · WHERE I'VE SHIPPED", "semi", 11.5, C["soft"], anchor="end", ls=1.6)
    s.add(f'<path d="M{PAD} {TOP - 10}H{W - PAD}" stroke="{C["ink"]}"/>')
    last = len(EXPERIENCE) - 1
    for n, (date, head, detail) in enumerate(EXPERIENCE):
        y = TOP - 10 + RH * n
        hot = n == last
        if hot:
            s.add(f'<rect x="{PAD - 16}" y="{y + 10}" width="{W - 2 * PAD + 32}" height="{RH - 6}" rx="18" fill="{C["ink"]}"/>')
        fg, dim = (C["white"], "#a3a3a0") if hot else (C["ink"], C["ink2"])
        s.text(PAD, y + 42, date, "semi", 12.5, fg, ls=1.6)
        s.text(200, y + 40, head.upper(), "title", 19, fg, ls=-0.2, maxw=(560 if hot else W - PAD - 200))
        s.text(200, y + 64, detail, "body", 14.5, dim, maxw=W - PAD - 200)
        if hot:
            ow = width("semi", "OPEN", 11, 1.5) + 26 + 18
            ox = W - PAD - ow
            s.add(f'<rect x="{ox:g}" y="{y + 30}" width="{ow:g}" height="30" rx="15" fill="{C["grey"]}"/>'
                  f'<circle class="pulse" cx="{ox + 18:g}" cy="{y + 45}" r="4" fill="{C["ink"]}"/>')
            s.text(ox + 30, y + 49, "OPEN", "semi", 11, C["ink"], ls=1.5)
        else:
            s.add(f'<path d="M{PAD} {y + RH}H{W - PAD}" stroke="{C["rule"]}"/>')
    return s.render(), label


def stack() -> tuple[str, str]:
    W, PAD, TOP, X1, PH, GAP = 1000, 40, 150, 200, 30, 8
    rows: list[tuple[str, list[list[str]]]] = []
    for group, parts in STACK:
        lines, x = [[]], X1
        for item in parts.split(" · "):
            w = width("medium", item, 13.5) + 28
            if x + w > W - PAD:
                lines.append([])
                x = X1
            lines[-1].append(item)
            x += w + GAP
        rows.append((group, lines))
    heights = [len(lines) * (PH + GAP) - GAP + 24 for _, lines in rows]
    H = TOP + sum(heights) + 26
    label = "Stack. " + " ".join(f"{g}: {p}." for g, p in STACK)
    s = Svg(W, H, label)
    s.add(f'<rect width="{W}" height="{H}" rx="22" fill="{C["paper2"]}"/>')
    s.text(PAD, 104, "STACK", "anton", 80, C["ink"], ls=-0.8)
    s.text(W - PAD, 100, "WHAT I BUILD WITH", "semi", 11.5, C["soft"], anchor="end", ls=1.6)
    s.add(f'<path d="M{PAD} {TOP - 18}H{W - PAD}" stroke="{C["ink"]}"/>')
    y = TOP - 6
    for (group, lines), rh in zip(rows, heights):
        s.text(PAD, y + 25, group.upper(), "semi", 11.5, C["soft"], ls=1.6)
        for n, line in enumerate(lines):
            x = X1
            for item in line:
                x += pill(s, x, y + 6 + n * (PH + GAP), item, "medium", 13.5, C["ink"], C["white"], h=PH, pad=14) + GAP
        y += rh
        s.add(f'<path d="M{PAD} {y - 6}H{W - PAD}" stroke="{C["rule"]}"/>')
    return s.render(), label


def footer() -> str:
    W, H, PAD = 1000, 360, 44
    s = Svg(W, H, "Applied AI and full-stack systems, built to last past the demo. Mahmoud Amri, Tunis.")
    word = "MAHMOUD"
    size = (W - 2 * PAD) / (width("heavy", word, 1) - 0.045 * len(word))  # fit the card, as .footer-word
    ls = -0.045 * size
    s.css.append("@keyframes rise{from{transform:translateY(105%);opacity:0}to{transform:none;opacity:1}}"
                 ".ch{transform-box:fill-box;animation:rise .85s cubic-bezier(.22,1,.36,1) both}"
                 + "".join(f".ch{n}{{animation-delay:{.3 + .055 * n:.3f}s}}" for n in range(len(word)))
                 + "@media (prefers-reduced-motion:reduce){.ch{animation:none}}")
    s.add(f'<defs><clipPath id="c"><path d="M0 34A34 34 0 0 1 34 0H{W - 34}A34 34 0 0 1 {W} 34V{H}H0Z"/></clipPath></defs>'
          f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{C["paper2"]}"/>')
    for n, line in enumerate(SIGNOFF):
        s.text(PAD, 84 + 38 * n, line, "serif", 34, C["ink"], ls=-0.68, maxw=560)
    pw = width("body", "mahmoudamri.me", 20, -0.4) + 2 * 26 + 22
    s.add(f'<rect x="{W - PAD - pw:g}" y="52" width="{pw:g}" height="52" rx="26" fill="none" stroke="{C["ink"]}"/>')
    s.text(W - PAD - pw + 26, 85, "mahmoudamri.me", "body", 20, C["ink"], ls=-0.4)
    s.add(arrow(W - PAD - 26 - 12, 72, 12, C["ink"], 1.6))
    s.text(PAD, 172, "© 2026 Mahmoud Amri · Tunis, Tunisia", "body", 12.5, C["soft"])
    s.text(W - PAD, 172, "Drawn in SVG · python assets/build.py", "body", 12.5, C["soft"], anchor="end")
    x = PAD
    for n, ch in enumerate(word):
        s.text(x, H + size * .06, ch, "heavy", size, C["ink"], cls=f"ch ch{n}")
        x += width("heavy", ch, size) + ls
    s.add("</g>")
    return s.render()


# ---------------------------------------------------------------- readme
def img(src: str, width_: str, alt: str, href: str | None = None) -> str:
    tag = f'<img src="{src}" width="{width_}" alt={quoteattr(alt)}/>'
    return f'<a href="{href}">{tag}</a>' if href else tag


def readme(alts: dict[str, str]) -> str:
    contacts = "\n".join(img(f"assets/contact-{slug}.svg", "32%", f"{label}: {value}", url)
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
{img("assets/header.svg", "100%", alts["header"], SITE)}
</p>

<p align="center">
{contacts}
</p>

<p align="center">
{img("assets/about.svg", "100%", alts["about"])}
</p>

<p align="center">
{img("assets/section-work.svg", "100%", alts["section-work"])}
</p>

{rows_md}

<p align="center"><sub>MORE WORK → {more}</sub></p>

<p align="center">
{img("assets/experience.svg", "100%", alts["experience"])}
</p>

<p align="center"><sub>VERIFY CERTIFICATES → {certs}</sub></p>

<p align="center">
{img("assets/stack.svg", "100%", alts["stack"])}
</p>

<p align="center">
{img("assets/section-activity.svg", "100%", alts["section-activity"])}
</p>

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="{RAW}/snake-poster-dark.svg"/>
  <img src="{RAW}/snake-poster-light.svg" width="100%" alt="Contribution graph being eaten by a snake"/>
</picture>
</p>

<p align="center">
{img("assets/footer.svg", "100%", "Applied AI and full-stack systems, built to last past the demo.", SITE)}
</p>
"""


def main() -> None:
    files, alts = {}, {}
    files["header"], alts["header"] = header()
    files["about"], alts["about"] = manifesto()
    files["section-work"], alts["section-work"] = section(
        "WORK", [f"SELECTED · {len(PROJECTS):02d} PROJECTS", "CLICK A CARD TO OPEN IT"], dark=True)
    for i, p in enumerate(PROJECTS, 1):
        files[f"card-{p['slug']}"], alts[p["slug"]] = card(i, p)
    files["experience"], alts["experience"] = experience()
    files["stack"], alts["stack"] = stack()
    files["section-activity"], alts["section-activity"] = section(
        "ACTIVITY", ["COMMITS · LAST 12 MONTHS", "REDRAWN DAILY"], dark=False)
    for slug, label, value, _ in CONTACTS:
        files[f"contact-{slug}"] = contact(label, value)
    files["footer"] = footer()

    keep = {f"{name}.svg" for name in files}
    for old in ASSETS.glob("*.svg"):  # panels from an earlier layout
        if old.name not in keep:
            old.unlink()
    for name, content in files.items():
        ET.fromstring(content)  # fails loudly on malformed SVG
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8", newline="\n")
    (ROOT / "README.md").write_text(readme(alts), encoding="utf-8", newline="\n")
    total = sum(len(c) for c in files.values())
    print(f"wrote {len(files)} SVGs ({total / 1024:.0f} KB) + README.md")


if __name__ == "__main__":
    main()
