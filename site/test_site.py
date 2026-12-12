"""Checks for Mr. Robot's GitHub Pages site: python3 -m unittest discover -s site -p "test_*.py"

Standard library only. Builds the site twice into temporary folders and fails when the site and
the repository disagree (README, install guide, ADRs, the MCP server's tools, the README's
diagrams), when a hostile payload from the injection corpus reaches any output undefanged, when a
link or anchor goes nowhere, when a page loads anything from another origin, or when the two
builds differ.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build as B  # noqa: E402
import source as S  # noqa: E402

PAGES = ["index.html", "adr/index.html", "tools/index.html", "404.html"]
TEXT = (".html", ".txt", ".json", ".xml", ".js", ".svg", ".webmanifest")


class Page(HTMLParser):
    """Collects what the tests look at: ids, links, scripts, metas, headings and visible text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.scripts: list[dict] = []
        self.meta: dict[str, str] = {}
        self.h1 = 0
        self.svgs: list[dict] = []
        self.text: list[str] = []
        self._skip = 0
        self._script: dict | None = None
        self._template = 0
        self.lang = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "template":
            self._template += 1
        if self._template:
            return  # a template's contents are inert until site.js swaps them in
        if tag == "html":
            self.lang = a.get("lang", "")
        if "id" in a:
            self.ids.append(a["id"])
        for k in ("href", "src"):
            if k in a and tag not in ("use",):
                self.links.append((tag, a[k]))
        if tag == "meta":
            key = a.get("name") or a.get("property") or a.get("http-equiv")
            if key and key not in self.meta:
                self.meta[key] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.meta["canonical"] = a["href"]
        if tag == "h1":
            self.h1 += 1
        if tag == "svg":
            self.svgs.append(a)
        if tag == "script":
            self._script = {**a, "body": ""}
        if tag in ("script", "style", "svg"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag == "template":
            self._template -= 1
            return
        if self._template:
            return
        if tag == "script" and self._script is not None:
            self.scripts.append(self._script)
            self._script = None
        if tag in ("script", "style", "svg"):
            self._skip -= 1

    def handle_data(self, data):
        if self._script is not None:
            self._script["body"] += data
        elif not self._skip and not self._template:
            self.text.append(data)

    @property
    def visible(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.text))


def parse(path: Path) -> Page:
    p = Page()
    p.feed(path.read_text())
    return p


