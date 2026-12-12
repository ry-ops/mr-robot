# ry-ops project site playbook

How this site is built, and the bar every ry-ops project site on GitHub Pages has to clear.

m0n0's site was the first benchmark. proxmox-mcp-server, fortigate-mcp-server, unifi-mcp-server,
k3s-mcp-server and Cairn each raised the bar. Cairn merged the earlier checklists into one file;
this copy carries that whole list, adds what Mr. Robot's site raised, and is the benchmark for
the next site. Copy it whole into the next repo and add to it there; don't fork a shorter list.

## How this site works

- `site/build.py` writes the whole site into one folder (`_site` by default) with the Python
  standard library and nothing else, on Python 3.11 or newer. `python3 site/build.py /tmp/site`.
  It writes three pages (the landing page, `adr/` and `tools/`), a 404, `llms.txt`,
  `llms-full.txt`, `mr-robot.json`, an Atom `feed.xml` of the ADRs, the sitemap, robots, manifest
  and favicon.
- `site/source.py` reads the repository: the README's summary, authorized-use note, sections and
  tables; `how-to-install.md`'s steps and environment table; every ADR's frontmatter and Status
  section in `adr/`; the MCP server's tools from `server/mr_robot.py` by parsing it (name, group,
  signature, docstring, and whether it calls the scope guard); the memory layer's constants from
  `server/memory.py`; the injection corpus from `server/tests/injection_corpus.py`; the words in
  the README's diagrams; the version and dates from git. If something it reads moves or is
  renamed, the build stops and names it instead of shipping a gap.
- Two scenes are computed by running the project's own code at build time: the scope guard
  (`server/scope.py`, called with IP literals only, so nothing resolves) and the trust boundary
  (`server/sanitize.py`'s `defang` and `fence` over the injection corpus, with a nonce derived
  from each payload so the build stays reproducible).
- `site/art.py` draws the page's SVG: the two layers, the control loop, the memory, the co-op,
  the Hat constellation, a portrait per Hat and the social card. `art.still()` turns any scene
  into a self-contained light-mode SVG (the page's own `.art` rules with every variable
  resolved), which is how the social card and the review stills are rendered.
- `site/style.css` is inlined into each page. `site/site.js` is the one deferred script:
  theme, scenes, the pause control, the pickers, copy buttons, the star count and the share
  sheet. Nothing needs it to read the page.
- `site/og.png` is the social card. `python3 site/build.py --og` redraws it (with `rsvg-convert`,
  or librsvg directly), and the tests fail when `site/og.json` no longer matches the repository.
- `python3 site/build.py --stills DIR` renders every scene's final frame, wide and narrow, to PNG
  for reviews.
- `site/test_site.py` builds the site twice and checks it against the repository:
  `python3 -m unittest discover -s site -p "test_*.py"`.
- `.github/workflows/pages.yml` runs the tests and builds on pull requests (download the
  `github-pages` artifact to look) and builds and deploys on pushes to `main`.
- Look locally: `python3 site/build.py /tmp/site && python3 -m http.server -d /tmp/site`.

## Design rules (ry-ops.dev style)

- Palette: ivory, paper, clay, ink, stone, hairline rules, and one accent per project. Mr.
  Robot's accent is a signal red (`#d0213a`, `#ff4d63` in dark), with green for findings and
  each Hat's own colour from its ADR's frontmatter. Dark mode follows the system; the header
  toggle overrides it and is remembered.
- Type: Schibsted Grotesk for text, Source Serif 4 for ledes and quotes, JetBrains Mono for
  labels and code, self-hosted with `font-display: swap` and the main face preloaded.
- Structure from m0n0: numbered runs (`000 / …`), 1px rules, one idea per band, alternating
  bands.
