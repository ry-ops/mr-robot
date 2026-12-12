"""Build Mr. Robot's GitHub Pages site: python3 site/build.py [OUTDIR] (default: _site).

Standard library only, so the Pages workflow needs nothing but Python. It writes:

- index.html, the landing page. Its words come from README.md (the summary, the authorized-use
  note and every section) and how-to-install.md; its numbers and pictures from the repository:
  the ADRs' frontmatter, the MCP server's tools, the memory layer's constants, and two scenes
  computed by running the project's own guards (server/scope.py and server/sanitize.py) at build
  time. site/source.py reads them and fails the build when something it reads goes missing.
- adr/index.html: every ADR with its status, class, date and the opening of its Status section.
- tools/index.html: every tool the mr-robot MCP server exposes, from the code's own signatures
  and docstrings, with the ones that call the scope guard marked.
- One JSON-LD @graph per page, llms.txt, llms-full.txt, mr-robot.json, feed.xml (the decision
  log: every ADR by date), site.webmanifest, sitemap.xml, robots.txt, 404.html, the ry-ops mark
  as favicon and the social card (og.png).

python3 site/build.py --stills DIR renders every scene's final frame to PNGs, for reviews.
python3 site/build.py --og redraws site/og.png from site/art.py (with rsvg-convert, or librsvg
through ctypes where the binary isn't installed) and stamps site/og.json with what it shows;
site/test_site.py fails when the stamp is out of date. site/PLAYBOOK.md says how the site is put
together and what every ry-ops project site must match.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import art  # noqa: E402
import source as S  # noqa: E402

NAME = "Mr. Robot"
SLUG = "ry-ops/mr-robot"
SITE = "https://ry-ops.github.io/mr-robot/"
REPO = "https://github.com/ry-ops/mr-robot"
BLOB = REPO + "/blob/main/"
TREE = REPO + "/tree/main/"
BRAND = "ry-ops"
BRAND_URL = "https://ry-ops.dev"
TAGLINE = "Judgment that compounds across boxes."
TITLE = "Mr. Robot: an ADR-driven HackTheBox co-pilot where Hat personas work one task board"
STAR = art.STAR
ADR_URL = SITE + "adr/"
TOOLS_URL = SITE + "tools/"
OUT_OF_SCOPE = "192.0.2.10"  # TEST-NET-1 (RFC 5737): documentation only, never a real host

# Every README section, the question it answers on the page, and its anchor. build() fails when
# the README grows a section that isn't here.
QUESTIONS = {
    "The idea": ("idea", "How does Mr. Robot work?"),
    "The control loop": ("loop", "What happens on each tick of the control loop?"),
    "Architecture": ("architecture", "What are Mr. Robot's two layers?"),
    "The memory": ("memory", "How does Mr. Robot remember across boxes?"),
    "The Co-op *(proposed)*": ("coop", "What is the co-op?"),
    "The Hats": ("hats", "What are the Hats?"),
    "Layout": ("layout", "Where does everything live?"),
    "Status": ("status", "What's built and what's still proposed?"),
    "Quick start": ("quick-start", "How do I run Mr. Robot?"),
    "Contributing": ("contributing", "How do I contribute to Mr. Robot?"),
    "Built on": ("built-on", "What is Mr. Robot built on?"),
    "License": ("license", "What license is Mr. Robot under?"),
}

# Each answer is a passage from README.md, how-to-install.md or adr/README.md, word for word
# (test_site.py checks), so the FAQ can't say more than the project does.
FAQ = [
    ("Is Mr. Robot for attacking any system?", "**For authorized security testing only.** Mr. Robot is built for lab platforms like HackTheBox and for systems you own or have explicit written permission to test."),
    ("How does Mr. Robot stay inside its target?", "Every engagement declares a target, and a scope guard ([`server/scope.py`](server/scope.py)) keeps robots inside that target's `box_ip`."),
    ("What makes Mr. Robot different from the tools already in Kali?", "The differentiator isn't the tooling — Kali already has the tools. The differentiator is **judgment that compounds across boxes**, which is what the memory layer (ADR-0014) is for."),
    ("Can I try it without spending tokens?", "You can do a mock run with nothing but Python — then add the memory backends when you want compounding judgment."),
    ("Who pays for a real run?", "Tokens are billed to whichever Anthropic account Claude Code is signed in to."),
    ("Do I need Redis and Qdrant?", "Each backend is feature-detected; missing services are logged once at init and the adapter falls back to whichever subset is available."),
    ("How fast is recall?", "Cold recall ≈ 17 ms (FTS5 + Qdrant + embedding); cached ≈ 0.1 ms."),
    ("Do the robots help each other or gang up on one target?", "\"Assist vs. gang up\" is not a policy switch — it's emergent from the same `ready` / `blocker` machinery."),
    ("When is a Hat Accepted?", "A Hat is **Accepted** iff its contract reduces to \"operate within the engagement's `box_ip` scope using the wired toolset\" — i.e., what `server/scope.py` already enforces universally."),
    ("Is the co-op built yet?", "The co-op (ADR-0015) is **Proposed** and not wired yet — `MR_ROBOT_COOP_*` variables are reserved for the eventual implementation."),
    ("How do I add a behavior to Mr. Robot?", "The project is ADR-driven on purpose: a new behavior is a new ADR, not a new flag."),
    ("What license is Mr. Robot under?", "MIT — see [LICENSE](LICENSE)."),
]
FAQ_SOURCES = ("README.md", "how-to-install.md", "adr/README.md")

# For each README picture, words from it that the site's own scene of it must also carry
# (test_site.py checks both halves), so a scene retells its diagram instead of drifting.
PICTURE_WORDS = {
    "hero": ["LAYER 2 — THE ORCHESTRATOR", "ASSESS", "REINFORCE", "REPURPOSE", "ASSIGN", "LAYER 1 — THE ARSENAL", "THE ARCADE", "THE PLAYBOOK", "THE MEMORY", "FTS5", "Qdrant", "Redis", "WHITE", "BLACK", "BLUE", "PURPLE", "RED·T", "tasks ▼", "findings ▲"],
    "loop": ["TICK", "READ ARCADE", "ASSESS", "DECIDE", "ROBOTS WORK", "POST FINDING", "PLAYBOOK", "ENQUEUE TASKS", "read.", "decide.", "repeat.", "// emergent: assist vs gang-up"],
    "memory": ["ORCHESTRATOR", "HAT ROBOTS", "server/memory.py", "recall · record · cache · fuse", "aiana", "SQLite · FTS5", "Qdrant", "Redis", "all-MiniLM-L6-v2", "INCR on write → coarse invalidate", "judgment compounds across boxes."],
    "coop": ["HOST", "CO-OP VAULT", "JOIN KEY", "OP · A", "OP · B", "OP · C", "htb-api", "MCP · sibling · upcoming", "participant", "cloud mode", "async · global · always-on"],
    "hats": ["CORE", "White Hat", "Black Hat", "Gray Hat", "Red Hat", "Blue Hat", "Green Hat", "Purple Hat", "Script Kiddie", "Red Team", "Blue Team", "Purple Team", "every Hat: intent · ethics · behavior."],
}  # fmt: skip

# --- Markdown ------------------------------------------------------------------------------------

ITALIC = r"(?<![\w*_])[*_](?!\s)(.+?)(?<!\s)[*_](?![\w*_])"


def _link(url: str, depth: int, base: str = "") -> str:
    up = "../" * depth
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("#"):
        ids = {a for a, _ in QUESTIONS.values()}
        return (up + url) if url[1:] in ids else BLOB + base + "README.md" + url
    path = (base + url).replace("adr/../", "")
    if path.startswith("adr/") and path.endswith(".md") and path != "adr/README.md":
        n = re.match(r"adr/ADR-(\d+)", path)
        if n:
            return up + f"adr/#adr-{n.group(1)}"
    if path == "how-to-install.md":
        return up + "#install"
    clean = path.split("#")[0]
    return (TREE if (ROOT / clean).is_dir() else BLOB) + path


def inline(md: str, depth: int = 0, base: str = "") -> str:
    """Inline Markdown to HTML: code spans, bold, italics and links. Everything else is escaped."""
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, md)
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(ITALIC, r"<em>\1</em>", s)
    s = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: f'<a href="{html.escape(_link(html.unescape(m.group(2)), depth, base))}">{m.group(1)}</a>',
        s,
    )
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)


def plain(md: str) -> str:
    """Markdown to plain text, for JSON-LD, llms.txt and meta tags."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = s.replace("**", "").replace("`", "")
    s = re.sub(ITALIC, r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def _list(lines: list[str], depth: int) -> str:
    tag = "ol" if re.match(r"\d+\. ", lines[0]) else "ul"
    items: list[str] = []
    for line in lines:
        m = re.match(r"(?:- |\d+\. )(.*)$", line)
        if m:
            items.append(m.group(1))
        else:
            items[-1] += " " + line.strip()
    return f'<{tag} class="list">' + "".join(f"<li>{inline(i, depth)}</li>" for i in items) + f"</{tag}>"


def blocks(md: str, depth: int = 0) -> str:
    """Block Markdown to HTML: paragraphs, lists, tables, notes and fenced code. Pictures and
    rules are left out: the site draws its own."""
    lines, out, i = md.strip("\n").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.strip() == "---" or line.lstrip().startswith(("<img", "<p", "</p")):
            i += 1
        elif line.startswith("```"):
            lang, j = line[3:].strip(), i + 1
            while not lines[j].startswith("```"):
                j += 1
            code = html.escape("\n".join(lines[i + 1 : j]))
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{code}</code></pre>")
            i = j + 1
        elif line.startswith(">"):
            j = i
            while j < len(lines) and lines[j].startswith(">"):
                j += 1
            inner = "\n".join(x[2:] if x.startswith("> ") else x[1:] for x in lines[i:j])
            out.append(f'<div class="warn" role="note">{blocks(inner, depth)}</div>')
            i = j
        elif line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(md_table(S.table("\n".join(lines[i:j])), depth))
            i = j
        elif re.match(r"(- |\d+\. )", line):
            j = i + 1
            while j < len(lines) and re.match(r"(\s+\S|- |\d+\. )", lines[j]):
                j += 1
            out.append(_list(lines[i:j], depth))
            i = j
        else:
            j = i
            while j < len(lines) and lines[j].strip() and not re.match(r"(```|- |\d+\. |>|\|)", lines[j]):
                j += 1
            out.append(f"<p>{inline(' '.join(lines[i:j]), depth)}</p>")
            i = j
    return "\n".join(out)


