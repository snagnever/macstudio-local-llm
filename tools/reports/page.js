// The theme button and the contents of a page of the standard. page.py writes this file at the end of the page.
(() => {
  const root = document.documentElement, button = document.querySelector(".pg-theme");
  const system = matchMedia("(prefers-color-scheme:dark)");
  const dark = () => (root.dataset.theme || (system.matches ? "dark" : "light")) === "dark";
  const name = () => { button.textContent = dark() ? "Light theme" : "Dark theme"; };
  button.addEventListener("click", () => {
    root.dataset.theme = dark() ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch (e) { /* the choice holds for this page only */ }
    name();
  });
  system.addEventListener("change", name);
  name();

  const toc = document.querySelector(".pg-toc");
  if (!toc) return;
  const now = toc.querySelector(".pg-now"), tabs = toc.querySelector(".pg-tabs"), list = toc.querySelector(".pg-list");
  const label = now.querySelector("b"), narrow = matchMedia("(max-width:1039.98px)"), links = [...toc.querySelectorAll("a")];
  const parts = links.map(a => document.getElementById(a.hash.slice(1)));
  let current = -1, shown = 0, width = 0; // shown: how many names are side by side in the bar
  let held = -1; // held: the section of the last click, until the reader scrolls by hand
  const open = on => { toc.classList.toggle("open", on); now.setAttribute("aria-expanded", on); };
  const more = n => `${n} more`;
  /* Put in the bar as many names as fit, from the first, and leave the others in the list of the button. */
  function fit() {
    if (innerWidth === width) return; // the bars of a phone change only the height
    width = innerWidth;
    open(false);
    shown = 0;
    toc.classList.toggle("tabs", narrow.matches);
    if (narrow.matches) {
      now.hidden = false;
      tabs.append(...links);
      const size = e => e.getBoundingClientRect().width, gap = parseFloat(getComputedStyle(tabs).columnGap);
      const names = links.map(size), arrow = size(now) - size(label);
      label.textContent = more(links.length);
      const least = size(label);
      // The button shows the name of the current section when the list has it, so it needs room for the longest one.
      const needs = n => names.slice(0, n).reduce((sum, w) => sum + w + gap, 0)
        + (n < links.length ? Math.max(least, ...names.slice(n)) + arrow : -gap);
      shown = links.length;
      while (shown && needs(shown) > size(toc)) shown--;
      if (shown < 2) shown = 0;
      toc.classList.toggle("tabs", shown > 0);
    }
    now.hidden = shown === links.length;
    list.append(...links.slice(shown));
    tabs.replaceChildren(...links.slice(0, shown));
    current = -1;
    follow();
  }
  function follow() {
    toc.classList.toggle("stuck", toc.getBoundingClientRect().top <= 0 && scrollY > 0);
    let i = held;
    if (i < 0) {
      i = Math.max(0, parts.findLastIndex(p => p && p.getBoundingClientRect().top < 150));
      if (scrollY > 0 && scrollY + innerHeight >= root.scrollHeight - 4) i = links.length - 1;
    }
    if (i === current) return;
    current = i;
    links.forEach((a, k) => k === i ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
    label.textContent = i < shown ? more(links.length - shown) : links[i].textContent;
    now.classList.toggle("here", i >= shown);
    now.querySelector("small").textContent = `${i + 1} of ${links.length}`;
    toc.style.setProperty("--done", (i + 1) / links.length);
  }
  now.addEventListener("click", () => open(!toc.classList.contains("open")));
  toc.addEventListener("click", e => {
    const i = links.indexOf(e.target.closest("a"));
    if (i < 0) return;
    held = i;
    root.classList.add("smooth");
    open(false);
    follow();
  });
  document.addEventListener("click", e => { if (!toc.contains(e.target)) open(false); });
  addEventListener("keydown", e => {
    if (e.key !== "Escape" || !toc.classList.contains("open")) return;
    open(false);
    now.focus();
  });
  for (const type of ["wheel", "touchmove", "keydown", "pointerdown"])
    addEventListener(type, () => { held = -1; root.classList.remove("smooth"); }, { passive: true });
  addEventListener("scroll", follow, { passive: true });
  addEventListener("resize", () => { fit(); follow(); });
  // The names have another width when the font of the page replaces the one of the system.
  document.fonts.addEventListener("loadingdone", () => { width = 0; fit(); });
  fit();
})();