- Copy is first person singular. ry-ops is one person: "I", never "we", "our" or "us".
- Family, not clone: each site keeps the ry-ops frame and draws its own world (proxmox's racks,
  k3s's hexagon pods, Cairn's kraft notebooks, Mr. Robot's hatted robots on a task board).
- A project named after someone else's work is a nod, not a copy: no logos, characters, stills,
  type or catchphrases from it, and a line in the footer that says it isn't affiliated.

## Benchmark checklist

Each new site meets every line, or says in its pull request why a line doesn't apply.

**Brand**
- [ ] The ry-ops mark, copied unchanged from ry-ops.dev (`public/logo-black.svg` in
      fabric-forge/blog), in the header linking to https://ry-ops.dev, in the footer with
      "ry-ops", and on the social card with "ry-ops.dev". Drawn in `currentColor`.
- [ ] The mark is the favicon and (`ry-ops.png`, 512 px) the apple-touch icon and JSON-LD logo.
- [ ] ry-ops is the `Organization` in JSON-LD (`url` https://ry-ops.dev, `logo`, `sameAs`
      GitHub), and the author and publisher of the app, the source code and each page.
- [ ] llms.txt and llms-full.txt name ry-ops and link https://ry-ops.dev.
- [ ] Credit for upstream work (a fork's original author, a bundled font) and a trademark line
      when the project works with someone else's product.

**GitHub stars and sharing**
- [ ] Live star count from `api.github.com/repos/OWNER/REPO`, fetched in the browser with no
      token, cached in localStorage for an hour, in a slot whose width is reserved so nothing
      moves when the number arrives. If the API is unreachable the count is hidden and the
      button still works. Without JavaScript the button shows no empty slot.
- [ ] A "Star on GitHub" button in the header, in the hero and in the share row.
- [ ] Share links as plain intent URLs, nothing loaded until clicked: X, LinkedIn, Bluesky,
      Hacker News, Reddit, Copy link, and the native share sheet where the browser has one.
      No third-party scripts, widgets or trackers anywhere.

**Motion and art**
- [ ] Original SVG art inline in the page, drawn with the page's CSS variables so it follows
      light and dark mode, telling a true story from the README (no invented features or numbers).
- [ ] Where the README has a picture, the scene shows what that picture shows: its words, its
      names, its numbers.
- [ ] Where the product has its own art (covers, icons, stickers), use the product's own files,
      inlined from the source, not a redrawing.
- [ ] The art's default styles are its final frame: with `prefers-reduced-motion`, the pause
      control, no JavaScript, printing, or a still render (the social card), every outcome shows.
- [ ] A separate phone layout of every wide scene, not a scaled-down desktop one.
- [ ] Every story band with a picture in the README gets its own animated scene.
- [ ] Motion has a purpose, plays when its scene comes into view, and a visible "Pause motion"
      control stops all of it and is remembered.

**Answer engines (AEO)**
- [ ] Section headings are the questions people ask; the first paragraph under each answers it.
      Every README section maps to a question, and an unmapped one fails the build.
- [ ] One JSON-LD `@graph` per page with `@id`s that join up: WebSite, Organization, WebPage
      with BreadcrumbList, SoftwareApplication, SoftwareSourceCode, FAQPage and HowTo, plus
      CollectionPage with an ItemList on reference pages.
- [ ] Every FAQ answer, HowTo step and in-page `url` in the JSON-LD is visible on the page.
- [ ] FAQ answers are README passages, word for word, and a test checks each one. Write the
      questions people ask; take the answers from the docs, so the FAQ can't promise more.
- [ ] Copy is taken from the README's own sentences wherever it states a fact.
- [ ] `llms.txt` (short, with links), `llms-full.txt` (everything in one file) and a JSON export
      of the reference data.
- [ ] The WebPage names what it is about (`mentions`), which parts a voice assistant should read
      (`speakable`) and when it changed (`dateModified`); every step-by-step section in the
      README becomes a HowTo.

**Search (SEO)**
- [ ] Unique title and description per page, the description 160 characters or fewer, canonical
      URL, `robots` meta, `theme-color` for light and dark, Open Graph and Twitter tags with a
      1200x630 PNG card and its alt text.
- [ ] `sitemap.xml` with every page and its `lastmod`, `robots.txt` pointing at it, `.nojekyll`,
      a `404.html` marked `noindex` whose links work from any path, and a `site.webmanifest`.
- [ ] Deep links: every section and every reference item has a stable `id`.

**Security**
- [ ] A Content-Security-Policy meta on every page: scripts only from the site plus the hash of
      the one inline theme script, `connect-src` only `api.github.com`, no objects, no frames, no
      forms. A test checks the hash matches the script.

**Quality**
- [ ] Generated from the repository, with a test that fails when the site and the repository
      disagree (version, summary, FAQ, steps, counts, tools, releases, social card stamp, links,
      anchors, links into the repository).
- [ ] Reference pages carry the facts a reader needs to act, from the docs, and a test fails if
      one is missing.
- [ ] The build is reproducible: dates come from git, and a test builds twice and compares.
- [ ] Tests for: no third-party `src`, no iframes, page weight, one inline script, first-person
      copy, meta description length, no leftover Markdown, no placeholders.
- [ ] Accessible: skip link, landmarks, one `h1`, every SVG labelled (`role="img"` with a title
      and desc) or `aria-hidden`, visible focus, tables that stack on phones, nothing conveyed by
      colour alone, text contrast of at least 4.5:1 in both themes, checked by a test.
- [ ] Fast: no framework, CSS inlined, one small deferred script, self-hosted fonts, no external
      requests before first paint.
- [ ] Desktop and phone screenshots in the pull request. Where the session has no browser, say
      so, render the art's still frames instead, and point at the `github-pages` artifact.
- [ ] The Pages workflow runs the tests, builds on pull requests even before Pages is turned on
      (`configure-pages` runs only when deploying), and pins every action to a commit.

**Added by Cairn**
- [ ] Each scene moves once. It plays when it comes into view, then holds its final frame;
      nothing loops (a test fails on `repeatCount="indefinite"` or `infinite` in the CSS), and
      every SMIL animation waits with `begin="indefinite"` until the script starts it.
- [ ] Each moving scene has a Replay button, hidden when motion is off.
- [ ] Where the product has variants a reader would want to try, one object shows them all with
      the product's own data, and a picker switches it (Cairn: one notebook that tries on every
      cover style once, with every printed colorway and kraft edition color one press away, and
      the four papers with their ruling inks).
- [ ] No duplicate `id`s on any page, checked by a test; art drawn twice gets prefixed ids.
- [ ] A releases page from the changelog, with dates from git and an Atom `feed.xml`.
- [ ] A print stylesheet: the bands print as a document, motion off, no controls.
- [ ] The test suite uses the standard library only and runs on every pull request.

**Added by Mr. Robot**
- [ ] Where the project guards something, the page shows the guard working by running the
      project's own code at build time (Mr. Robot: `scope.check` and `scope.enforce` on an
      in-scope and a documentation-only address; `defang` and `fence` on the injection corpus),
      and a test checks the output came from that code.