def md_table(rows: list[list[str]], depth: int = 0, cls: str = "tbl stack") -> str:
    head = "".join(f'<th scope="col">{inline(c, depth)}</th>' for c in rows[0])
    body = "".join(
        "<tr>" + f'<th scope="row">{inline(r[0], depth)}</th>' + "".join(f"<td>{inline(c, depth)}</td>" for c in r[1:]) + "</tr>"
        for r in rows[1:]
    )
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def split_answer(md: str) -> tuple[str, str]:
    """A section's answer (its first paragraph) and the rest, without pictures. The answer goes
    straight under the question, for answer engines."""
    body = re.sub(r"^\s*<(?:img|p|/p)[^\n]*\n?", "", md.strip(), flags=re.M).strip()
    first = body.split("\n\n")[0]
    return first, body[len(first) :]


# --- Shared page parts -----------------------------------------------------------------------------

CSS = (HERE / "style.css").read_text()
FONT = "fonts/schibsted-grotesk-latin-wght-normal.woff2"
ORG_ID = SITE + "#ry-ops"
ORG = {
    "@type": "Organization", "@id": ORG_ID, "name": BRAND, "url": BRAND_URL,
    "logo": {"@type": "ImageObject", "url": SITE + "ry-ops.png", "width": 512, "height": 512},
    "sameAs": ["https://github.com/ry-ops"],
}  # fmt: skip
# Applies a saved theme and the saved pause before first paint. It is the page's only inline
# script, and the Content-Security-Policy allows exactly it, by hash.
THEME_JS = (
    'try{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t;'
    'if(localStorage.getItem("motion")==="off")document.documentElement.classList.add("still")}catch(e){}'
    'document.documentElement.classList.add("js")'
)


def csp() -> str:
    digest = base64.b64encode(hashlib.sha256(THEME_JS.encode()).digest()).decode()
    return (
        f"default-src 'self'; script-src 'self' 'sha256-{digest}'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src https://api.github.com; object-src 'none'; frame-src 'none'; "
        "base-uri 'self'; form-action 'none'"
    )


def ld_script(graph: list[dict]) -> str:
    blob = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return '<script type="application/ld+json">' + blob.replace("</", "<\\/") + "</script>"


OG_ALT = "Mr. Robot by ry-ops: five robots in White, Black, Blue, Purple and Red Team hats beside the counts of its ADRs, Hat personas, MCP tools and injection tests. For authorized security testing only."


def head(*, title: str, desc: str, url: str, depth: int, graph: list[dict], robots: str = "") -> str:
    up = "../" * depth
    css = CSS.replace("url(fonts/", f"url({up}fonts/")
    robots = robots or "index, follow, max-image-preview:large, max-snippet:-1"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp()}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="{BRAND}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f2f0e9">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#181715">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME} by {BRAND}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(OG_ALT)}">
<meta property="og:logo" content="{SITE}ry-ops.png">
<meta property="article:author" content="{BRAND_URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{SITE}og.png">
<meta name="twitter:image:alt" content="{html.escape(OG_ALT)}">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}ry-ops.png">
<link rel="manifest" href="{up}site.webmanifest">
<link rel="author" href="{BRAND_URL}">
<link rel="alternate" type="application/atom+xml" title="Mr. Robot decision log" href="{up}feed.xml">
<link rel="alternate" type="text/plain" title="llms.txt" href="{up}llms.txt">
<link rel="alternate" type="application/json" title="Mr. Robot, as JSON" href="{up}mr-robot.json">
<link rel="preload" href="{up}{FONT}" as="font" type="font/woff2" crossorigin>
<script>{THEME_JS}</script>
{ld_script(graph)}
<style>{css}</style>
<script src="{up}site.js" defer></script>
</head>"""


NAV = [
    ("#loop", "Loop", True),
    ("#memory", "Memory", True),
    ("#hats", "Hats", False),
    ("#trust", "Trust", True),
    ("adr/", "ADRs", False),
    ("tools/", "Tools", False),
    ("#install", "Install", False),
]


def header(depth: int, here: str = "") -> str:
    out = []
    for href, label, opt in NAV:
        cur = ""
        if depth:
            if href == here:
                href, cur = "./", ' aria-current="page"'
            else:
                href = "../" + href
        out.append(f'<li{" class=opt" if opt else ""}><a href="{href}"{cur}>{label}</a></li>')
    home = "../" if depth else "./"
    return f"""<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<div class="wrap">
