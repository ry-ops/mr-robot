"""Read everything the site says from the repository: README.md, how-to-install.md, the ADRs in
adr/, the MCP server's tools (server/mr_robot.py), the memory layer's constants
(server/memory.py), and the README's own pictures (docs/diagrams/). Standard library only.

Two readers run the project's own code instead of copying from it: the trust-boundary scene
calls server/sanitize.py on server/tests/injection_corpus.py, and the scope scene calls
server/scope.py, so what the page shows is what the code does. Both modules are standard
library only.

Every reader fails loudly with the name of what it couldn't find, so a change in the
repository breaks the build instead of shipping a gap or a stale fact.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import re
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
ADR = ROOT / "adr"


def need(cond: object, what: str) -> None:
    if not cond:
        raise SystemExit(f"site/source.py: {what}")


# --- Markdown files ----------------------------------------------------------------------------


@cache
def readme() -> str:
    return (ROOT / "README.md").read_text()


@cache
def install_md() -> str:
    return (ROOT / "how-to-install.md").read_text()


def sections(md: str, level: int = 2) -> tuple[str, dict[str, str]]:
    """The text before the first heading of `level`, and each section's body by heading."""
    parts = re.split(rf"^{'#' * level} (.+)$", md, flags=re.M)
    out: dict[str, str] = {}
    for title, body in zip(parts[1::2], parts[2::2]):
        out[title.strip()] = re.sub(r"<!-- org-footer -->.*", "", body, flags=re.S).strip().removesuffix("---").strip()
    return parts[0], out


def section(name: str) -> str:
    _, s = sections(readme())
    need(name in s, f"README.md has no '## {name}' section")
    return s[name]


@cache
def intro() -> dict[str, str]:
    """The README's top: the one-line summary and the authorized-use note."""
    top, _ = sections(readme())
    top = top.split("\n# Mr. Robot\n", 1)
    need(len(top) == 2, "README lost its '# Mr. Robot' title")
    body = top[1].strip()
    paras = body.split("\n\n")
    summary = " ".join(paras[0].split())
    need(summary.startswith("An orchestrated, ADR-driven security framework"), "README lost its summary sentence")
    note = re.search(r"> \[!IMPORTANT\]\n((?:>.*\n?)+)", body)
    need(note, "README lost its authorized-use note ([!IMPORTANT])")
    note_md = " ".join(x[1:].strip() for x in note.group(1).splitlines())
    return {"summary": summary, "note": note_md.strip()}


def table(md: str) -> list[list[str]]:
    """Rows of the first Markdown table in md, header row first, separator dropped."""
    rows: list[list[str]] = []
    for line in md.splitlines():
        if not line.startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if not all(re.fullmatch(r":?-+:?", c) for c in cells):
            rows.append(cells)
    need(len(rows) > 1, "a Markdown table is missing")
    return rows


def fences(md: str) -> list[tuple[str, str]]:
    """Every fenced code block in md as (language, code)."""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^```(\w*)\n(.*?)\n```", md, re.S | re.M)]


def hats_table() -> list[dict]:
    """The README's Hat table: ADR number, Hat, class and status."""
    rows = table(section("The Hats"))
    out = []
    for r in rows[1:]:
        m = re.match(r"\[(\d{4})\]", r[0])
        need(m, f"README Hat table row without an ADR link: {r}")
        out.append({"adr": m.group(1), "hat": r[1], "class": r[2], "status": r[3]})
    return out


# --- The install guide ---------------------------------------------------------------------------


@cache
def install_steps() -> list[dict]:
    """how-to-install.md's numbered steps: number, title, first paragraph and code blocks."""
    _, secs = sections(install_md())
    steps = []
    for title, body in secs.items():
        m = re.match(r"(\d+)\. (.+)$", title)
        if not m:
            continue
        n, t = int(m.group(1)), m.group(2)
        body = body.split("\n### ")[0]
        first = body.split("\n\n")[0]
        if first.startswith(("```", "|")):
            first = ""
        steps.append({"n": n, "title": t, "first": " ".join(first.split()), "body": body, "code": fences(body)})
    need([s["n"] for s in steps] == list(range(1, len(steps) + 1)), "how-to-install.md steps aren't numbered 1, 2, 3…")
    need(len(steps) >= 10, "how-to-install.md lost its steps")
    return steps


def install_intro() -> str:
    top, _ = sections(install_md())
    paras = [p for p in top.split("\n\n") if p.strip() and not p.startswith("#")]
    need(paras, "how-to-install.md lost its opening paragraph")
    return " ".join(paras[0].split())


def env_vars() -> list[list[str]]:
    step = next(s for s in install_steps() if s["title"].startswith("Optional — environment"))
    return table(step["body"])


# --- The ADRs ------------------------------------------------------------------------------------

FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)


