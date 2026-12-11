"""Inline SVG art for the Mr. Robot site.

Every scene retells one of the README's own diagrams (docs/diagrams/*.svg) in the ry-ops family's
colours: the two-layer architecture, the control loop, the memory adapter, the co-op and the Hat
constellation. They are drawn in the page's CSS variables, so they follow light and dark mode, and
every Hat's colour sits beside its name, so no colour carries meaning alone. Nothing here borrows
from the TV series the project is named for: no logos, masks, typefaces or characters.

Motion rule: every scene moves once, when it scrolls into view, and then holds still. Each
picture's default attributes are its final frame, so a reader with reduced motion, with "Pause
motion" on, without JavaScript, or looking at a still render, sees the whole outcome. SMIL
animations carry begin="indefinite" and site.js starts them; CSS motion only runs on a scene that
site.js has marked to play. Lines that draw themselves have pathLength="100".
"""

from __future__ import annotations

import math
import re
from html import escape
from pathlib import Path

HERE = Path(__file__).parent

# --- ry-ops mark and small icons (shared with every ry-ops site) -----------------------------

RYOPS_PATH = re.search(r' d="([^"]+)"', (HERE / "ry-ops.svg").read_text()).group(1)
RYOPS_BOX = "0 0 163.493 180.469"


def ryops(cls: str = "mark", title: str = "") -> str:
    """The ry-ops mark in the current text colour, so it follows light and dark mode."""
    label = f'role="img" aria-label="{escape(title)}"' if title else 'aria-hidden="true"'
    return f'<svg class="{cls}" viewBox="{RYOPS_BOX}" {label} focusable="false"><path fill="currentColor" d="{RYOPS_PATH}"/></svg>'


SUN = (
    '<svg class="sun ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/>'
    '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
)
MOON = '<svg class="moon ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'
STAR = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/></svg>'
)
BOOK = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M5 4h9l5 5v11H5z"/><path d="M14 4v5h5M8.5 13h7M8.5 16.5h5"/></svg>'
)


def svg(w: float, h: float, cls: str, tid: str, title: str, desc: str, body: str) -> str:
    return (
        f'<svg class="art {cls}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{tid}-t {tid}-d" '
        f'xmlns="http://www.w3.org/2000/svg"><title id="{tid}-t">{escape(title)}</title>'
        f'<desc id="{tid}-d">{escape(desc)}</desc>{body}</svg>'
    )