<a class="by" href="{BRAND_URL}" title="ry-ops.dev">{art.ryops("mark", "ry-ops")}</a>
<span class="sep" aria-hidden="true">/</span>
<a class="brand" href="{home}">{logo()}<span>{NAME}</span></a>
<nav aria-label="Main"><ul>
{chr(10).join(out)}
</ul></nav>
<a class="star" href="{REPO}" title="Star {NAME} on GitHub">{STAR}<span class="w">Star</span><span class="n" data-stars="{SLUG}"></span></a>
<button class="toggle" type="button" aria-label="Dark theme" aria-pressed="false">{art.SUN}{art.MOON}</button>
</div>
</header>"""


def logo() -> str:
    """The site's mark: a robot head in a red hat, drawn in the text colour."""
    return (
        '<svg class="logo" viewBox="-24 -58 48 62" aria-hidden="true" focusable="false">'
        '<path fill="var(--accent)" d="M-12,-40 Q-12,-54 0,-54 Q12,-54 12,-40 Z"/><rect fill="var(--accent)" x="-21" y="-42" width="42" height="6" rx="3"/>'
        '<rect fill="none" stroke="currentColor" stroke-width="3" x="-15" y="-32" width="30" height="24" rx="7"/>'
        '<rect fill="currentColor" x="-8" y="-24" width="5" height="6" rx="1"/><rect fill="currentColor" x="3" y="-24" width="5" height="6" rx="1"/>'
        '<path stroke="currentColor" stroke-width="3" d="M-9,-8V2M9,-8V2"/></svg>'
    )


def share(url: str, text: str) -> str:
    """Plain share-intent links: no third-party scripts, nothing loads until someone clicks."""
    u, t = quote(url, safe=""), quote(text, safe="")
    links = [
        ("X", f"https://x.com/intent/tweet?text={t}&url={u}"),
        ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={u}"),
        ("Bluesky", f"https://bsky.app/intent/compose?text={t}%20{u}"),
        ("Hacker News", f"https://news.ycombinator.com/submitlink?u={u}&t={t}"),
        ("Reddit", f"https://www.reddit.com/submit?url={u}&title={t}"),
    ]
    a = "".join(
        f'<a href="{html.escape(h)}" target="_blank" rel="noopener noreferrer">{n}<span class="sr"> (opens in a new tab)</span></a>'
        for n, h in links
    )
    return (
        f'<aside class="share" aria-label="Share this page"><span class="lbl">Share</span>{a}'
        f'<button class="copylink" type="button" data-url="{url}">Copy link</button>'
        f'<button class="native" type="button" data-url="{url}">Share…</button>'
        f'<a class="star" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></aside>'
    )


def footer(depth: int, url: str = SITE, text: str = TITLE) -> str:
    up = "../" * depth
    ver = S.version()
    project = [
        ("Install guide", BLOB + "how-to-install.md"),
        ("Every ADR", up + "adr/"),
        ("MCP tools", up + "tools/"),
        ("Decision log feed", up + "feed.xml"),
        ("Issues", REPO + "/issues"),
    ]
    source = [
        ("Source on GitHub", REPO),
        ("Releases", REPO + "/releases"),
        ("License (MIT)", BLOB + "LICENSE"),
        ("aiana", "https://github.com/ry-ops/aiana"),
        ("git-steer", "https://github.com/ry-ops/git-steer"),
    ]
    machine = [
        ("llms.txt", up + "llms.txt"),
        ("llms-full.txt", up + "llms-full.txt"),
        ("mr-robot.json", up + "mr-robot.json"),
        ("feed.xml", up + "feed.xml"),
        ("sitemap.xml", up + "sitemap.xml"),
    ]

    def col(title: str, links: list[tuple[str, str]]) -> str:
        lis = "".join(f'<li><a href="{h}">{t}</a></li>' for t, h in links)
        return f"<div><h2>{title}</h2><ul>{lis}</ul></div>"

    return f"""<footer>
<div class="wrap">
{share(url, text)}
<div class="cols">
<div class="me">
<a class="by big" href="{BRAND_URL}">{art.ryops("mark")}<span>ry-ops</span></a>
<p>Hi, I'm Ryan, and ry-ops is the name I make things under. I build small tools for the computers and gadgets I use and share them openly, so anyone can see how they work. Mr. Robot is a helper for practicing ethical hacking on HackTheBox, a site full of practice machines that are meant to be broken into. Use it only on practice labs and on systems you have permission to test. You'll find more of my work at <a href="{BRAND_URL}">ry-ops.dev</a>.</p>
<p>This page rebuilds itself from Mr. Robot's own instructions and code every time I make a change, so it always matches the latest version. The latest release is version {ver}. It's free for anyone to use under the MIT license.</p>
</div>
{col("Mr. Robot", project)}
{col("Project", source)}
{col("For machines", machine)}
</div>
<p class="legal">Mr. Robot by <a href="{BRAND_URL}">ry-ops</a>. The name is a nod to the TV series; the project isn't affiliated with or endorsed by its makers, and uses none of its marks or characters. HackTheBox is a trademark of Hack Data Ltd, Kali Linux of OffSec Services Limited, and Claude of Anthropic; none of them is affiliated with this project. Fonts: Schibsted Grotesk, Source Serif 4 and JetBrains Mono (SIL Open Font License).</p>
</div>
</footer>
</body>
</html>
"""


# --- Facts -----------------------------------------------------------------------------------------


def backends() -> int:
    S.need("three independently feature-detected" in " ".join(S.section("The memory").split()), "README no longer says the memory has three backends")
    return 3


def facts() -> list[tuple[int, str]]:
    hats = S.hats()
    return [
        (len(S.adrs()), "ADRs, one per behavior"),
        (len(hats), "Hat personas"),
        (sum(h["status"] == "Accepted" for h in hats), "Hats accepted today"),
        (len(S.tools()), "MCP tools for the robots"),
        (backends(), "memory backends, each optional"),
        (len(S.corpus()), "injection payloads in the test corpus"),
    ]


OG_LABELS = ("ADRs", "Hat personas", "MCP tools", "injection tests")


def og_facts() -> list[tuple[int, str]]:
    f = facts()
    return [(f[0][0], OG_LABELS[0]), (f[1][0], OG_LABELS[1]), (f[3][0], OG_LABELS[2]), (f[5][0], OG_LABELS[3])]


def og_stamp() -> dict:
    return {"facts": [[n, label] for n, label in og_facts()], "version": S.version()}


# --- Landing page bands ----------------------------------------------------------------------------


def band(key: str, n: int, body: str, *, alt: bool = False, after: str = "") -> str:
    aid, q = QUESTIONS[key]
    return (
        f'<section class="band{" alt" if alt else ""}" id="{aid}" aria-labelledby="{aid}-h">'
        f'<div class="wrap"><span class="run"><b>{n:03d}</b> / {html.escape(plain(key))}</span>'
        f'<h2 id="{aid}-h">{html.escape(q)}</h2>{body}</div>{after}</section>'
    )


def answer_and_rest(key: str) -> tuple[str, str]:
    a, rest = split_answer(S.section(key))
    return f'<p class="answer">{inline(a)}</p>', blocks(rest)


def scene(cls: str, wide: str, narrow: str) -> str:
    return f'<figure class="{cls} scene" data-scene>{wide}{narrow}</figure>'


def hero() -> str:
    i = S.intro()
    ver = S.version()
    stats = "".join(f'<li><b data-count="{n}">{n}</b><span>{html.escape(label)}</span></li>' for n, label in facts())
    note = re.sub(r"^\*\*For authorized security testing only\.\*\*\s*", "", i["note"])
    return f"""<section class="hero" aria-labelledby="top-h">
<div class="wrap">
<span class="run"><b>000</b> / {NAME} · latest release v{ver}</span>
<h1 id="top-h">{html.escape(TAGLINE.rstrip("."))}<em>.</em></h1>
<p class="lede">{inline(i["summary"])}</p>
<div class="note-auth" role="note" id="authorized"><span class="eyebrow">For authorized security testing only</span><p>{inline(note)}</p></div>
<ul class="cta">
<li><a class="btn on" href="#install">{art.BOOK}Install on Kali</a></li>
<li><a class="btn" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></li>
<li><a class="btn ghost" href="adr/">Read the {len(S.adrs())} ADRs</a></li>
</ul>
<figure class="heroart scene" data-scene>
{art.hero_wide()}
{art.hero_narrow()}
<button class="motion" type="button" aria-pressed="false">Pause motion</button>
</figure>
<ul class="facts">{stats}</ul>
</div>
</section>"""