def _front(text: str) -> dict[str, str]:
    m = FRONT.match(text)
    need(m, "an ADR lost its frontmatter")
    out = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        out[k.strip()] = v.strip()
    return out


@cache
def adrs() -> list[dict]:
    """Every ADR in adr/: its frontmatter, the first paragraph of its Status section, the first
    paragraph of its Context section, and the slug server/hats.py keys a Hat by."""
    out = []
    for path in sorted(ADR.glob("ADR-*.md")):
        text = path.read_text()
        fm = _front(text)
        body = text[FRONT.match(text).end() :]
        _, secs = sections(body)
        need("Status" in secs and "Context" in secs, f"{path.name} lost its Status or Context section")
        status_para = " ".join(secs["Status"].split("\n\n")[0].split())
        context_para = " ".join(secs["Context"].split("\n\n")[0].split())
        slug = re.match(r"ADR-\d+-(.+)\.md$", path.name).group(1)
        need(fm.get("status") in ("Accepted", "Proposed", "Deprecated", "Superseded"), f"{path.name} has no status")
        out.append({
            "n": fm["adr"], "title": fm["title"], "class": fm["class"], "status": fm["status"], "date": fm["date"],
            "hat": fm.get("hat", ""), "color": fm.get("color", ""), "posture": fm.get("posture", ""),
            "authorization": fm.get("authorization", ""), "component": fm.get("component", ""),
            "status_text": status_para, "context": context_para, "file": f"adr/{path.name}", "slug": slug,
        })  # fmt: skip
    need(len(out) >= 17, "adr/ lost records")
    return out


def hats() -> list[dict]:
    """The Hat ADRs, in the order server/hats.py loads them (by file name)."""
    return [a for a in adrs() if a["hat"] and a["class"] in ("Individual Hat", "Team")]


# --- The MCP server's tools -------------------------------------------------------------------


@cache
def tools() -> list[dict]:
    """Every @mcp.tool() in server/mr_robot.py: name, group (from the '# --- tools : x' comment
    above it), parameters with defaults, the docstring's first paragraph, and whether the
    function calls scope.enforce (the scope guard) itself."""
    src = (SERVER / "mr_robot.py").read_text()
    tree = ast.parse(src)
    groups = [(m.start(), m.group(1).strip()) for m in re.finditer(r"^# --- tools : (.+?) -+$", src, re.M)]
    lines = src.splitlines(keepends=True)
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln))
    out = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if not any(isinstance(d, ast.Call) and ast.unparse(d.func) == "mcp.tool" for d in node.decorator_list):
            continue
        at = offs[node.lineno - 1]
        group = [g for pos, g in groups if pos < at]
        need(group, f"tool {node.name} has no '# --- tools : …' group above it")
        args = node.args.args
        defaults = [None] * (len(args) - len(node.args.defaults)) + list(node.args.defaults)
        params = []
        for a, d in zip(args, defaults):
            ann = ast.unparse(a.annotation) if a.annotation else ""
            params.append({"name": a.arg, "type": ann, "default": None if d is None else ast.unparse(d)})
        doc = ast.get_docstring(node) or ""
        need(doc, f"tool {node.name} has no docstring")
        first = " ".join(doc.split("\n\n")[0].split())
        scoped = any(
            isinstance(n, ast.Call) and ast.unparse(n.func) == "scope.enforce" for n in ast.walk(node)
        )
        out.append({"name": node.name, "group": group[-1], "params": params, "doc": first, "scoped": scoped})
    need(len(out) >= 10, "server/mr_robot.py lost its tools")
    return out


def task_states() -> list[str]:
    t = next(x for x in tools() if x["name"] == "arcade_list_tasks")
    m = re.search(r"\(([a-z_, ]+)\)", t["doc"])
    need(m, "arcade_list_tasks no longer lists the task states")
    return [s.strip() for s in m.group(1).split(",")]


def finding_types() -> list[str]:
    doc = ast.get_docstring(next(n for n in ast.parse((SERVER / "mr_robot.py").read_text()).body
                                 if isinstance(n, ast.FunctionDef) and n.name == "arcade_post_finding"))  # fmt: skip
    m = re.search(r"`type` is one of: ([a-z_, \n]+)\.", doc)
    need(m, "arcade_post_finding no longer lists the finding types")
    return [s.strip() for s in m.group(1).replace("\n", " ").split(",")]


# --- The memory layer -----------------------------------------------------------------------------


