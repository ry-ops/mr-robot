// Mr. Robot's site. Small, dependency-free and optional: every page reads in full without it, and
// every picture shows its final frame until this script decides to play it.
(() => {
  const d = document, root = d.documentElement;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ANIMS = "animate,animateTransform,animateMotion,set";

  // Light / dark toggle. The inline script in <head> applied a saved choice before paint.
  const t = d.querySelector(".toggle");
  if (t) {
    const dark = () => root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const label = () => t.setAttribute("aria-pressed", String(dark()));
    label();
    t.addEventListener("click", () => {
      root.dataset.theme = dark() ? "light" : "dark";
      try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
      label();
    });
  }

  // Scenes move once: when one scrolls into view it plays, then holds its
  // final frame. Without IntersectionObserver, or with reduced motion, nothing is armed and every
  // scene simply shows that final frame.
  const still = () => root.classList.contains("still");
  const outer = el => [...el.querySelectorAll("svg")].filter(s => !s.ownerSVGElement);
  const snap = el => outer(el).forEach(s => { try { s.setCurrentTime(1e4); } catch (e) {} });
  const play = s => {
    if (reduce || still()) return;
    s.classList.remove("play");
    void s.getBoundingClientRect();
    s.classList.add("play");
    outer(s).forEach(svg => { try { svg.setCurrentTime(0); } catch (e) {} });
    s.querySelectorAll(ANIMS).forEach(a => { try { a.beginElement(); } catch (e) {} });
  };
  const scenes = [...d.querySelectorAll("[data-scene]")];
  const armed = !reduce && "IntersectionObserver" in window;
  if (armed) {
    root.classList.add("armed");
    scenes.forEach(s => {
      if (s.dataset.scene === "quiet") return;
      const c = d.createElement("div");
      c.className = "ctl";
      const b = d.createElement("button");
      b.type = "button"; b.textContent = "Replay";
      b.setAttribute("aria-label", "Replay this picture");
      b.addEventListener("click", () => play(s));
      c.appendChild(b);
      s.appendChild(c);
    });
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      io.unobserve(e.target);
      play(e.target);
      if (!reduce && !still()) e.target.dispatchEvent(new Event("scene:play"));
    }), { threshold: 0.3 });
    scenes.forEach(s => io.observe(s));
  }

  // Counters in the facts row run once.
  const count = el => {
    const end = +el.dataset.count;
    if (reduce || still() || !end) { el.textContent = end; return; }
    const t0 = performance.now(), ms = 1100;
    const step = now => {
      const k = Math.min(1, (now - t0) / ms);
      el.textContent = Math.round(end * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  if (armed) {
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { io.unobserve(e.target); count(e.target); }
    }));
    d.querySelectorAll("[data-count]").forEach(el => io.observe(el));
  }

  // Pause motion, saved for the next visit. Pausing snaps every picture to its final frame.
  const mo = d.querySelector(".motion");
  if (mo) {
    const sync = () => {
      const off = still();
      mo.setAttribute("aria-pressed", String(off));
      mo.textContent = off ? "Play motion" : "Pause motion";
    };
    sync();
    mo.addEventListener("click", () => {
      root.classList.toggle("still");
      if (still()) scenes.forEach(snap);
      try { localStorage.setItem("motion", still() ? "off" : "on"); } catch (e) {}
      sync();
    });
  }
  // Print every picture as its final frame.
  let wasStill = false;
  addEventListener("beforeprint", () => { wasStill = still(); root.classList.add("still"); scenes.forEach(snap); });
  addEventListener("afterprint", () => { if (!wasStill) root.classList.remove("still"); });

  // Pickers: a radio group of chips that swaps which panel shows. Every panel keeps its place in
  // one grid cell, so switching never moves the page. Arrow keys move the choice, as a radio
  // group's do, and the chosen panel's picture plays its arrival again.
  d.querySelectorAll("[data-picker]").forEach(fig => {
    const chips = [...fig.querySelectorAll('[role="radio"]')];
    const panels = [...fig.querySelectorAll("[data-panel]")];
    const pick = (b, focus) => {
      chips.forEach(c => {
        const on = c === b;
        c.setAttribute("aria-checked", String(on));
        c.tabIndex = on ? 0 : -1;
      });
      panels.forEach(p => {
        const off = p.dataset.panel !== b.dataset.pick;
        p.classList.toggle("off", off);
        p.inert = off;
      });
      if (focus) b.focus();
      const live = panels.find(p => p.dataset.panel === b.dataset.pick);
      if (live && live.matches("[data-scene]")) play(live);
    };
    chips.forEach((b, i) => {
      b.addEventListener("click", () => pick(b, false));
      b.addEventListener("keydown", e => {
        const k = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        const to = e.key === "Home" ? 0 : e.key === "End" ? chips.length - 1 : k ? (i + k + chips.length) % chips.length : -1;
        if (to < 0) return;
        e.preventDefault();
        pick(chips[to], true);
      });
    });
  });

  // Copy buttons on code blocks.
  if (navigator.clipboard) d.querySelectorAll("pre:not(.yml)").forEach(pre => {
    const b = d.createElement("button");
    b.className = "copy"; b.type = "button"; b.textContent = "Copy";
    b.addEventListener("click", () => navigator.clipboard.writeText((pre.querySelector("code") || pre).textContent).then(() => {
      b.textContent = "Copied"; setTimeout(() => { b.textContent = "Copy"; }, 1600);
    }));
    pre.appendChild(b);
  });

  // Live star count: public GitHub API, no token, cached for an hour. The number has a reserved
  // slot, so nothing moves when it arrives; if the API is unreachable the buttons just say Star.
  const starEls = d.querySelectorAll("[data-stars]");
  if (starEls.length) {
    const repo = starEls[0].dataset.stars, key = "stars:" + repo;
    const fmt = n => n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, "") + "k" : String(n);
    const show = n => starEls.forEach(el => {
      el.textContent = fmt(n);
      el.setAttribute("aria-label", `${n.toLocaleString("en-US")} stars`);
    });
    let cached = null;
    try { cached = JSON.parse(localStorage.getItem(key) || "null"); } catch (e) {}
    if (cached && typeof cached.n === "number") show(cached.n);
    if (!cached || Date.now() - cached.t > 36e5) {
      fetch("https://api.github.com/repos/" + repo, { headers: { Accept: "application/vnd.github+json" } })
        .then(r => r.ok ? r.json() : Promise.reject(r.status))
        .then(j => {
          if (typeof j.stargazers_count !== "number") return;
          show(j.stargazers_count);
          try { localStorage.setItem(key, JSON.stringify({ n: j.stargazers_count, t: Date.now() })); } catch (e) {}
        })
        .catch(() => { if (!cached) root.classList.add("nostars"); });
    }
  }

  // Share: the native share sheet where the browser has one, and copy link everywhere.
  if (navigator.share) root.classList.add("can-share");
  d.querySelectorAll(".share .native").forEach(b => b.addEventListener("click", () => {
    navigator.share({ title: d.title, url: b.dataset.url }).catch(() => {});
  }));
  d.querySelectorAll(".share .copylink").forEach(b => b.addEventListener("click", () => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(b.dataset.url).then(() => {
      b.textContent = "Link copied"; setTimeout(() => { b.textContent = "Copy link"; }, 1600);
    });
  }));
})();