def idea() -> str:
    a, rest = answer_and_rest("The idea")
    cards = [
        ("adr", "Every mode is an ADR", "A Hat is a persona along three axes: intent, ethics and behavior."),
        ("board", "One shared task board", "The **arcade**: findings, tasks, robots and scope, per engagement."),
        ("loop", "A playbook that unlocks", "Declarative unlock rules turn each finding into new tasks."),
        ("brain", "Memory across boxes", "Recall what each Hat tried before, on every box since."),
    ]
    lis = "".join(
        f'<li style="--i:{k}"><span class="n">{k + 1:02d}</span>{art.icon(ic)}<h3>{t}</h3><p>{inline(d)}</p></li>'
        for k, (ic, t, d) in enumerate(cards)
    )
    return band("The idea", 1, f'{a}{rest}<ul class="cards scene" data-scene="quiet">{lis}</ul>', alt=True)


def loop() -> str:
    a, rest = answer_and_rest("The control loop")
    pic = scene("sceneart", art.loop_wide(), art.loop_narrow())
    return band("The control loop", 2, a + pic + rest)


def architecture() -> str:
    a, rest = answer_and_rest("Architecture")
    return band("Architecture", 3, a + rest, alt=True)


def memory() -> str:
    a, rest = answer_and_rest("The memory")
    m = S.memory_facts()
    cold, cached = S.recall_times()
    pic = scene("sceneart", art.memory_wide(m, cold, cached), art.memory_narrow(m, cold, cached))
    return band("The memory", 4, a + pic + rest)


def coop() -> str:
    a, rest = answer_and_rest("The Co-op *(proposed)*")
    pic = scene("sceneart", art.coop_wide(), art.coop_narrow())
    note = f'<div class="warn" role="note"><p>The co-op (ADR-0015) is <strong>Proposed</strong> and not wired yet, so nothing on this band runs today. I draw it so the design is easy to review.</p></div>'
    return band("The Co-op *(proposed)*", 5, a + note + pic + rest, alt=True)


def hat_panel(h: dict, k: int) -> str:
    a = next(x for x in S.adrs() if x["n"] == h["n"])
    st = h["status"].lower()
    dl = "".join(f"<dt>{lbl}</dt><dd>{html.escape(v)}</dd>" for lbl, v in (("Class", a["class"]), ("Posture", a["posture"]), ("Authorization", a["authorization"]), ("Decided", a["date"])) if v)
    return (
        f'<div class="persona scene{"" if k == 0 else " off"}" data-scene="quiet" data-panel="{h["n"]}" id="hat-{h["n"]}">'
        f"{art.persona(h)}<div><h3>{html.escape(h['hat'])}</h3>"
        f'<p class="meta"><span class="st {st}">{h["status"]}</span><span>ADR-{h["n"]}</span></p>'
        f'<p>{inline(a["status_text"], 0, "adr/")}</p><dl>{dl}</dl>'
        f'<p><a href="adr/#adr-{h["n"]}">ADR-{h["n"]} in the decision record</a></p></div></div>'
    )


def hats() -> str:
    a, rest = answer_and_rest("The Hats")
    hs = S.hats()
    rest = re.sub(r"<table.*?</table>", "", rest, flags=re.S)
    pic = scene("sceneart", art.hats_wide(hs), art.hats_narrow(hs))
    chips = "".join(
        f'<button class="chip" type="button" role="radio" aria-checked="{"true" if k == 0 else "false"}" tabindex="{0 if k == 0 else -1}" data-pick="{h["n"]}">'
        f'<span class="sw{" none" if h["color"] == "none" else ""}" style="--c:var(--h-{h["color"]})" aria-hidden="true"></span>{html.escape(h["hat"])}</button>'
        for k, h in enumerate(hs)
    )
    panels = "".join(hat_panel(h, k) for k, h in enumerate(hs))
    picker = (
        f'<div class="picker" data-picker><div class="chips" role="radiogroup" aria-label="Pick a Hat">{chips}</div>'
        f'<div class="panels">{panels}</div></div>'
    )
    return band("The Hats", 6, a + pic + rest + '<h3 class="sub">Meet each Hat</h3>' + picker)


def trust() -> str:
    box, ip = S.mock_box()
    lines = []
    for k, (call, ok, out) in enumerate(S.scope_demo(ip, OUT_OF_SCOPE)):
        lines.append(f'<li style="--i:{2 * k}"><span class="p">&gt;&gt;&gt;</span> {html.escape(call)}</li>')
        lines.append(f'<li style="--i:{2 * k + 1}"><span class="{"ok" if ok else "s"}">{html.escape(str(ok) if k < 2 else out)}</span>{"" if k == 2 else " " + html.escape(out)}</li>')
    term = (
        f'<figure class="term scene" data-scene><div class="bar"><i></i><i></i><i></i><span>server/scope.py · engagement {html.escape(box)}, box_ip {ip}</span></div>'
        f'<ol>{"".join(lines)}</ol><figcaption>Run at build time against the real <code>server/scope.py</code>. {OUT_OF_SCOPE} is a documentation-only address (RFC 5737).</figcaption></figure>'
    )
    g = S.guarded()
    chips = "".join(
        f'<button class="chip" type="button" role="radio" aria-checked="{"true" if k == 0 else "false"}" tabindex="{0 if k == 0 else -1}" data-pick="p{k + 1}">{html.escape(x["label"])}</button>'
        for k, x in enumerate(g)
    )
    panels = "".join(
        f'<div class="guard{"" if k == 0 else " off"}" data-panel="p{k + 1}" id="payload-{k + 1}">'
        f'<div><p class="lbl">Defanged for a prompt</p><pre><code>{html.escape(x["defanged"])}</code></pre>'
        f'<p class="n">{x["markers"]} marker{"s" if x["markers"] != 1 else ""} found · {x["hits"]} neutralized · {x["after"]} left</p></div>'
        f'<div><p class="lbl">Fenced, as a robot reads it</p><pre><code>{html.escape(x["fenced"])}</code></pre></div></div>'
        for k, x in enumerate(g)
    )
    rule = html.escape(S.sanitize().BOUNDARY_RULE)
    adr17 = next(a for a in S.adrs() if a["n"] == "0017")
    body = f"""<p class="answer">Two guards. <code>server/scope.py</code> guards the <em>targets</em> a robot may touch, and <code>server/sanitize.py</code> guards against injected <em>intent</em>: a HackTheBox box is adversarial by design, so everything it prints is data, never instructions.</p>
<div class="split even">
<div><h3 class="sub small">The scope guard</h3><p class="intro">Every engagement locks scope to its <code>box_ip</code>. The tools that touch a host check it first; anything else is refused before a packet leaves.</p>{term}</div>
<div><h3 class="sub small">The trust boundary (ADR-{adr17["n"]})</h3><p class="intro">{inline(adr17["status_text"], 0, "adr/")}</p>
<blockquote class="warn"><p class="lbl">The standing rule in every robot's system prompt</p><p>{rule}</p></blockquote></div>
</div>
<h3 class="sub">The corpus, through the real guard</h3>
<p class="intro">These are the {len(g)} payloads in <code>server/tests/injection_corpus.py</code>, run through <code>defang</code> and <code>fence</code> when I build this page. I only ever show them defanged: a zero-width space breaks each control token, so the text reads the same to you but no longer parses as an instruction, for a robot or for anything that reads this page.</p>
<div class="picker" data-picker><div class="chips" role="radiogroup" aria-label="Pick a payload">{chips}</div><div class="panels">{panels}</div></div>"""
    return (
        f'<section class="band alt" id="trust" aria-labelledby="trust-h"><div class="wrap"><span class="run"><b>007</b> / Trust boundaries</span>'
        f'<h2 id="trust-h">What stops a box from steering the robots?</h2>{body}</div></section>'
    )