def t(x: float, y: float, s: str, cls: str = "", anchor: str = "middle", extra: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return f'<text x="{x:g}" y="{y:g}"{a}{c}{extra}>{escape(s)}</text>'


# --- A robot in a Hat -------------------------------------------------------------------------------


def robot(x: float, y: float, color: str, *, s: float = 1.0, i: int = 0, label: str = "", sub: str = "", proposed: bool = False) -> str:
    """A small robot wearing a Hat of the ADR's colour, standing with its feet at (x, y).
    `color` is the ADR frontmatter's color: white, black, gray, red, blue, green, purple or none."""
    dash = ' stroke-dasharray="3 3"' if proposed else ""
    body = (
        f'<path class="hat hat-{color}"{dash} d="M-12,-40 Q-12,-54 0,-54 Q12,-54 12,-40 Z"/>'
        f'<rect class="hat hat-{color}"{dash} x="-21" y="-42" width="42" height="6" rx="3"/>'
        '<rect class="head" x="-16" y="-34" width="32" height="26" rx="7"/>'
        '<rect class="eye" x="-9" y="-25" width="5" height="6" rx="1"/><rect class="eye" x="4" y="-25" width="5" height="6" rx="1"/>'
        '<path class="legs" d="M-10,-8 V0 M10,-8 V0"/>'
    )
    lab = ""
    if label:
        lab += t(0, 20, label, "tiny")
    if sub:
        lab += t(0, 36, sub, "small dim")
    # The position lives on an outer group: the landing animation sets the CSS transform of the
    # .robot group, and a CSS transform replaces an SVG transform attribute on the same element,
    # which would drop every robot at the picture's top-left corner once it lands. The outer group
    # is class "at" so it keeps the view-box origin: scaling about its fill box would shift it.
    return f'<g class="at" transform="translate({x:g} {y:g}) scale({s:g})"><g class="robot" style="--i:{i}">{body}{lab}</g></g>'


# --- The hero: two layers ----------------------------------------------------------------------------

HERO_TITLE = "Mr. Robot's two layers"
HERO_DESC = (
    "Layer 2, the orchestrator, keeps a heartbeat and on each tick decides per robot: assess, "
    "reinforce, repurpose or assign. Tasks flow down to five Hat robots (White, Black, Blue, Purple "
    "and Red Team) and findings flow back up. Layer 1, the arsenal, holds the arcade (findings, "
    "tasks, robots and scope), the playbook that turns findings into tasks, and the memory over "
    "aiana's FTS5, Qdrant and Redis."
)
CREW = [("white", "WHITE"), ("black", "BLACK"), ("blue", "BLUE"), ("purple", "PURPLE"), ("red", "RED·T")]
DECISIONS = ("ASSESS", "REINFORCE", "REPURPOSE", "ASSIGN")
ARSENAL = [
    ("THE ARCADE", "findings · tasks · robots · scope"),
    ("THE PLAYBOOK", "findings → tasks (unlock rules)"),
    ("THE MEMORY", "aiana · Qdrant · Redis"),
]


def _pill(x: float, y: float, w: float, label: str, i: int) -> str:
    return (
        f'<g class="pop" style="--i:{i}"><rect class="box" x="{x - w / 2:g}" y="{y - 17:g}" width="{w:g}" height="34" rx="17"/>'
        f'{t(x, y + 5, label, "tiny")}</g>'
    )


def _core(x: float, y: float, r: float) -> str:
    pulses = "".join(f'<circle class="pulse" style="--i:{k}" cx="{x:g}" cy="{y:g}" r="{r:g}"/>' for k in range(3))
    return (
        f'{pulses}<circle class="node" cx="{x:g}" cy="{y:g}" r="{r:g}"/>'
        f'<path class="wire acc" d="M{x - r * .62:g},{y + 14:g} h{r * .3:g} l{r * .12:g},-14 l{r * .14:g},24 l{r * .12:g},-16 h{r * .36:g}"/>'
        f'{t(x, y - 10, "Mr. Robot", "small")}'
    )


def _layer(x: float, y: float, w: float, h: float, label: str) -> str:
    return f'<rect class="layer" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="14"/>{t(x + 20, y + 26, label, "tiny dim", "start")}'


def _arsenal_box(x: float, y: float, w: float, h: float, title: str, sub: str, i: int, chips: bool) -> str:
    inner = f'<rect class="box" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="10"/>{t(x + 18, y + 32, title, "mono", "start")}{t(x + 18, y + 54, sub, "small dim", "start")}'
    if chips:
        for k, c in enumerate(("FTS5", "Qdrant", "Redis")):
            cx = x + 18 + k * 82
            inner += f'<rect class="frame2" x="{cx:g}" y="{y + h - 36:g}" width="72" height="22" rx="11"/>{t(cx + 36, y + h - 21, c, "tiny")}'
    return f'<g class="rise" style="--i:{i}">{inner}</g>'


def hero_wide() -> str:
    W, H = 1200, 610
    cx, cy = 600, 112
    xs = (240, 420, 600, 780, 960)
    body = _layer(20, 20, 1160, 186, "LAYER 2 — THE ORCHESTRATOR")
    body += _core(cx, cy, 42) + t(cx + 54, cy + 46, "heartbeat ♥", "small dim", "start")
    for k, (x, lab) in enumerate(zip((170, 365, 835, 1030), DECISIONS)):
        body += _pill(x, cy, 150, lab, k + 1)
    body += f'<path class="wire draw" pathLength="100" d="M245,{cy} H290 M440,{cy} H558 M642,{cy} H760 M910,{cy} H955"/>'
    for k, x in enumerate(xs):
        body += f'<path class="wire draw" pathLength="100" style="--i:{k}" d="M{cx},{cy + 42} C{cx},240 {x},230 {x},282"/>'
    body += t(330, 246, "tasks ▼", "mono acc") + t(870, 246, "findings ▲", "mono okt")
    for k, ((color, lab), x) in enumerate(zip(CREW, xs)):
        body += robot(x, 352, color, i=k, label=lab)
        body += f'<path class="wire dash" d="M{x},{392} V{452}"/>'
        body += f'<rect class="task" style="--i:{k}" x="{x - 26:g}" y="262" width="16" height="10" rx="2"/>'
        body += f'<rect class="found" style="--i:{k}" x="{x + 10:g}" y="262" width="16" height="10" rx="2"/>'
    body += _layer(20, 414, 1160, 176, "LAYER 1 — THE ARSENAL")
    for k, (title, sub) in enumerate(ARSENAL):
        body += _arsenal_box(50 + k * 380, 452, 340, 118, title, sub, k + 2, title == "THE MEMORY")
    body += (
        '<circle class="dot" r="6" opacity="0">'
        f'<animate attributeName="opacity" values="0;1;1;1;0" dur="2.6s" begin="indefinite"/>'
        f'<animateMotion dur="2.6s" begin="indefinite" path="M{cx},{cy + 42} C{cx},240 {xs[1]},230 {xs[1]},282 M{xs[1]},282 C{xs[1]},230 {cx},240 {cx},{cy + 42}"/>'
        "</circle>"
    )
    return svg(W, H, "hero wide", "hero-w", HERO_TITLE, HERO_DESC, body)


def hero_narrow() -> str:
    W, H = 360, 800
    cx, cy = 180, 92
    body = _layer(10, 10, 340, 262, "LAYER 2 — THE ORCHESTRATOR")
    body += _core(cx, cy, 36) + t(cx, 146, "heartbeat ♥", "small dim")
    for k, lab in enumerate(DECISIONS):
        body += _pill(98 + (k % 2) * 164, 186 + (k // 2) * 44, 146, lab, k + 1)
    body += t(70, 304, "tasks ▼", "mono acc") + t(290, 304, "findings ▲", "mono okt")
    for k, (color, lab) in enumerate(CREW):
        x = 40 + k * 70
        body += robot(x, 384, color, s=0.78, i=k, label=lab)
        body += f'<path class="wire dash" d="M{x},{404} V{420}"/>'
    body += _layer(10, 420, 340, 370, "LAYER 1 — THE ARSENAL")
    for k, (title, sub) in enumerate(ARSENAL):
        h = 118 if title == "THE MEMORY" else 88
        y = 460 + k * 104
        body += _arsenal_box(26, y, 308, h, title, sub, k + 2, title == "THE MEMORY")
    return svg(W, H, "hero narrow", "hero-n", HERO_TITLE, HERO_DESC, body)


# --- The control loop ---------------------------------------------------------------------------

LOOP_TITLE = "The control loop"
LOOP_STATIONS = [
    ("TICK", "heartbeat"),
    ("READ ARCADE", "findings · tasks · robots"),
    ("ASSESS", "the brain, per robot"),
    ("DECIDE", "leave · reinforce · repurpose · assign"),
    ("ROBOTS WORK", "claim · act · complete"),
    ("POST FINDING", "to the arcade"),
    ("PLAYBOOK UNLOCKS", "unlock rules fire"),
    ("ENQUEUE TASKS", "ready for the next tick"),
]
LOOP_DESC = (
    "Eight stations around a ring, one tick per turn: the heartbeat ticks, the brain reads the arcade, "
    "assesses each robot and decides to leave, reinforce, repurpose or assign it; robots work and post "
    "findings; the playbook's unlock rules fire and enqueue tasks; then the ring starts again. "
    "Assist versus gang-up is emergent from the same ready and blocker machinery."
)
LOOP_NOTES = ('// emergent: assist vs gang-up', '// "ready" → robots pull on tick', "// blocker → resolved_by re-routes")


def loop_wide() -> str:
    W, H = 1200, 560
    cx, cy, r = 600, 280, 190
    ring = f"M{cx},{cy - r} A{r},{r} 0 1,1 {cx},{cy + r} A{r},{r} 0 1,1 {cx},{cy - r}"
    body = f'<path class="ring" d="{ring}"/><path class="trace" pathLength="100" d="{ring}"/>'
    for k, (name, sub) in enumerate(LOOP_STATIONS):
        a = math.radians(-90 + k * 45)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        lx, ly = cx + (r + 46) * math.cos(a), cy + (r + 38) * math.sin(a)
        anchor = "middle" if abs(math.cos(a)) < 0.2 else ("start" if math.cos(a) > 0 else "end")
        if k in (0, 4):
            ly += -6 if k == 0 else 14
        body += (
            f'<g class="station" style="--i:{k}"><circle class="node" cx="{x:.1f}" cy="{y:.1f}" r="22"/>'
            f'{t(x, y + 5, str(k + 1), "mono")}{t(lx, ly, name, "mono", anchor)}{t(lx, ly + 18, sub, "small dim", anchor)}</g>'
        )
        body += f'<circle class="tick" style="--i:{k}" cx="{x:.1f}" cy="{y:.1f}" r="22"/>'
    body += t(cx, cy - 18, "read.", "mono") + t(cx, cy + 6, "decide.", "mono") + t(cx, cy + 30, "repeat.", "mono acc")
    for k, n in enumerate(LOOP_NOTES):
        body += t(40, 460 + k * 24, n, "small dim", "start")
    body += (
        f'<g transform="translate({cx} {cy - r})"><circle class="dot" r="8">'
        f'<animateMotion dur="3.4s" begin="indefinite" path="M0,0 A{r},{r} 0 1,1 0,{2 * r} A{r},{r} 0 1,1 0,0"/></circle></g>'
    )
    return svg(W, H, "loop wide", "loop-w", LOOP_TITLE, LOOP_DESC, body)


def loop_narrow() -> str:
    W, H = 360, 740
    top, step = 50, 74
    bottom = top + step * 7
    body = f'<path class="ring" d="M44,{top} V{bottom}"/><path class="trace" pathLength="100" d="M44,{top} V{bottom}"/>'
    body += f'<path class="wire dash" d="M44,{bottom} C10,{bottom + 50} 6,{top - 40} 44,{top - 22}"/>'
    for k, (name, sub) in enumerate(LOOP_STATIONS):
        y = top + k * step
        body += (
            f'<g class="station" style="--i:{k}"><circle class="node" cx="44" cy="{y}" r="20"/>{t(44, y + 5, str(k + 1), "mono")}'
            f'{t(80, y - 2, name, "mono", "start")}{t(80, y + 16, sub, "small dim", "start")}</g>'
            f'<circle class="tick" style="--i:{k}" cx="44" cy="{y}" r="20"/>'
        )
    body += t(80, bottom + 62, "read. decide. repeat.", "mono acc", "start")
    for k, n in enumerate(LOOP_NOTES):
        body += t(20, bottom + 100 + k * 20, n, "small dim", "start")
    return svg(W, H, "loop narrow", "loop-n", LOOP_TITLE, LOOP_DESC, body)


# --- The memory --------------------------------------------------------------------------------

MEM_TITLE = "The memory: one adapter, three backends"


def mem_desc(m: dict, cold: str, cached: str) -> str:
    return (
        f"The orchestrator and the Hat robots call one adapter, server/memory.py, which recalls, records, "
        f"caches and fuses. Writes fan out to aiana (SQLite and FTS5), Qdrant ({m['dims']}-dimensional cosine "
        f"vectors from {m['model']}) and Redis (a recall cache with a {m['ttl']}-second TTL). Reads fan in, "
        f"fusing FTS5 and Qdrant results by reciprocal rank fusion with k={m['rrf_k']}. A cold recall takes "
        f"about {cold}; a cached one about {cached}."
    )


def _mem_parts(m: dict) -> tuple[list[tuple[str, str]], list[tuple[str, str, str]]]:
    callers = [("ORCHESTRATOR", "triage · reinforce/repurpose · summary"), ("HAT ROBOTS", "task pickup · task outcome")]
    backends = [
        ("aiana", "SQLite · FTS5", "durable · full-text"),
        ("Qdrant", f"vectors · {m['dims']}-d · cosine", m["model"]),
        ("Redis", f"recall cache · TTL {m['ttl']}s", "INCR on write → coarse invalidate"),
    ]
    return callers, backends


def _bars(x: float, y: float, w: float, cold: str, cached: str) -> str:
    c, h = float(cold.split()[0]), float(cached.split()[0])
    wc = max(4.0, w * h / c)
    return (
        f'{t(x, y - 12, "cold path ≈ " + cold, "small", "start")}'
        f'<rect class="bar bg" x="{x:g}" y="{y:g}" width="{w:g}" height="12" rx="6"/>'
        f'<rect class="bar grow" style="--i:0" x="{x:g}" y="{y:g}" width="{w:g}" height="12" rx="6"/>'
        f'{t(x, y + 44, "cache hit ≈ " + cached, "small", "start")}'
        f'<rect class="bar bg" x="{x:g}" y="{y + 56:g}" width="{w:g}" height="12" rx="6"/>'
        f'<rect class="bar ok grow" style="--i:1" x="{x:g}" y="{y + 56:g}" width="{wc:.1f}" height="12" rx="6"/>'
    )


def memory_wide(m: dict, cold: str, cached: str) -> str:
    W, H = 1200, 560
    callers, backends = _mem_parts(m)
    body = ""
    for k, (title, sub) in enumerate(callers):
        y = 70 + k * 130
        body += f'<g class="rise" style="--i:{k}"><rect class="box" x="30" y="{y}" width="300" height="80" rx="10"/>{t(50, y + 34, title, "mono", "start")}{t(50, y + 58, sub, "small dim", "start")}</g>'
        body += f'<path class="wire draw" pathLength="100" style="--i:{k}" d="M330,{y + 40} C390,{y + 40} 380,190 440,190"/>'
    body += (
        '<g class="pop" style="--i:2"><rect class="box" x="440" y="140" width="320" height="100" rx="12" style="stroke:var(--accent);stroke-width:1.8"/>'
        f'{t(600, 180, "server/memory.py", "mono acc")}{t(600, 206, "recall · record · cache · fuse", "small dim")}</g>'
    )
    for k, (title, sub, note) in enumerate(backends):
        y = 40 + k * 120
        body += f'<path class="wire draw" pathLength="100" style="--i:{k + 2}" d="M760,190 C820,190 800,{y + 45} 860,{y + 45}"/>'
        body += (
            f'<g class="rise" style="--i:{k + 3}"><rect class="box" x="860" y="{y}" width="310" height="90" rx="10"/>'
            f'{t(880, y + 32, title, "mono", "start")}{t(880, y + 54, sub, "small", "start")}{t(880, y + 74, note, "small dim", "start")}</g>'
        )
    body += t(600, 278, f"FTS5 + Qdrant fused (RRF k={m['rrf_k']})", "small", extra="")
    body += t(600, 300, "// writes fan out · reads fan in", "small dim")
    body += _bars(440, 420, 700, cold, cached)
    body += t(40, 520, "judgment compounds across boxes.", "mono acc", "start")
    return svg(W, H, "memory wide", "mem-w", MEM_TITLE, mem_desc(m, cold, cached), body)


def memory_narrow(m: dict, cold: str, cached: str) -> str:
    W, H = 360, 900
    callers, backends = _mem_parts(m)
    body = ""
    for k, (title, sub) in enumerate(callers):
        y = 20 + k * 96
        body += f'<g class="rise" style="--i:{k}"><rect class="box" x="16" y="{y}" width="328" height="76" rx="10"/>{t(32, y + 32, title, "mono", "start")}{t(32, y + 54, sub, "small dim", "start")}</g>'
    body += '<path class="wire draw" pathLength="100" d="M180,192 V232"/>'
    body += (
        '<g class="pop" style="--i:2"><rect class="box" x="16" y="232" width="328" height="84" rx="12" style="stroke:var(--accent);stroke-width:1.8"/>'
        f'{t(180, 266, "server/memory.py", "mono acc")}{t(180, 290, "recall · record · cache · fuse", "small dim")}</g>'
    )
    body += t(180, 340, f"FTS5 + Qdrant fused (RRF k={m['rrf_k']})", "small")
    for k, (title, sub, note) in enumerate(backends):
        y = 366 + k * 108
        body += f'<g class="rise" style="--i:{k + 3}"><rect class="box" x="16" y="{y}" width="328" height="92" rx="10"/>{t(32, y + 32, title, "mono", "start")}{t(32, y + 54, sub, "small", "start")}{t(32, y + 76, note, "small dim", "start")}</g>'
    body += _bars(16, 726, 328, cold, cached)
    body += t(16, 870, "judgment compounds across boxes.", "mono acc", "start")
    return svg(W, H, "memory narrow", "mem-n", MEM_TITLE, mem_desc(m, cold, cached), body)


# --- The co-op (proposed) ----------------------------------------------------------------------

COOP_TITLE = "The co-op, proposed in ADR-0015"
COOP_DESC = (
    "Proposed, not built. In event mode a host operator's local Qdrant becomes the co-op vault for one "
    "event. The host shares a join key out of band (four chunks of four characters, with a 24-hour "
    "TTL); participants A, B and C share scrubbed, solved-only progress into the vault and recall from "
    "it at triage, reinforce and repurpose. An upcoming htb-api MCP server feeds HackTheBox challenge "
    "metadata to the host. A Qdrant Cloud mode is also proposed for asynchronous, global sharing."
)


def _key(x: float, y: float, cell: float = 9) -> str:
    """The join key, drawn as four chunks of four blocks. Never as characters: it's a secret's shape."""
    out = ""
    for c in range(4):
        for b in range(4):
            out += f'<rect x="{x + c * (cell * 4 + 12) + b * (cell + 1):g}" y="{y:g}" width="{cell:g}" height="{cell * 1.4:g}" rx="1.5"/>'
    return f'<g class="key">{out}</g>'


def _stamp(x: float, y: float) -> str:
    return f'<g class="pop" style="--i:0"><rect class="box dash" x="{x:g}" y="{y:g}" width="200" height="34" rx="6"/>{t(x + 100, y + 22, "PROPOSED · ADR-0015", "tiny acc")}</g>'


def coop_wide() -> str:
    W, H = 1200, 520
    body = _stamp(960, 20)
    body += f'<g class="rise" style="--i:0"><rect class="box dash" x="30" y="90" width="180" height="84" rx="10"/>{t(46, 122, "htb-api", "mono", "start")}{t(46, 146, "MCP · sibling · upcoming", "small dim", "start")}</g>'
    body += f'<path class="wire dash draw" pathLength="100" d="M210,132 H300"/>{t(255, 120, "FEED ▸", "tiny dim")}'
    body += f'<g class="rise" style="--i:1"><rect class="box" x="300" y="90" width="190" height="84" rx="10"/>{t(320, 122, "HOST", "mono", "start")}{t(320, 146, "primary · owns the vault", "small dim", "start")}</g>'
    body += f'<path class="wire draw" pathLength="100" style="--i:1" d="M490,132 H560"/>{t(525, 118, "HOSTS", "tiny dim")}'
    body += (
        '<g class="pop" style="--i:2"><rect class="box dash" x="560" y="60" width="300" height="300" rx="16"/>'
        f'{t(710, 100, "CO-OP VAULT", "mono")}{t(710, 122, "host’s Qdrant · event-scoped", "small dim")}'
        f'<path class="lock" d="M690,170 v-12 a20,20 0 0 1 40,0 v12"/><rect class="lock" x="682" y="170" width="56" height="44" rx="6"/>'
        f'{t(710, 256, "JOIN KEY", "tiny")}{_key(598, 270)}{t(710, 318, "shared out of band · 24h TTL", "small dim")}</g>'
    )
    for k, op in enumerate(("OP · A", "OP · B", "OP · C")):
        y = 70 + k * 110
        body += f'<path class="wire ok draw" pathLength="100" style="--i:{k + 2}" d="M940,{y + 40} C900,{y + 40} 900,210 860,210"/>'
        body += robot(1010, y + 72, "none", s=0.72, i=k + 2, proposed=True)
        body += f'{t(1060, y + 36, op, "mono", "start")}{t(1060, y + 56, "participant", "small dim", "start")}'
    body += t(900, 404, "SHARE (scrubbed) ▸   ◂ RECALL", "tiny okt")
    body += (
        f'<g class="rise" style="--i:5"><rect class="box dash" x="30" y="420" width="510" height="76" rx="10"/>'
        f'{t(50, 450, "ALSO AVAILABLE · QDRANT CLOUD", "tiny", "start")}{t(50, 476, "cloud mode · async · global · always-on", "small dim", "start")}</g>'
    )
    body += t(30, 250, "SHARE — solved-only writes", "small", "start") + t(30, 272, "through the scrubber", "small", "start")
    body += t(30, 310, "RECALL — reads at triage /", "small dim", "start") + t(30, 332, "reinforce / repurpose", "small dim", "start")
    return svg(W, H, "coop wide", "coop-w", COOP_TITLE, COOP_DESC, body)


def coop_narrow() -> str:
    W, H = 360, 860
    body = _stamp(80, 12)
    body += f'<g class="rise" style="--i:0"><rect class="box dash" x="16" y="70" width="328" height="70" rx="10"/>{t(32, 100, "htb-api", "mono", "start")}{t(32, 122, "MCP · sibling · upcoming · challenge feed", "small dim", "start")}</g>'
    body += '<path class="wire dash" d="M180,140 V166"/>'
    body += f'<g class="rise" style="--i:1"><rect class="box" x="16" y="166" width="328" height="70" rx="10"/>{t(32, 196, "HOST", "mono", "start")}{t(32, 218, "primary · owns the vault", "small dim", "start")}</g>'
    body += '<path class="wire" d="M180,236 V262"/>'
    body += (
        '<g class="pop" style="--i:2"><rect class="box dash" x="16" y="262" width="328" height="250" rx="16"/>'
        f'{t(180, 296, "CO-OP VAULT", "mono")}{t(180, 318, "host’s Qdrant · event-scoped", "small dim")}'
        f'<path class="lock" d="M160,360 v-12 a20,20 0 0 1 40,0 v12"/><rect class="lock" x="152" y="360" width="56" height="44" rx="6"/>'
        f'{t(180, 436, "JOIN KEY", "tiny")}{_key(68, 450)}{t(180, 494, "shared out of band · 24h TTL", "small dim")}</g>'
    )
    for k, op in enumerate(("OP · A", "OP · B", "OP · C")):
        x = 60 + k * 120
        body += f'<path class="wire ok" d="M{x},560 C{x},540 180,540 180,512"/>'
        body += robot(x, 626, "none", s=0.7, i=k + 2, proposed=True) + t(x, 650, op, "mono") + t(x, 668, "participant", "small dim")
    body += t(180, 700, "SHARE (scrubbed) ▸   ◂ RECALL", "tiny okt")
    body += (
        f'<g class="rise" style="--i:5"><rect class="box dash" x="16" y="730" width="328" height="76" rx="10"/>'
        f'{t(32, 760, "ALSO AVAILABLE · QDRANT CLOUD", "tiny", "start")}{t(32, 786, "cloud mode · async · global · always-on", "small dim", "start")}</g>'
    )
    return svg(W, H, "coop narrow", "coop-n", COOP_TITLE, COOP_DESC, body)


# --- The Hat constellation ---------------------------------------------------------------------

HATS_TITLE = "The Hat constellation"


def hats_desc(hats: list[dict]) -> str:
    acc = [h["hat"] for h in hats if h["status"] == "Accepted"]
    pro = [h["hat"] for h in hats if h["status"] != "Accepted"]
    return (
        f"{len(hats)} Hat personas orbit the Mr. Robot core, each an ADR. Accepted, drawn solid: "
        f"{', '.join(acc)}. Proposed, drawn dashed: {', '.join(pro)}. Every Hat: intent, ethics, behavior."
    )


def _hat_label(h: dict) -> tuple[str, str]:
    mark = "✓ Accepted" if h["status"] == "Accepted" else "⏳ Proposed"
    return h["hat"], f"ADR-{h['n']} · {mark}"


def hats_wide(hats: list[dict]) -> str:
    W, H = 1200, 600
    cx, cy = 600, 300
    body = f'<ellipse class="layer" cx="{cx}" cy="{cy}" rx="450" ry="220"/><ellipse class="layer" cx="{cx}" cy="{cy}" rx="250" ry="120"/>'
    body += f'<g class="pop"><circle class="node" cx="{cx}" cy="{cy}" r="52"/>{t(cx, cy - 4, "CORE", "tiny dim")}{t(cx, cy + 16, "Mr. Robot", "small")}</g>'
    n = len(hats)
    for k, h in enumerate(hats):
        a = math.radians(-90 + k * 360 / n)
        x, y = cx + 450 * math.cos(a), cy + 220 * math.sin(a) + 18
        name, sub = _hat_label(h)
        body += robot(x, y, h["color"], s=0.8, i=k, label=name.upper(), sub=sub, proposed=h["status"] != "Accepted")
    body += t(30, 570, "every Hat: intent · ethics · behavior.", "mono acc", "start")
    body += t(1170, 40, "solid ✓ Accepted · dashed ⏳ Proposed", "small dim", "end")
    return svg(W, H, "hats wide", "hats-w", HATS_TITLE, hats_desc(hats), body)


def hats_narrow(hats: list[dict]) -> str:
    rows = math.ceil(len(hats) / 2)
    W, H = 360, 184 + rows * 112  # the bottom 34 units stay clear for the Replay button
    body = f'<g class="pop"><circle class="node" cx="180" cy="56" r="40"/>{t(180, 52, "CORE", "tiny dim")}{t(180, 70, "Mr. Robot", "small")}</g>'
    for k, h in enumerate(hats):
        x, y = 92 + (k % 2) * 176, 190 + (k // 2) * 112
        name, sub = _hat_label(h)
        body += robot(x, y, h["color"], s=0.72, i=k, label=name.upper(), sub=sub, proposed=h["status"] != "Accepted")
    body += t(180, H - 50, "every Hat: intent · ethics · behavior.", "mono acc")
    return svg(W, H, "hats narrow", "hats-n", HATS_TITLE, hats_desc(hats), body)


def persona(h: dict) -> str:
    """One Hat's portrait for the picker."""
    name, sub = _hat_label(h)
    proposed = h["status"] != "Accepted"
    body = '<rect class="frame" x="1" y="1" width="198" height="218" rx="16"/>' + robot(100, 170, h["color"], s=2.2, proposed=proposed)
    body += t(100, 200, sub, "small dim")
    return svg(200, 220, "portrait", f"hat-{h['n']}-pic", f"{name} robot", f"A robot wearing the {h['color']} hat of {name}, {sub}.", body)


# --- The social card -------------------------------------------------------------------------------

# Light-mode values of the page's CSS variables, for still renders (rsvg has no var()).
LIGHT = {
    "--bg": "#f2f0e9", "--panel": "#faf9f5", "--ink": "#161514", "--stone": "#5f5d57", "--rule": "#d8d4c9",
    "--accent": "#d0213a", "--accent-ink": "#a3142a", "--ok": "#2f6b45",
    "--h-white": "#ffffff", "--h-black": "#161514", "--h-gray": "#8d8a83", "--h-red": "#d0213a",
    "--h-blue": "#2f5fb8", "--h-green": "#2f7d4a", "--h-purple": "#6b3fb0",
}  # fmt: skip


def still(markup: str) -> str:
    """The art as a self-contained light-mode SVG, for librsvg (stills and the social card): the
    page's own .art rules from style.css, with every var() resolved to its light value, go into
    the SVG as a style block, and the animations are dropped so each picture shows its final frame."""
    css = (HERE / "style.css").read_text()
    root = css[css.index(":root{") : css.index("}", css.index(":root{"))]
    vals = {k: v for k, v in re.findall(r"(--[\w-]+):([^;]+)", root)}
    vals = {k: (re.match(r"light-dark\(([^,]+),", v).group(1) if v.startswith("light-dark(") else v) for k, v in vals.items()}
    vals.update(LIGHT)
    rules = "\n".join(line for line in css.splitlines() if line.startswith(".art "))
    rules = re.sub(r"var\((--[\w-]+)\)", lambda m: vals[m.group(1)], rules)
    out = re.sub(r"<(animate|animateMotion|animateTransform|set)\b[^>]*/>", "", markup)
    out = re.sub(r"<(animate|animateMotion|animateTransform|set)\b.*?</\1>", "", out, flags=re.S)
    if "xmlns=" not in out[: out.index(">")]:
        out = out.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return re.sub(r"(<svg[^>]*>)", lambda m: m.group(1) + f"<style>{rules}</style>", out, count=1)


def social_card(stats: list[tuple[int, str]], version: str, tagline: str, crew: list[tuple[str, str]]) -> str:
    L = LIGHT
    cells = []
    for k, (n, label) in enumerate(stats):
        x = 70 + k * 165
        cells.append(
            f'<text x="{x}" y="532" font-family="Schibsted Grotesk" font-weight="650" font-size="46" fill="{L["--ink"]}">{n}</text>'
            f'<text x="{x}" y="562" font-family="JetBrains Mono" font-size="15" fill="{L["--stone"]}">{escape(label)}</text>'
        )
    bots = '<g class="art">' + "".join(robot(860 + (k % 2) * 150 + (k // 2 == 2) * 75, 200 + (k // 2) * 150, c, s=1.5, label=lab) for k, (c, lab) in enumerate(crew)) + "</g>"
    return still(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
        f'<rect width="1200" height="630" fill="{L["--bg"]}"/>'
        f'<rect x="780" width="420" height="630" fill="{L["--panel"]}"/>'
        f'<path d="M780 0V630" stroke="{L["--rule"]}"/>'
        f'<g transform="translate(70 64)" fill="{L["--ink"]}"><svg width="34" height="38" viewBox="{RYOPS_BOX}"><path d="{RYOPS_PATH}"/></svg></g>'
        f'<text x="118" y="93" font-family="Schibsted Grotesk" font-weight="650" font-size="26" fill="{L["--ink"]}">ry-ops.dev</text>'
        f'<text x="70" y="214" font-family="Schibsted Grotesk" font-weight="700" font-size="100" letter-spacing="-4" fill="{L["--ink"]}">Mr. Robot</text>'
        f'<text x="70" y="282" font-family="Source Serif 4" font-size="34" fill="{L["--ink"]}">{escape(tagline)}</text>'
        f'<text x="70" y="328" font-family="Source Serif 4" font-size="24" fill="{L["--stone"]}">An ADR-driven HackTheBox co-pilot for Kali:</text>'
        f'<text x="70" y="360" font-family="Source Serif 4" font-size="24" fill="{L["--stone"]}">Hat personas, one task board, shared memory.</text>'
        f'<text x="70" y="410" font-family="JetBrains Mono" font-weight="600" font-size="15" fill="{L["--accent-ink"]}">FOR AUTHORIZED SECURITY TESTING ONLY · v{escape(version)}</text>'
        f'<path d="M70 470H730" stroke="{L["--rule"]}"/>'
        + "".join(cells)
        + bots
        + f'<text x="1130" y="600" text-anchor="end" font-family="JetBrains Mono" font-size="15" fill="{L["--stone"]}">ry-ops.github.io/mr-robot</text>'
        + "</svg>"
    )


# --- Small line icons for the "what is it" cards ---------------------------------------------------

ICONS = {
    "adr": '<path d="M12 5h14l8 8v26H12z"/><path d="M26 5v8h8"/><path class="a" d="M17 22h12M17 28h12M17 34h7"/>',
    "board": '<rect x="6" y="8" width="32" height="28" rx="2"/><path d="M17 8v28M28 8v28"/><path class="a" d="M9 14h5M20 14h5M20 20h5M31 14h4"/>',
    "loop": '<path d="M34 22a12 12 0 1 1-4-9"/><path class="a" d="M31 6v8h-8"/><circle class="a" cx="22" cy="22" r="2"/>',
    "brain": '<path d="M12 30c-4 0-6-3-6-6s2-5 4-5c0-4 3-7 7-7 2-3 8-3 10 0 4 0 7 3 7 7 2 0 4 2 4 5s-2 6-6 6"/><path class="a" d="M14 30h16M18 30v6M26 30v6"/>',
}


def icon(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 44 44" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'