@cache
def memory_facts() -> dict:
    """The numbers the memory scene shows, from server/memory.py itself."""
    src = (SERVER / "memory.py").read_text()

    def grab(rx: str, what: str) -> str:
        m = re.search(rx, src)
        need(m, f"server/memory.py lost {what}")
        return m.group(1)

    return {
        "dims": int(grab(r"_QDRANT_VECTOR_SIZE = (\d+)", "the vector size")),
        "model": grab(r'SentenceTransformer\("([^"]+)"\)', "the embedding model"),
        "rrf_k": int(grab(r"_RRF_K = (\d+)", "the RRF constant")),
        "ttl": int(grab(r'"MR_ROBOT_MEMORY_CACHE_TTL_SECONDS", "(\d+)"', "the cache TTL")),
        "collection": grab(r'"MR_ROBOT_QDRANT_COLLECTION", "([^"]+)"', "the Qdrant collection"),
    }


def recall_times() -> tuple[str, str]:
    m = re.search(r"Cold recall ≈ (\d+ ms) .*?cached ≈ ([\d.]+ ms)", " ".join(section("The memory").split()))
    need(m, "README lost the recall timings (Cold recall ≈ … cached ≈ …)")
    return m.group(1), m.group(2)


# --- The project's own code, run at build time ----------------------------------------------------


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"mr_robot_site_{name}", SERVER / f"{name}.py")
    need(spec and spec.loader, f"can't load server/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@cache
def sanitize():
    return _load("sanitize")


@cache
def scope():
    return _load("scope")


@cache
def corpus() -> list[tuple[str, str]]:
    """The embedded injection corpus (server/tests/injection_corpus.py), read without importing
    it, so an MR_ROBOT_TAXONOMY in the environment can't change what the page shows."""
    tree = ast.parse((SERVER / "tests" / "injection_corpus.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "EMBEDDED":
            return [tuple(x) for x in ast.literal_eval(node.value)]
    raise SystemExit("site/source.py: injection_corpus.py lost its EMBEDDED list")


def nonce(text: str) -> str:
    """A stable fence nonce for the page (sanitize.fence makes a random one at run time), so two
    builds of one commit give identical files."""
    return hashlib.sha256(text.encode()).hexdigest()[:8]


@cache
def guarded() -> list[dict]:
    """Each corpus payload through the real guard: markers found, defanged text, markers left,
    and the nonce-fenced block a robot's prompt would carry."""
    san = sanitize()
    out = []
    for label, payload in corpus():
        before = san.count_markers(payload)
        clean, hits = san.defang(payload)
        out.append({
            "label": label, "markers": before, "hits": hits, "defanged": clean,
            "after": san.count_markers(clean), "fenced": san.fence(clean, nonce(payload)), "nonce": nonce(payload),
        })  # fmt: skip
    need(all(g["markers"] > 0 for g in out), "a corpus payload no longer trips a marker")
    return out


def scope_demo(box_ip: str, other: str) -> list[tuple[str, bool, str]]:
    """scope.check on an IP inside and one outside an engagement's box_ip, then scope.enforce on
    the outside one, as the tools call it. IP literals only, so nothing resolves over the network."""
    sc = scope()
    out = [(f"scope.check({t!r}, [{box_ip!r}])", *sc.check(t, [box_ip])) for t in (box_ip, other)]
    try:
        sc.enforce(other, [box_ip])
        need(False, "scope.enforce let an out-of-scope IP through")
    except sc.ScopeError as exc:
        out.append((f"scope.enforce({other!r}, [{box_ip!r}])", False, f"ScopeError: {exc}"))
    need(out[0][1] and not out[1][1], "scope.check no longer separates in-scope from out-of-scope")
    return out


def mock_box() -> tuple[str, str]:
    """The box the README's Quick start mock run uses."""
    m = re.search(r'orchestrator\.py" (\w+) ([\d.]+) --mock', section("Quick start"))
    need(m, "README Quick start lost its mock run")
    return m.group(1), m.group(2)


# --- The README's pictures -------------------------------------------------------------------------


@cache
def picture_words(name: str) -> list[str]:
    """The words in one of the README's diagrams (docs/diagrams/NAME.svg)."""
    text = (ROOT / "docs" / "diagrams" / f"{name}.svg").read_text()
    words = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", w)).strip() for w in re.findall(r"<text\b[^>]*>(.*?)</text>", text, re.S)]
    return [w for w in words if w]


def readme_pictures() -> list[str]:
    return re.findall(r'<img src="docs/diagrams/(\w+)\.svg"', readme())


# --- git -------------------------------------------------------------------------------------------


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


@cache
def last_commit_date() -> str:
    """dateModified and lastmod come from the last commit, so rebuilding a commit gives the same
    files."""
    d = git("log", "-1", "--format=%cs")
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d), "can't read the last commit's date (run the build in the git checkout)")
    return d


@cache
def version() -> str:
    """The newest release tag reachable from this commit (the Pages workflow fetches tags)."""
    v = git("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*")
    need(re.fullmatch(r"v\d+\.\d+\.\d+", v), "no release tag reachable (fetch tags: git fetch --tags)")
    return v.lstrip("v")