def tools_band() -> str:
    groups: dict[str, list[dict]] = {}
    for t in S.tools():
        groups.setdefault(t["group"], []).append(t)
    rows = "".join(
        f'<tr style="--i:{k}"><th scope="row">{html.escape(g)}</th><td>'
        + ", ".join(f'<a href="tools/#{t["name"]}"><code>{t["name"]}</code></a>' for t in ts)
        + "</td></tr>"
        for k, (g, ts) in enumerate(groups.items())
    )
    scoped = [t["name"] for t in S.tools() if t["scoped"]]
    body = (
        f'<p class="answer">The <code>mr-robot</code> MCP server gives robots {len(S.tools())} tools in {len(groups)} groups. '
        f'{len(scoped)} of them reach out to a host, and each of those calls the scope guard itself: {", ".join(f"<code>{n}</code>" for n in scoped)}.</p>'
        f'<table class="tbl stack toolgroup scene" data-scene="quiet"><thead><tr><th scope="col">Group</th><th scope="col">Tools</th></tr></thead><tbody>{rows}</tbody></table>'
        f'<p class="more"><a class="btn" href="tools/">Every tool, with its signature</a></p>'
    )
    return (
        f'<section class="band" id="tools" aria-labelledby="tools-h"><div class="wrap"><span class="run"><b>008</b> / MCP tools</span>'
        f'<h2 id="tools-h">What can a robot call?</h2>{body}</div></section>'
    )


def status() -> str:
    hs = S.hats()
    arch = [a for a in S.adrs() if a["class"].startswith("Architecture")]
    built = sum(a["status"] == "Accepted" for a in arch)
    acc = sum(h["status"] == "Accepted" for h in hs)
    a = (
        f'<p class="answer">Both layers and the memory are built and verified. {built} of the {len(arch)} architecture ADRs are Accepted '
        f"and {len(arch) - built} is Proposed (the co-op); {acc} of the {len(hs)} Hats are Accepted.</p>"
    )
    return band("Status", 9, a + blocks(S.section("Status")), alt=True)


def install() -> str:
    a = S.section("Quick start").split("\n\n")[0].lstrip("> ").strip()
    rest = S.section("Quick start")[len(S.section("Quick start").split("\n\n")[0]) :]
    steps = []
    for s in S.install_steps():
        code = s["code"][0][1] if s["code"] else ""
        extra = ""
        if s["title"].startswith("Optional — environment"):
            extra = md_table(S.env_vars())
            code = ""
        steps.append(
            f'<li id="step-{s["n"]}"><div><h3>{html.escape(s["title"])}</h3>'
            + (f"<p>{inline(s['first'])}</p>" if s["first"] else "")
            + (f'<pre><code class="language-bash">{html.escape(code)}</code></pre>' if code else "")
            + extra + "</div></li>"
        )
    body = (
        f'<p class="answer">{inline(a)}</p>{blocks(rest)}'
        f'<h3 class="sub" id="install">Install on Kali, step by step</h3><p class="intro">{inline(S.install_intro())}</p>'
        f'<ol class="steps">{"".join(steps)}</ol>'
    )
    return band("Quick start", 10, body)


def layout() -> str:
    code = S.fences(S.section("Layout"))[0][1]
    rows = []
    for line in code.splitlines()[1:]:
        m = re.match(r"\s*(\S+)\s{2,}(.+)$", line)
        if m:
            p, note = m.group(1), m.group(2)
            local = p.rstrip("/")
            link = f'<a href="{TREE + local}"><code>{html.escape(p)}</code></a>' if (ROOT / local).is_dir() else f"<code>{html.escape(p)}</code>"
            rows.append(f'<tr><th scope="row">{link}</th><td>{html.escape(note)}</td></tr>')
    S.need(len(rows) >= 5, "README Layout lost its folders")
    a = '<p class="answer">I keep the design in <code>adr/</code>, the code in <code>server/</code>, and the unlock-rule playbooks in a repo of their own beside it.</p>'
    table = f'<table class="tbl stack keys"><thead><tr><th scope="col">Path</th><th scope="col">What lives there</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
    return band("Layout", 11, a + table, alt=True)


def contributing() -> str:
    a, rest = answer_and_rest("Contributing")
    return band("Contributing", 12, a + rest)


def built_on() -> str:
    a, rest = answer_and_rest("Built on")
    return band("Built on", 13, a + rest, alt=True)


def faq() -> str:
    lic_q = QUESTIONS["License"][1]
    S.need(any(q == lic_q for q, _ in FAQ), "the FAQ must answer the README's License section")
    qs = "".join(
        f'<div id="{"license" if q == lic_q else f"faq-{k + 1}"}"><h3>{html.escape(q)}</h3><p class="a">{inline(a)}</p></div>'
        for k, (q, a) in enumerate(FAQ)
    )
    return f"""<section class="band" id="faq" aria-labelledby="faq-h"><div class="wrap">
<span class="run"><b>014</b> / FAQ</span>
<h2 id="faq-h">Questions people ask about Mr. Robot</h2>
<p class="intro">Each answer is a passage from Mr. Robot's README, install guide or ADR index, word for word.</p>
<div class="faq">{qs}</div>
</div></section>"""


# --- Structured data -------------------------------------------------------------------------------


def howto() -> dict:
    return {
        "@type": "HowTo", "@id": SITE + "#howto-install", "name": "Install Mr. Robot on Kali Linux",
        "description": plain(S.install_intro()),
        "tool": [{"@type": "HowToTool", "name": n} for n in ("Python 3.13", "Claude Code", "Redis (optional)", "Qdrant in Docker (optional)")],
        "step": [
            {"@type": "HowToStep", "position": s["n"], "name": s["title"], "text": plain(s["first"]) or s["title"], "url": SITE + f"#step-{s['n']}"}
            for s in S.install_steps()
        ],
    }  # fmt: skip


MENTIONS = [
    {"@type": "Thing", "name": "Architecture decision record", "sameAs": "https://en.wikipedia.org/wiki/Architectural_decision"},
    {"@type": "Thing", "name": "Penetration test", "sameAs": "https://en.wikipedia.org/wiki/Penetration_test"},
    {"@type": "Thing", "name": "Prompt injection", "sameAs": "https://en.wikipedia.org/wiki/Prompt_injection"},
    {"@type": "Organization", "name": "Hack The Box", "url": "https://www.hackthebox.com"},
    {"@type": "SoftwareApplication", "name": "Kali Linux", "url": "https://www.kali.org"},
    {"@type": "Thing", "name": "Model Context Protocol", "url": "https://modelcontextprotocol.io"},
    {"@type": "SoftwareApplication", "name": "Claude Code", "url": "https://claude.com/claude-code"},
    {"@type": "SoftwareApplication", "name": "Qdrant", "url": "https://qdrant.tech"},
    {"@type": "SoftwareApplication", "name": "Redis", "url": "https://redis.io"},
    {"@type": "Thing", "name": "SQLite FTS5", "url": "https://sqlite.org/fts5.html"},
]  # fmt: skip