- [ ] Hostile text is only ever shown defanged. No output file (pages, llms files, JSON, feed)
      carries a live injection marker or a raw payload, checked by running the project's own
      `count_markers` over every file. Write copy that doesn't trip the markers either.
- [ ] A security tool says what it's for before anything else: the README's authorized-use note
      sits above the hero art, opens `llms.txt`, and is the source code's `conditionsOfAccess`
      in JSON-LD. Example targets are the README's own lab box or RFC 5737 addresses.
- [ ] Every README diagram has a scene, and a test checks that a list of the diagram's own words
      is still in the diagram and is in the scene, so the two can't drift.
- [ ] Pickers are keyboard radio groups (`role="radiogroup"`, one checked chip, roving tab
      index, arrow keys, Home and End), with every panel in the page and only the checked one
      showing before the script runs; a test checks the structure.
- [ ] A decision-record page from the project's ADRs, grouped by kind with status and date, and
      the feed is the decision log.
- [ ] A tools page read from the server's code (signatures and docstrings, not the README), with
      the tools that touch a host marked, and a test that every tool is on it and on the landing
      page.
- [ ] FAQ answers may come from any of the project's docs (README, install guide, ADR index),
      still word for word, and a test checks them against those files.
- [ ] Proposed work is labelled as proposed wherever it's drawn (a stamp in the art, a note in
      the band), so the page never sells what isn't built.