def graph(page: Page) -> list[dict]:
    blobs = [json.loads(s["body"]) for s in page.scripts if s.get("type") == "application/ld+json"]
    assert len(blobs) == 1, "one JSON-LD block per page"
    return blobs[0]["@graph"]


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "a"
        B.build(cls.out)
        cls.pages = {name: parse(cls.out / name) for name in PAGES}
        cls.index = cls.pages["index.html"]
        cls.html = (cls.out / "index.html").read_text()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def outputs(self):
        for p in sorted(self.out.rglob("*")):
            if p.is_file() and (p.suffix in TEXT or p.name == ".nojekyll"):
                yield p, p.read_text()

    # --- the files ---------------------------------------------------------------------------

    def test_files(self):
        for name in PAGES + ["llms.txt", "llms-full.txt", "mr-robot.json", "feed.xml", "sitemap.xml", "robots.txt",
                             "site.webmanifest", "favicon.svg", ".nojekyll", "site.js", "og.png", "ry-ops.png"]:  # fmt: skip
            self.assertTrue((self.out / name).exists(), name)
        fonts = {p.name for p in (self.out / "fonts").iterdir()}
        for f in ("schibsted-grotesk-latin-wght-normal.woff2", "OFL-SchibstedGrotesk.txt", "OFL-JetBrainsMono.txt", "OFL-SourceSerif4.txt"):
            self.assertIn(f, fonts)

    def test_build_is_reproducible(self):
        again = Path(self.tmp.name) / "b"
        B.build(again)
        for p in sorted(self.out.rglob("*")):
            if p.is_file():
                self.assertEqual(p.read_bytes(), (again / p.relative_to(self.out)).read_bytes(), p.name)

    # --- search and sharing ------------------------------------------------------------------

    def test_meta(self):
        titles = set()
        for name, page in self.pages.items():
            m = page.meta
            self.assertEqual(page.lang, "en", name)
            self.assertEqual(page.h1, 1, f"{name} has one h1")
            self.assertLessEqual(len(m["description"]), 160, f"{name} description fits in a result")
            if name != "404.html":
                self.assertGreaterEqual(len(m["description"]), 70, name)
            for k in ("canonical", "og:title", "og:image", "og:image:alt", "twitter:card", "robots", "author", "theme-color"):
                self.assertTrue(m.get(k), f"{name} {k}")
            self.assertTrue(m["og:image"].startswith(B.SITE))
            titles.add(m["og:title"])
        self.assertEqual(len(titles), len(PAGES), "every page has its own title")
        self.assertIn("noindex", self.pages["404.html"].meta["robots"])
        self.assertNotIn("noindex", self.index.meta["robots"])

    def test_crawler_files(self):
        robots = (self.out / "robots.txt").read_text()
        self.assertIn(B.SITE + "sitemap.xml", robots)
        locs = [e.text for e in ET.parse(self.out / "sitemap.xml").getroot().iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        self.assertEqual(locs, [B.SITE, B.ADR_URL, B.TOOLS_URL])
        for name in ("llms.txt", "llms-full.txt"):
            t = (self.out / name).read_text()
            self.assertIn("https://ry-ops.dev", t)
            self.assertIn(S.version(), t)
        data = json.loads((self.out / "mr-robot.json").read_text())
        self.assertEqual(data["version"], S.version())
        self.assertEqual(len(data["adrs"]), len(S.adrs()))
        self.assertEqual(len(data["mcp_tools"]), len(S.tools()))
        feed = ET.parse(self.out / "feed.xml").getroot()
        entries = feed.findall("{http://www.w3.org/2005/Atom}entry")
        self.assertEqual(len(entries), len(S.adrs()), "the decision log carries every ADR")
        man = json.loads((self.out / "site.webmanifest").read_text())
        self.assertEqual(man["name"], B.NAME)

    def test_social_card(self):
        self.assertEqual(json.loads((HERE / "og.json").read_text()), B.og_stamp(), "run: python3 site/build.py --og")
        head = (HERE / "og.png").read_bytes()[:24]
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", head[16:24]), (1200, 630))

    def test_share_and_stars(self):
        for name, page in self.pages.items():
            hrefs = [h for _, h in page.links]
            for host in ("x.com/intent/tweet", "linkedin.com/sharing", "bsky.app/intent", "news.ycombinator.com/submitlink", "reddit.com/submit"):
                self.assertTrue(any(host in h for h in hrefs), f"{name} shares to {host}")
            self.assertTrue(any(h.rstrip("/") == "https://ry-ops.dev" for h in hrefs), f"{name} links ry-ops.dev")
        self.assertGreaterEqual(self.html.count(f'data-stars="{B.SLUG}"'), 3, "stars in the header, hero and share row")

    # --- answer engines ----------------------------------------------------------------------

    def test_structured_data(self):
        nodes = graph(self.index)
        types = {t for n in nodes for t in ([n["@type"]] if isinstance(n["@type"], str) else n["@type"])}
        for t in ("WebSite", "Organization", "WebPage", "SoftwareApplication", "SoftwareSourceCode", "FAQPage", "HowTo", "ItemList"):
            self.assertIn(t, types)
        ids = {n["@id"] for n in nodes if "@id" in n}

        def refs(x):
            if isinstance(x, dict):
                if set(x) == {"@id"}:
                    yield x["@id"]
                for v in x.values():
                    yield from refs(v)
            elif isinstance(x, list):
                for v in x:
                    yield from refs(v)

        for r in refs(nodes):
            self.assertIn(r, ids, "every @id reference joins up")
        app = next(n for n in nodes if n["@type"] == "SoftwareApplication")
        self.assertEqual(app["softwareVersion"], S.version())
        page = next(n for n in nodes if n.get("@id") == B.SITE + "#webpage")
        self.assertEqual(page["dateModified"], S.last_commit_date())
        self.assertIn("speakable", page)
        self.assertIn("mentions", page)
        for name in ("adr/index.html", "tools/index.html"):
            self.assertIn("CollectionPage", graph(self.pages[name])[2]["@type"], name)

    def test_structured_data_is_visible(self):
        """Every FAQ answer, HowTo step and URL in the JSON-LD is on the page."""
        nodes = graph(self.index)
        faq = next(n for n in nodes if n["@type"] == "FAQPage")
        text = self.index.visible
        for q in faq["mainEntity"]:
            self.assertIn(q["name"], text)
            self.assertIn(B.plain(q["acceptedAnswer"]["text"])[:60], text)

        def urls(x):
            """Every "url" value (not "@id": an @id names a thing, it isn't a place on the page)."""
            if isinstance(x, dict):
                for k, v in x.items():
                    if k == "url" and isinstance(v, str):
                        yield v
                    else:
                        yield from urls(v)
            elif isinstance(x, list):
                for v in x:
                    yield from urls(v)

        checked = 0
        where = {B.SITE: self.index, B.ADR_URL: self.pages["adr/index.html"], B.TOOLS_URL: self.pages["tools/index.html"]}
        for name in ("index.html", "adr/index.html", "tools/index.html"):
            for url in urls(graph(self.pages[name])):
                if "#" in url and url.startswith(B.SITE):
                    base, frag = url.split("#")
                    self.assertIn(frag, where[base].ids, url)
                    checked += 1
        self.assertGreater(checked, 60)

    def test_faq_answers_are_the_project_s_words(self):
        unquote = lambda t: re.sub(r"^> ?", "", t, flags=re.M)  # noqa: E731 (a note is a blockquote)
        docs = " ".join(" ".join(unquote((B.ROOT / f).read_text()).split()) for f in B.FAQ_SOURCES)
        for q, a in B.FAQ:
            self.assertIn(" ".join(a.split()), docs, f"FAQ answer to {q!r} isn't in {B.FAQ_SOURCES} word for word")

    def test_every_readme_section_is_a_question(self):
        _, secs = S.sections(S.readme())
        for key in secs:
            self.assertIn(key, B.QUESTIONS, f"README section {key!r} isn't on the site")
            aid, q = B.QUESTIONS[key]
            self.assertIn(aid, self.index.ids, key)
            self.assertIn(q, self.index.visible, key)

    def test_answers_follow_their_questions(self):
        for key, (aid, _) in B.QUESTIONS.items():
            if key == "License":
                continue
            m = re.search(rf'<h2 id="{aid}-h">.*?</h2>', self.html, re.S)
            self.assertTrue(m, key)
            self.assertTrue(self.html[m.end() :].startswith('<p class="answer">'), f"{key} opens with its answer")

    # --- what the page says ------------------------------------------------------------------

    def test_counts_match_the_source(self):
        for n, label in B.facts():
            self.assertIn(f'data-count="{n}"', self.html, label)
        self.assertEqual(len(S.adrs()), 17)
        self.assertEqual(len(S.hats()), self.html.count('data-pick="0'), "a chip per Hat")
        self.assertEqual(len(S.hats()), len(S.hats_table()), "README's Hat table and adr/ agree")
        for row, h in zip(S.hats_table(), S.hats()):
            self.assertEqual((row["adr"], row["status"]), (h["n"], h["status"]), f"README and ADR-{h['n']} disagree on its status")

    def test_authorized_use_up_front(self):
        """The README's authorized-use note is on the page before the first scene, in llms.txt,
        in the JSON for machines, and in the source code's conditionsOfAccess."""
        note = B.plain(S.intro()["note"])
        self.assertTrue(note.startswith("For authorized security testing only."))
        hero = self.html[self.html.index('<section class="hero"') : self.html.index('<figure class="heroart')]
        self.assertIn('class="note-auth"', hero)
        self.assertIn("For authorized security testing only", hero)
        self.assertIn(note, (self.out / "llms.txt").read_text())
        self.assertEqual(json.loads((self.out / "mr-robot.json").read_text())["authorized_use"], note)
        src = next(n for n in graph(self.index) if n["@type"] == "SoftwareSourceCode")
        self.assertEqual(src["conditionsOfAccess"], note)

    def test_every_adr(self):
        adr = self.pages["adr/index.html"]
        for a in S.adrs():
            self.assertIn(f"adr-{a['n']}", adr.ids)
            self.assertIn(a["title"], adr.visible)
        for h in S.hats():
            self.assertIn(f"hat-{h['n']}", self.index.ids)

    def test_every_tool_listed(self):
        tools = self.pages["tools/index.html"]
        for t in S.tools():
            self.assertIn(t["name"], tools.ids)
            self.assertIn(f'<a href="tools/#{t["name"]}"><code>{t["name"]}</code></a>', self.html)
        scoped = [t["name"] for t in S.tools() if t["scoped"]]
        self.assertTrue(scoped)
        self.assertEqual((self.out / "tools/index.html").read_text().count('class="flag"'), len(scoped))

    def test_scope_demo_is_the_real_guard(self):
        term = re.search(r'<figure class="term scene".*?</figure>', self.html, re.S).group(0)
        _, ip = S.mock_box()
        self.assertIn(f"scope.check(&#x27;{ip}&#x27;", term)
        self.assertIn("ScopeError: SCOPE VIOLATION", term)
        self.assertIn(B.OUT_OF_SCOPE, term)
        self.assertTrue(B.OUT_OF_SCOPE.startswith("192.0.2."), "the outside address is documentation-only (RFC 5737)")

    def test_hostile_text_is_only_ever_defanged(self):
        """No output carries a live injection marker or a raw corpus payload. The site shows the
        corpus only after server/sanitize.py has defanged it. (Triple quotes and fences are
        markers too, but they belong to the README's own code samples.)"""
        san = S.sanitize()
        for p, text in self.outputs():
            text = unescape(text).replace('"""', "").replace("```", "")
            self.assertEqual(san.count_markers(text), 0, f"{p.name} carries a live injection marker")
            for label, payload in S.corpus():
                self.assertNotIn(payload, text, f"{p.name} carries the raw {label} payload")
        shown = [g for g in S.guarded() if g["after"] == 0]
        self.assertEqual(len(shown), len(S.corpus()), "every payload defangs to zero markers")
        self.assertEqual(self.html.count('class="guard'), len(S.corpus()))

    def test_scenes_retell_the_readme_pictures(self):
        """Each README diagram has a scene, and the scene carries the diagram's own words."""
        self.assertEqual(S.readme_pictures(), list(B.PICTURE_WORDS))
        for name, words in B.PICTURE_WORDS.items():
            mine = S.picture_words(name)
            for w in words:
                self.assertTrue(any(w in x for x in mine), f"{w!r} isn't in docs/diagrams/{name}.svg any more")
                self.assertIn(w, unescape(self.html), f"the {name} scene lost {w!r}")

    def test_pickers_are_radio_groups(self):
        """Each picker is a radio group: one chip checked and focusable, one panel per chip, and
        only the checked chip's panel showing before the script runs."""
        groups = re.findall(r'role="radiogroup" aria-label="([^"]+)">(.*?)</div><div class="panels">', self.html, re.S)
        self.assertEqual([g[0] for g in groups], ["Pick a Hat", "Pick a payload"])
        for label, chips in groups:
            picks = re.findall(r'data-pick="([^"]+)"', chips)
            self.assertEqual(chips.count('aria-checked="true"'), 1, label)
            self.assertEqual(chips.count('tabindex="0"'), 1, label)
            rest = self.html[self.html.index(chips) + len(chips) :]
            panels = re.findall(r'<div class="(\w+)(?: scene)?( off)?"[^>]*data-panel="([^"]+)"', rest)[: len(picks)]
            self.assertEqual([p[2] for p in panels], picks, label)
            self.assertEqual([p[1] for p in panels], [""] + [" off"] * (len(picks) - 1), label)

    def test_footer_about_is_plain(self):
        """The footer's about text names Ryan and reads for people who don't write code."""
        about = (self.out / "index.html").read_text().split('<div class="me">', 1)[1].split("</div>", 1)[0]
        text = html.unescape(re.sub(r"<[^>]+>", "", about))
        self.assertIn("Hi, I'm Ryan", text)
        self.assertIn("ry-ops.dev", text)
        self.assertIn("free for anyone to use under the MIT license", text)
        for word in ("push", "main", "drift", "repository", "repo", "README", "firmware", "commit", "deploy", "in the open", "registry", "fork"):
            self.assertNotRegex(text, rf"\b{re.escape(word)}\b", f"footer about uses jargon: {word!r}")

    def test_copy_says_i(self):
        for name, page in self.pages.items():
            text = re.sub(r"<<[^>]*>>", "", page.visible)
            hits = re.findall(r"\b(we|We|our|Our|us)\b", text)
            self.assertFalse(hits, f"{name}: ry-ops copy is first person singular: {hits}")
        self.assertIn("I'm Ryan", self.index.visible)

    def test_no_secrets_or_placeholders(self):
        for p, t in self.outputs():
            for bad in ("TODO", "FIXME", "lorem", "Lorem", "XXX", "undefined", "None</", ">None<", "ghp_", "github_pat_"):
                self.assertNotIn(bad, t, f"{p.name} contains {bad}")

    def test_no_raw_markdown(self):
        for name, page in self.pages.items():
            text = page.visible
            for bad in ("**", "](", "[!IMPORTANT]", "<img", "<p align"):
                if bad == "](" and name == "index.html":
                    text = text.replace("!​[x](", "")  # the defanged image-exfil payload, shown as data
                self.assertNotIn(bad, text, f"{name} shows raw Markdown {bad!r}")

    # --- links, ids and code -----------------------------------------------------------------

    def test_links_resolve(self):
        for name, page in self.pages.items():
            here = (self.out / name).parent
            for tag, href in page.links:
                if href.startswith(("mailto:", "data:")) or (href.startswith("http") and not href.startswith(B.SITE)):
                    continue
                url = urlsplit(href)
                if href.startswith(B.SITE):
                    target = self.out / url.path[len("/mr-robot/") :]
                elif url.path:
                    target = (here / url.path).resolve()
                else:
                    target = self.out / name
                if target.is_dir() or str(target).endswith("/"):
                    target = target / "index.html"
                self.assertTrue(target.exists(), f"{name}: {href} goes nowhere")
                if url.fragment:
                    self.assertIn(url.fragment, parse(target).ids if target.suffix == ".html" else [], f"{name}: #{url.fragment} missing")

    def test_repo_links_exist(self):
        """Links into the repository point at files that exist."""
        for name in PAGES:
            for m in re.finditer(r'href="https://github\.com/ry-ops/mr-robot/(?:blob|tree)/main/([^"#?]+)', (self.out / name).read_text()):
                self.assertTrue((B.ROOT / unescape(m.group(1))).exists(), m.group(1))

    def test_ids_are_unique(self):
        for name, page in self.pages.items():
            dup = {i for i in page.ids if page.ids.count(i) > 1}
            self.assertFalse(dup, f"{name} repeats ids {dup}")

    def test_no_third_party_code(self):
        for name, page in self.pages.items():
            for tag, href in page.links:
                if tag in ("script", "img", "iframe", "source", "video", "audio") or (tag == "link" and "fonts.googleapis" in href):
                    self.assertFalse(href.startswith("http") and not href.startswith(B.SITE), f"{name} loads {href}")
            self.assertNotIn("<iframe", (self.out / name).read_text())
        js = (self.out / "site.js").read_text()
        self.assertEqual(set(re.findall(r"https://[\w.-]+", js)), {"https://api.github.com"})

    def test_csp_allows_only_the_theme_script(self):
        digest = base64.b64encode(hashlib.sha256(B.THEME_JS.encode()).digest()).decode()
        for name, page in self.pages.items():
            csp = page.meta["Content-Security-Policy"]
            self.assertIn(f"'sha256-{digest}'", csp)
            self.assertIn("connect-src https://api.github.com", csp)
            for rule in ("object-src 'none'", "frame-src 'none'", "form-action 'none'", "base-uri 'self'"):
                self.assertIn(rule, csp)
            inline = [s for s in page.scripts if "src" not in s and s.get("type") != "application/ld+json"]
            self.assertEqual([s["body"] for s in inline], [B.THEME_JS], f"{name} has one inline script")

    def test_page_weight(self):
        self.assertLess((self.out / "index.html").stat().st_size, 300_000)
        self.assertLess((self.out / "adr/index.html").stat().st_size, 120_000)
        self.assertLess((self.out / "tools/index.html").stat().st_size, 120_000)
        self.assertLess((self.out / "site.js").stat().st_size, 12_000)
        self.assertLess((self.out / "og.png").stat().st_size, 300_000)

    # --- art and motion ----------------------------------------------------------------------

    def test_svgs_are_labelled(self):
        for name, page in self.pages.items():
            for a in page.svgs:
                if a.get("aria-hidden") == "true" or a.get("x") is not None:
                    continue
                self.assertEqual(a.get("role"), "img", f"{name}: {a.get('class')}")
                self.assertTrue(a.get("aria-label") or a.get("aria-labelledby"), f"{name}: {a.get('class')}")

    def test_motion_plays_once(self):
        """Every SMIL animation waits for site.js (begin="indefinite") and none loops, so the
        page shows each picture's final frame until it plays, and holds it after."""
        anims = re.findall(r"<(?:animate|animateTransform|animateMotion|set)\b[^>]*>", self.html)
        self.assertTrue(anims)
        for a in anims:
            self.assertIn('begin="indefinite"', a)
            self.assertNotIn('repeatCount="indefinite"', a)
        css = B.CSS
        self.assertNotIn("infinite", css, "CSS motion plays once")
        for block in re.findall(r"@media \(prefers-reduced-motion:no-preference\)\{(.*?)\n\}", css, re.S):
            for rule in re.findall(r"[^{}]+\{[^{}]*animation:[^{}]*\}", block):
                if "animation:none" in rule:
                    continue
                self.assertTrue(".play" in rule or "view-transition" in rule, f"motion outside a playing scene: {rule[:80]}")

    def test_motion_keeps_every_picture_in_place(self):
        """A CSS transform replaces an SVG element's transform attribute. So no element that a
        scene's motion transforms may also be placed by a transform attribute, or it ends its
        animation at the picture's top-left corner (as every robot once did)."""
        css = B.CSS
        moving = {k for k, body in re.findall(r"@keyframes ([\w-]+)\{(.*?)\}\}", css, re.S) if "transform" in body}
        self.assertIn("land", moving)
        classes = set()
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            uses = re.findall(r"animation:([\w-]+)", body)
            if not (any(k in moving for k in uses) or ("transform:" in body and ".scene" in sel)):
                continue
            last = sel.strip().split()[-1]
            classes |= set(re.findall(r"\.([\w-]+)", last.split(":")[0] if not last.startswith(":") else last)) - {"play", "scene"}
        self.assertTrue({"robot", "pop", "rise", "grow"} <= classes, classes)
        for name in PAGES:
            html = (self.out / name).read_text()
            for tag in re.findall(r"<[a-z]+\s[^>]*\bclass=\"[^\"]*\"[^>]*>", html):
                cls = set(re.search(r'class="([^"]*)"', tag).group(1).split())
                if cls & classes:
                    self.assertNotRegex(tag, r'\stransform="', f"{name}: {tag[:80]}")
        # And a group placed by a transform attribute keeps the view-box origin: under the art's
        # transform-box:fill-box, a scale would turn about the group's own corner and shift it.
        self.assertIn(".art .at{transform-box:view-box}", css)
        for name in PAGES:
            for tag in re.findall(r"<g\s[^>]*\btransform=\"[^\"]*(?:scale|rotate|matrix|skew)[^>]*>", (self.out / name).read_text()):
                self.assertRegex(tag, r'class="at"', f"{name}: {tag[:80]}")

    def test_scenes(self):
        self.assertGreaterEqual(self.html.count("data-scene"), 15)
        for cls in ("hero", "loop", "mem", "coop", "hats"):
            for size in ("wide", "narrow"):
                self.assertRegex(self.html, rf'class="art {cls}\w* {size}"', f"{cls} {size}")

    def test_palette_contrast(self):
        """Text colours pass WCAG AA on both backgrounds, light and dark."""

        def lum(h):
            c = [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]
            c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

        def ratio(a, b):
            la, lb = sorted((lum(a), lum(b)), reverse=True)
            return (la + 0.05) / (lb + 0.05)

        pal = {k: v for k, v in re.findall(r"(--[\w-]+):light-dark\((#[0-9a-f]{6},#[0-9a-f]{6})\)", B.CSS)}
        for fg in ("--ink", "--ink2", "--stone", "--accent-ink", "--ok", "--warn"):
            for bg in ("--bg", "--panel", "--clay"):
                for mode in (0, 1):
                    f, b = pal[fg].split(",")[mode], pal[bg].split(",")[mode]
                    self.assertGreaterEqual(ratio(f, b), 4.5, f"{fg} on {bg} ({'dark' if mode else 'light'})")


if __name__ == "__main__":
    unittest.main()