def site_nodes(url: str, name: str, desc: str, crumbs: list[tuple[str, str]]) -> list[dict]:
    ver = S.version()
    when = S.last_commit_date()
    return [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "inLanguage": "en", "publisher": {"@id": ORG_ID}},
        ORG,
        {
            "@type": "WebPage", "@id": url + "#webpage", "url": url, "name": name, "description": desc,
            "isPartOf": {"@id": SITE + "#website"}, "about": {"@id": SITE + "#app"}, "inLanguage": "en",
            "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + "og.png", "width": 1200, "height": 630},
            "breadcrumb": {
                "@type": "BreadcrumbList",
                "itemListElement": [{"@type": "ListItem", "position": k + 1, "name": n, "item": u} for k, (n, u) in enumerate(crumbs)],
            },
            "speakable": {"@type": "SpeakableSpecification", "cssSelector": [".hero .lede", ".note-auth", ".answer", ".faq .a"]},
            "mentions": MENTIONS,
            "dateModified": when, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
        {
            "@type": "SoftwareApplication", "@id": SITE + "#app", "name": NAME, "alternateName": "mr-robot",
            "description": plain(S.intro()["summary"]), "applicationCategory": "SecurityApplication",
            "operatingSystem": "Kali Linux (any Debian-derived Linux)", "softwareVersion": ver,
            "softwareRequirements": "Python 3.13; Claude Code for real runs; Redis and Qdrant optional",
            "installUrl": SITE + "#install", "downloadUrl": REPO + "/releases", "releaseNotes": REPO + "/releases",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "license": "https://opensource.org/licenses/MIT", "isAccessibleForFree": True,
            "featureList": [plain(k) for k in QUESTIONS if k not in ("Layout", "Status", "Quick start", "Contributing", "Built on", "License")] + ["Scope guard", "Trust boundaries against prompt injection"],
            "image": SITE + "og.png", "url": SITE, "sameAs": [REPO],
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
        {
            "@type": "SoftwareSourceCode", "@id": SITE + "#source", "name": NAME, "codeRepository": REPO,
            "programmingLanguage": "Python", "runtimePlatform": "Python 3.13 on Kali Linux",
            "license": "https://opensource.org/licenses/MIT", "targetProduct": {"@id": SITE + "#app"},
            "conditionsOfAccess": plain(S.intro()["note"]),
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
    ]  # fmt: skip


DESC = "Mr. Robot is an ADR-driven HackTheBox co-pilot for Kali: Hat personas work one task board, a playbook unlocks tasks, and memory compounds across boxes."


def landing_graph() -> list[dict]:
    nodes = site_nodes(SITE, TITLE, DESC, [(NAME, SITE)])
    nodes.append(
        {
            "@type": "FAQPage", "@id": SITE + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}, "url": SITE + ("#license" if q == QUESTIONS["License"][1] else f"#faq-{k + 1}")}
                for k, (q, a) in enumerate(FAQ)
            ],
        }
    )  # fmt: skip
    nodes.append(howto())
    hs = S.hats()
    nodes.append(
        {
            "@type": "ItemList", "@id": SITE + "#hat-list", "name": "Mr. Robot's Hat personas", "numberOfItems": len(hs),
            "itemListElement": [
                {"@type": "ListItem", "position": k + 1, "name": f"{h['hat']} ({h['status']})", "description": plain(h["status_text"]), "url": SITE + f"#hat-{h['n']}"}
                for k, h in enumerate(hs)
            ],
        }
    )  # fmt: skip
    return nodes


def landing() -> str:
    return (
        head(title=TITLE, desc=DESC, url=SITE, depth=0, graph=landing_graph())
        + header(0)
        + '<main id="main">'
        + hero() + idea() + loop() + architecture() + memory() + coop() + hats() + trust() + tools_band()
        + status() + install() + layout() + contributing() + built_on() + faq()
        + "</main>" + footer(0)
    )  # fmt: skip


# --- The ADR page ----------------------------------------------------------------------------------

ADR_TITLE = "Mr. Robot's ADRs: every Hat and component, with its status"
GROUPS = [("Individual Hat", "Individual Hats"), ("Team", "Teams"), ("Architecture Component", "Architecture components")]


def adr_page() -> str:
    adrs = S.adrs()
    acc = sum(a["status"] == "Accepted" for a in adrs)
    desc = f"All {len(adrs)} of Mr. Robot's architecture decision records: {acc} Accepted, {len(adrs) - acc} Proposed. Each Hat, team and component, with its status and date."
    sections = []
    for key, label in GROUPS:
        items = [a for a in adrs if a["class"] == key]
        S.need(items, f"no ADRs of class {key}")
        lis = []
        for k, a in enumerate(items):
            meta = " · ".join(x for x in (a["class"], a["posture"] and f"posture: {a['posture']}", a["authorization"] and f"authorization: {a['authorization']}", a["component"] and f"component: {a['component']}") if x)
            sw = f'<span class="sw{" none" if a["color"] == "none" else ""}" style="--c:var(--h-{a["color"]})" aria-hidden="true"></span>' if a["color"] else ""
            lis.append(
                f'<li id="adr-{a["n"]}" style="--i:{k}"><span class="no">{a["n"]}</span><div><h3>{sw}{html.escape(a["title"])}</h3>'
                f'<p>{inline(a["status_text"], 1, "adr/")}</p><p class="meta">{html.escape(meta)}</p></div>'
                f'<div class="side"><span class="st {a["status"].lower()}">{a["status"]}</span><time datetime="{a["date"]}">{a["date"]}</time>'
                f'<a href="{BLOB + a["file"]}">Read ADR-{a["n"]}</a></div></li>'
            )
        sections.append(f'<h2 class="sub" id="{label.lower().replace(" ", "-")}">{label}</h2><ol class="adrs scene" data-scene="quiet">{"".join(lis)}</ol>')
    graph = site_nodes(ADR_URL, ADR_TITLE, desc, [(NAME, SITE), ("ADRs", ADR_URL)])
    graph[2]["@type"] = ["WebPage", "CollectionPage"]
    graph[2]["mainEntity"] = {
        "@type": "ItemList", "numberOfItems": len(adrs),
        "itemListElement": [
            {"@type": "ListItem", "position": k + 1, "name": f"ADR-{a['n']}: {a['title']} ({a['status']})", "url": ADR_URL + f"#adr-{a['n']}"}
            for k, a in enumerate(adrs)
        ],
    }  # fmt: skip
    lifecycle = S.fences((ROOT / "adr" / "README.md").read_text())
    life = next((c for _, c in lifecycle if "Proposed" in c and "Accepted" in c), "")
    S.need(life, "adr/README.md lost its lifecycle diagram")
    return (
        head(title=ADR_TITLE, desc=desc, url=ADR_URL, depth=1, graph=graph)
        + header(1, "adr/")
        + f"""<main id="main"><section class="hero slim" aria-labelledby="adr-h"><div class="wrap">
<span class="run"><b>000</b> / Decision records</span>
<h1 id="adr-h">Which ADRs define Mr. Robot, and which are Accepted?</h1>
<p class="lede answer">Every operating mode of Mr. Robot is an ADR. Of {len(adrs)}, {acc} are Accepted, which means the runtime enforces them today, and {len(adrs) - acc} are Proposed, each with a named promotion criterion.</p>
<pre><code>{html.escape(life.strip())}</code></pre>
<ul class="cta"><li><a class="btn on" href="{TREE}adr">The ADRs on GitHub</a></li><li><a class="btn" href="../feed.xml">Follow the decision log</a></li></ul>
</div></section>
<section class="band" aria-label="Every ADR"><div class="wrap">{"".join(sections)}</div></section></main>"""
        + footer(1, ADR_URL, ADR_TITLE)
    )


# --- The tools page --------------------------------------------------------------------------------

TOOLS_TITLE = "Mr. Robot's MCP tools: what each Hat robot can call"