- [ ] Stills come from the art itself (`--stills`), so a review has every scene's final frame,
      wide and narrow, even without a browser.
- [ ] Nothing that moves is placed by an SVG `transform` attribute. A CSS animation's transform
      replaces the attribute on the same element, so the element ends its motion at the
      picture's top-left corner (every robot once did, on the live site). Place it with an outer
      group and animate an inner one; that outer group keeps `transform-box:view-box`, or a scale
      turns about its own corner. A test checks both.
- [ ] Keep the Replay button clear of the art: leave room for it at the bottom of each picture,
      wide and narrow, rather than drawing a caption where it sits.
- [ ] Before merging, play every scene in a real browser engine, not only the still renderer:
      librsvg ignores CSS animation, so stills can't show a motion bug. WebKitGTK (Safari's
      engine) installs from the distro's packages and can load the built site under Xvfb.
- [ ] **The footer's about text names Ryan and reads for people who don't write code.** It opens
      "Hi, I'm Ryan", says ry-ops is the name I make things under, says in plain words what the
      project does (and, where someone else makes the product it works with, that they don't make
      this one), and points to ry-ops.dev. No jargon: not "push to main", "drift", "repository",
      "README", "registry", "fork" or "in the open"; "rebuilds itself every time I make a change"
      says the same thing. Say "free" only where the project has an open licence. A test checks the
      name, ry-ops.dev and the banned words. (Carried over from m5stack-lab/Liner.)

## What each site added

**proxmox-mcp-server over m0n0**: the ry-ops mark and ry-ops.dev links, the live star count, Star
buttons and share links; a generated reference page with its own ItemList; HowTo and
BreadcrumbList data, `llms-full.txt` and a JSON export; light and dark mode with a remembered
toggle; inline SVG art with a designed still frame and a site-wide pause; a pull-request build
and a social card checked by tests.

**fortigate-mcp-server**: an animated diagram for every story band with its own phone layout; a
read-only preview on the tool map; four tool kinds on the reference page; MCP resources and
prompts listed from the code; `speakable`, `mentions` and a web manifest; `configure-pages` only
when deploying.

**unifi-mcp-server**: a Content-Security-Policy; README sentences as copy; fork credit and a
trademark line; a settings preview; each tool's HTTP call with a link to the vendor's docs; a
terminal replay parsed from the repository's recorded test; view transitions between pages; a
stdlib-only builder.

**k3s-mcp-server**: FAQ answers checked word for word against the README; reference facts a
reader needs to act; a reproducible build with dates from the last commit; its own identity
inside the family.

**Cairn**:
- The first site for an app rather than an MCP server: it shows the product's own art. The
  covers, stickers and badges are inlined from `src/`, and the cover picker recolors them with the
  app's own rule, so every colorway on the page is one the app ships.
- Scenes taken from the README's pictures (notebook mode, links and search, the Claude session),
  with the same notebooks, notes and lines.
- One-shot motion with a Replay button per scene, as the app's covers move once and hold still.
- A paper picker that shows each paper and ruling ink and the frontmatter that sets it.
- A releases page and an Atom feed from `CHANGELOG.md`, dated from git.
- Merged the four diverged playbooks into this one, and added tests for duplicate ids, text
  contrast in both themes, looping motion, labelled SVG, JSON-LD `url`s that resolve, links into
  the repository, and a README tool table that matches the server's code.
- A build that gives identical files on Python 3.11, 3.12 and 3.13.

**Mr. Robot** (this site, the current benchmark):
- The first site for a security tool. The authorized-use note leads the page, and the trust band
  shows both of the project's guards working, computed by the project's own code at build time.
- The injection corpus through the real `sanitize.py`: markers found, the defanged text and the
  fenced block a robot reads, with a test that nothing undefanged reaches any output.
- A Hat picker with a portrait, posture, authorization and status for each of the eleven ADRs,
  and the Hat constellation with Accepted and Proposed drawn differently (solid and dashed).
- A decision-record page and a tools page generated from `adr/` and the server's code.
- A test that each scene keeps its README diagram's words.
- `art.still()` resolves the page's own CSS for librsvg, so stills and the social card are drawn
  by the same rules as the page.