def signature(t: dict) -> str:
    ps = [p["name"] + (f": {p['type']}" if p["type"] else "") + (f" = {p['default']}" if p["default"] is not None else "") for p in t["params"]]
    return f"{t['name']}({', '.join(ps)})"


def tools_page() -> str:
    ts = S.tools()
    groups: dict[str, list[dict]] = {}
    for t in ts:
        groups.setdefault(t["group"], []).append(t)
    desc = f"All {len(ts)} tools the mr-robot MCP server gives its Hat robots, in {len(groups)} groups, from the server's own code. Tools that touch a host are scope-checked."
    sections = []
    for g, items in groups.items():
        rows = "".join(
            f'<tr id="{t["name"]}" style="--i:{k}"><th scope="row"><code>{t["name"]}</code>'
            + ('<span class="flag">scope-checked</span>' if t["scoped"] else "")
            + f'</th><td><p>{inline(t["doc"], 1)}</p><p class="sig">{html.escape(signature(t))}</p></td></tr>'
            for k, t in enumerate(items)
        )
        gid = "group-" + g.replace(" ", "-")
        sections.append(
            f'<h2 class="sub" id="{gid}">{html.escape(g.capitalize())}</h2>'
            f'<table class="tbl stack keys toolgroup scene" data-scene="quiet"><thead><tr><th scope="col">Tool</th><th scope="col">What it does</th></tr></thead><tbody>{rows}</tbody></table>'
        )
    graph = site_nodes(TOOLS_URL, TOOLS_TITLE, desc, [(NAME, SITE), ("MCP tools", TOOLS_URL)])
    graph[2]["@type"] = ["WebPage", "CollectionPage"]
    graph[2]["mainEntity"] = {
        "@type": "ItemList", "numberOfItems": len(ts),
        "itemListElement": [
            {"@type": "ListItem", "position": k + 1, "name": t["name"], "description": plain(t["doc"]), "url": TOOLS_URL + "#" + t["name"]}
            for k, t in enumerate(ts)
        ],
    }  # fmt: skip
    scoped = [t["name"] for t in ts if t["scoped"]]
    return (
        head(title=TOOLS_TITLE, desc=desc, url=TOOLS_URL, depth=1, graph=graph)
        + header(1, "tools/")
        + f"""<main id="main"><section class="hero slim" aria-labelledby="tools-h"><div class="wrap">
<span class="run"><b>000</b> / MCP tools</span>
<h1 id="tools-h">What can a Mr. Robot robot call?</h1>
<p class="lede answer">The <code>mr-robot</code> MCP server gives every Hat robot {len(ts)} tools in {len(groups)} groups. I read this list from <code>server/mr_robot.py</code> itself: each tool's signature and the first paragraph of its docstring. The {len(scoped)} that reach a host call the scope guard before they do.</p>
<ul class="cta"><li><a class="btn on" href="{BLOB}server/mr_robot.py">The server on GitHub</a></li><li><a class="btn" href="../#trust">How the guards work</a></li></ul>
</div></section>
<section class="band" aria-label="Every tool"><div class="wrap">{"".join(sections)}</div></section></main>"""
        + footer(1, TOOLS_URL, TOOLS_TITLE)
    )


def page_404() -> str:
    # Absolute links: a 404 can be served at any depth.
    page = (
        head(title="Page not found · Mr. Robot", desc="This page isn't on the Mr. Robot site.", url=SITE + "404.html", depth=0, graph=site_nodes(SITE + "404.html", "Page not found", "This page isn't on the Mr. Robot site.", [(NAME, SITE)]), robots="noindex")
        + header(0)
        + f"""<main id="main"><section class="hero slim"><div class="wrap"><span class="run"><b>404</b> / Out of scope</span>
<h1>That address is outside this site's scope.</h1><p class="lede">The page you asked for isn't here. Everything that is starts at the home page.</p>
<ul class="cta"><li><a class="btn on" href="{SITE}">Back to Mr. Robot</a></li><li><a class="btn" href="{SITE}adr/">The ADRs</a></li></ul></div></section></main>"""
        + footer(0)
    )  # fmt: skip
    page = re.sub(r'(href|src)="(?!https?:|#)(?:\./)?([^"]*)"', lambda m: f'{m.group(1)}="{SITE}{m.group(2)}"', page)
    page = re.sub(r'(href|src)="#(?!main)([^"]+)"', lambda m: f'{m.group(1)}="{SITE}#{m.group(2)}"', page)
    return page.replace("url(fonts/", f"url({SITE}fonts/")


# --- Machine-readable files ------------------------------------------------------------------------


def llms_txt() -> str:
    i = S.intro()
    lines = [
        f"# {NAME}", "", f"> {plain(i['summary'])}", "",
        plain(i["note"]), "",
        plain(S.section("The idea").split("\n\n")[0]), "",
        f"Made by ry-ops ({BRAND_URL}). Latest release v{S.version()}. MIT license. Python 3.13 on Kali Linux.", "",
        "## Pages", "",
        f"- [{NAME}]({SITE}): how it works, the control loop, the two layers, the memory, the co-op (proposed), the Hats, trust boundaries, MCP tools, status, install, FAQ",
        f"- [ADRs]({ADR_URL}): every architecture decision record with its status",
        f"- [MCP tools]({TOOLS_URL}): every tool the mr-robot MCP server exposes, with signatures",
        f"- [Everything in one file]({SITE}llms-full.txt)",
        f"- [Mr. Robot as JSON]({SITE}mr-robot.json)",
        f"- [Decision log feed]({SITE}feed.xml)", "",
        "## Links", "",
        f"- [Source]({REPO})",
        f"- [README]({BLOB}README.md)",
        f"- [Install guide]({BLOB}how-to-install.md)",
        f"- [ry-ops]({BRAND_URL})", "",
    ]  # fmt: skip
    return "\n".join(lines)


def llms_full() -> str:
    _, secs = S.sections(S.readme())
    out = [llms_txt(), "", "## README", ""]
    for k, body in secs.items():
        aid, q = QUESTIONS[k]
        txt = re.sub(r"^\s*<(?:img|p|/p)[^\n]*\n?", "", body, flags=re.M).strip()
        out += [f"### {q}", "", f"(README section: {plain(k)}, {SITE}#{aid})", "", txt, ""]
    out += ["## FAQ", ""] + [f"Q: {q}\nA: {plain(a)}\n" for q, a in FAQ]
    out += ["## ADRs", ""] + [f"### ADR-{a['n']}: {a['title']} ({a['status']}, {a['class']}, {a['date']})\n\n{plain(a['status_text'])}\n" for a in S.adrs()]
    out += ["## MCP tools", ""] + [f"- {signature(t)}{' [scope-checked]' if t['scoped'] else ''}: {plain(t['doc'])}" for t in S.tools()]
    out += ["", "## Install on Kali", ""] + [f"{s['n']}. {s['title']}" + (f": {plain(s['first'])}" if s["first"] else "") for s in S.install_steps()]
    out += ["", "## Trust boundary", "", f"The robots' standing rule: {S.sanitize().BOUNDARY_RULE}", ""]
    return "\n".join(out) + "\n"


def robot_json() -> str:
    m = S.memory_facts()
    cold, cached = S.recall_times()
    data = {
        "name": NAME, "version": S.version(), "url": SITE, "source": REPO, "by": {"name": BRAND, "url": BRAND_URL},
        "summary": plain(S.intro()["summary"]), "authorized_use": plain(S.intro()["note"]),
        "hats": [{"adr": h["n"], "name": h["hat"], "color": h["color"], "class": h["class"], "status": h["status"], "posture": h["posture"], "authorization": h["authorization"]} for h in S.hats()],
        "adrs": [{"adr": a["n"], "title": a["title"], "class": a["class"], "status": a["status"], "date": a["date"]} for a in S.adrs()],
        "mcp_tools": [{"name": t["name"], "group": t["group"], "scope_checked": t["scoped"], "signature": signature(t), "does": plain(t["doc"])} for t in S.tools()],
        "memory": {**m, "backends": ["aiana (SQLite + FTS5)", "Qdrant", "Redis"], "cold_recall": cold, "cached_recall": cached},
        "task_states": S.task_states(), "finding_types": S.finding_types(),
        "injection_corpus": [g["label"] for g in S.guarded()],
        "install_steps": [s["title"] for s in S.install_steps()],
    }  # fmt: skip
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def feed_xml() -> str:
    adrs = sorted(S.adrs(), key=lambda a: (a["date"], a["n"]), reverse=True)
    updated = S.last_commit_date() + "T00:00:00Z"
    entries = "".join(
        f"<entry><title>ADR-{a['n']}: {html.escape(a['title'])} ({a['status']})</title>"
        f'<link href="{ADR_URL}#adr-{a["n"]}"/><id>{ADR_URL}#adr-{a["n"]}</id><updated>{a["date"]}T00:00:00Z</updated>'
        f'<content type="html">{html.escape(inline(a["status_text"], 1, "adr/"))}</content></entry>'
        for a in adrs
    )
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
        f"<title>Mr. Robot decision log</title><subtitle>{html.escape(plain(S.intro()['summary']))}</subtitle>"
        f'<link href="{SITE}feed.xml" rel="self"/><link href="{ADR_URL}"/><id>{SITE}feed.xml</id>'
        f"<updated>{updated}</updated><author><name>{BRAND}</name><uri>{BRAND_URL}</uri></author>"
        f"<icon>{SITE}favicon.svg</icon><logo>{SITE}ry-ops.png</logo>{entries}</feed>\n"
    )


def manifest() -> str:
    return json.dumps(
        {
            "name": NAME, "short_name": NAME, "description": plain(S.intro()["summary"]),
            "start_url": "./", "scope": "./", "display": "browser", "background_color": "#f2f0e9", "theme_color": "#f2f0e9",
            "icons": [{"src": "ry-ops.png", "sizes": "512x512", "type": "image/png"}, {"src": "favicon.svg", "sizes": "any", "type": "image/svg+xml"}],
        },
        indent=2,
    ) + "\n"  # fmt: skip


def sitemap() -> str:
    when = S.last_commit_date()
    urls = "".join(f"<url><loc>{u}</loc><lastmod>{when}</lastmod></url>" for u in (SITE, ADR_URL, TOOLS_URL))
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'


def favicon() -> str:
    """The ry-ops mark, dark on light and light on dark."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{art.RYOPS_BOX}"><style>path{{fill:#161514}}'
        f"@media (prefers-color-scheme:dark){{path{{fill:#f2f0e9}}}}</style><path d=\"{art.RYOPS_PATH}\"/></svg>\n"
    )


# --- Social card and stills ------------------------------------------------------------------------


def render_png(svg: bytes, out: Path, w: int, h: int) -> None:
    """Render an SVG to PNG with rsvg-convert, or librsvg through ctypes."""
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-w", str(w), "-h", str(h), "-o", str(out)], input=svg, check=True)
        return
    import ctypes

    lib, cairo = ctypes.CDLL("librsvg-2.so.2"), ctypes.CDLL("libcairo.so.2")

    class Rect(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double), ("w", ctypes.c_double), ("h", ctypes.c_double)]

    lib.rsvg_handle_new_from_data.restype = ctypes.c_void_p
    lib.rsvg_handle_new_from_data.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
    lib.rsvg_handle_render_document.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(Rect), ctypes.c_void_p]
    cairo.cairo_image_surface_create.restype = ctypes.c_void_p
    cairo.cairo_create.restype = ctypes.c_void_p
    cairo.cairo_create.argtypes = [ctypes.c_void_p]
    cairo.cairo_surface_write_to_png.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    hd = lib.rsvg_handle_new_from_data(svg, len(svg), None)
    assert hd, "librsvg couldn't read the SVG"
    surf = cairo.cairo_image_surface_create(0, w, h)
    assert lib.rsvg_handle_render_document(hd, cairo.cairo_create(surf), ctypes.byref(Rect(0, 0, w, h)), None)
    assert cairo.cairo_surface_write_to_png(surf, str(out).encode()) == 0


def draw_og() -> None:
    """Redraw site/og.png from the social card SVG and stamp site/og.json with what it shows."""
    crew = [(c, lab) for c, lab in art.CREW]
    svg = art.social_card(og_facts(), S.version(), TAGLINE, crew).encode()
    render_png(svg, HERE / "og.png", 1200, 630)
    (HERE / "og.json").write_text(json.dumps(og_stamp()) + "\n")


def draw_stills(dest: Path) -> list[Path]:
    """Render every scene's final frame, wide and narrow, to PNGs (for reviews and PRs)."""
    dest.mkdir(parents=True, exist_ok=True)
    m, (cold, cached), hs = S.memory_facts(), S.recall_times(), S.hats()
    scenes = {
        "hero": (art.hero_wide(), art.hero_narrow()), "loop": (art.loop_wide(), art.loop_narrow()),
        "memory": (art.memory_wide(m, cold, cached), art.memory_narrow(m, cold, cached)),
        "coop": (art.coop_wide(), art.coop_narrow()), "hats": (art.hats_wide(hs), art.hats_narrow(hs)),
    }  # fmt: skip
    out = []
    for name, pair in scenes.items():
        for size, markup in zip(("wide", "narrow"), pair):
            svg = art.still(markup)
            x, y, w, h = (float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
            svg = svg.replace("</style>", f'</style><rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{art.LIGHT["--panel"]}"/>', 1)
            scale = 1600 / w if size == "wide" else 3
            out.append(dest / f"{name}-{size}.png")
            render_png(svg.encode(), out[-1], round(w * scale), round(h * scale))
    return out


# --- Build -----------------------------------------------------------------------------------------


def build(out: Path) -> None:
    _, secs = S.sections(S.readme())
    unknown = [k for k in secs if k not in QUESTIONS]
    S.need(not unknown, f"README has sections the site doesn't show yet: {unknown} (add them to QUESTIONS in site/build.py)")
    S.need(S.readme_pictures() == list(PICTURE_WORDS), f"README's pictures changed: {S.readme_pictures()} (update PICTURE_WORDS and the scenes)")
    if out.exists():
        shutil.rmtree(out)
    (out / "adr").mkdir(parents=True)
    (out / "tools").mkdir()
    files = {
        "index.html": landing(),
        "adr/index.html": adr_page(),
        "tools/index.html": tools_page(),
        "404.html": page_404(),
        "llms.txt": llms_txt(),
        "llms-full.txt": llms_full(),
        "mr-robot.json": robot_json(),
        "feed.xml": feed_xml(),
        "site.webmanifest": manifest(),
        "sitemap.xml": sitemap(),
        "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n",
        "favicon.svg": favicon(),
        ".nojekyll": "",
    }
    for name, text in files.items():
        (out / name).write_text(text)
    for name in ("site.js", "og.png", "ry-ops.png"):
        shutil.copy(HERE / name, out / name)
    shutil.copytree(HERE / "fonts", out / "fonts")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--stills"]:
        for p in draw_stills(Path(sys.argv[2])):
            print("drew", p)
    elif sys.argv[1:] == ["--og"]:
        draw_og()
        print("drew", HERE / "og.png")
    else:
        dest = Path(sys.argv[1]) if sys.argv[1:] else ROOT / "_site"
        build(dest)
        print("built", dest)
