#!/usr/bin/env node
/**
 * Ferrule browser probe.
 *
 * Reads one JSON job on stdin, drives Chromium, writes one JSON result on stdout.
 * It exists because the Python Playwright binding is not always usable (broken driver,
 * missing wheels), while a system Chromium plus playwright-core nearly always is.
 *
 * Job:   { "url": "...", "viewports": [[name,w,h],...], "timeout_ms": 20000 }
 * Out:   { "ok": true, "viewports": {name: {...}}, "console": [...], "failed": [...] }
 *
 * Exit codes: 0 ok, 1 probe failure (reported in JSON), 2 bad job.
 */
const readline = require("readline");

function chromiumLauncher() {
  let core;
  try {
    core = require("playwright-core");
  } catch (e) {
    return { error: "playwright-core is not installed next to this script" };
  }
  return { core };
}

const PROBE = () => {
  const cw = document.documentElement.clientWidth;
  const overflowing = [...document.querySelectorAll("body *")]
    .filter((el) => {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || getComputedStyle(el).position === "fixed") return false;
      return r.right > cw + 1 || r.left < -1;
    })
    .slice(0, 20)
    .map((el) => ({
      tag: el.tagName.toLowerCase(),
      cls: String(el.className || "").slice(0, 60),
      right: Math.round(el.getBoundingClientRect().right),
    }));

  const textNodes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  let node;
  while ((node = walker.nextNode()) && textNodes.length < 120) {
    const t = (node.textContent || "").trim();
    if (t.length < 2) continue;
    const el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.opacity) < 0.05) continue;
    // Resolve the effective backdrop: the nearest ancestor with a non-transparent
    // background. Computed style never inherits background-color, so without this
    // almost every pair is unmeasurable.
    let bg = "rgba(0, 0, 0, 0)";
    let probe = el;
    let depth = 0;
    while (probe && depth < 24) {
      const pcs = getComputedStyle(probe);
      if (pcs.backgroundColor && !/rgba?\([^)]*,\s*0\)$/.test(pcs.backgroundColor)) {
        bg = pcs.backgroundColor;
        break;
      }
      probe = probe.parentElement;
      depth++;
    }
    // A background image or gradient beats any solid colour underneath it.
    if (probe) {
      const pcs = getComputedStyle(probe);
      if (pcs.backgroundImage && pcs.backgroundImage !== "none") bg = "image";
    }
    textNodes.push({
      text: t.slice(0, 40),
      color: cs.color,
      background: bg,
      backdrop: probe ? probe.tagName.toLowerCase() : "none",
      size: parseFloat(cs.fontSize),
      tag: el.tagName.toLowerCase(),
    });
  }

  const fonts = performance
    .getEntriesByType("resource")
    .filter((e) => /woff2?|ttf|otf/.test(e.name))
    .map((e) => e.name.split("/").pop());

  return {
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: cw,
    overflowing,
    textNodes,
    fontResources: fonts,
    headings: [...document.querySelectorAll("h1,h2,h3,h4,h5,h6")].map((h) => h.tagName.toLowerCase()),
    landmarks: {
      main: document.querySelectorAll("main").length,
      nav: document.querySelectorAll("nav").length,
      header: document.querySelectorAll("header").length,
      footer: document.querySelectorAll("footer").length,
    },
    lang: document.documentElement.lang || "",
    title: document.title || "",
  };
};

async function run(job) {
  const { core, error } = chromiumLauncher();
  if (error) return { ok: false, reason: error };
  const exe = ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"].find(
    (p) => require("fs").existsSync(p)
  );
  const launchOpts = { args: ["--no-sandbox", "--disable-dev-shm-usage"] };
  if (exe) launchOpts.executablePath = exe;

  let browser;
  try {
    browser = await core.chromium.launch(launchOpts);
  } catch (e) {
    return { ok: false, reason: `launch failed: ${e.message.split("\n")[0]}` };
  }
  const viewports = {};
  const consoleErrors = [];
  const failed = [];
  try {
    for (const [name, w, h] of job.viewports) {
      const ctx = await browser.newContext({
        viewport: { width: w, height: h },
        reducedMotion: "reduce",
      });
      const page = await ctx.newPage();
      page.on("console", (m) => {
        if (m.type() === "error") consoleErrors.push(m.text());
      });
      page.on("pageerror", (e) => consoleErrors.push(String(e)));
      page.on("requestfailed", (r) =>
        failed.push({ url: r.url(), error: (r.failure() || {}).errorText || "failed" })
      );
      try {
        await page.goto(job.url, { waitUntil: "networkidle", timeout: job.timeout_ms || 20000 });
        viewports[name] = await page.evaluate(PROBE);
        viewports[name].focusWalk = await keyboardWalk(page);
        if (job.axe && !viewports.__axe) {
          viewports.__axe = await runAxe(page);
        }
      } catch (e) {
        viewports[name] = { error: `${e.name}: ${String(e.message).split("\n")[0]}` };
      }
      await ctx.close();
    }
  } finally {
    await browser.close();
  }
  const axe = viewports.__axe || null;
  delete viewports.__axe;
  return { ok: true, viewports, axe, console: [...new Set(consoleErrors)], failed };
}

async function runAxe(page) {
  const fs = require("fs");
  const path = require("path");
  let src;
  try {
    src = fs.readFileSync(path.join(__dirname, "node_modules", "axe-core", "axe.min.js"), "utf8");
  } catch (e) {
    return { available: false, reason: "axe-core is not installed", violations: [] };
  }
  try {
    await page.addScriptTag({ content: src });
    const result = await page.evaluate(async () => {
      const r = await window.axe.run(document, {
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
        resultTypes: ["violations"],
      });
      return r.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        help: v.help,
        nodes: v.nodes.length,
        targets: v.nodes.slice(0, 3).map((n) => n.target.join(" ")),
      }));
    });
    return { available: true, version: window_axe_version, violations: result };
  } catch (e) {
    return { available: false, reason: `axe failed: ${String(e.message).split("\n")[0]}`, violations: [] };
  }
}

const window_axe_version = "4.10.2";

async function keyboardWalk(page, limit = 40) {
  const stops = [];
  await page.evaluate(() => {
    if (document.body) document.body.focus();
  });
  for (let i = 0; i < limit; i++) {
    await page.keyboard.press("Tab");
    const s = await page.evaluate(() => {
      const e = document.activeElement;
      if (!e || e === document.body) return null;
      const cs = getComputedStyle(e);
      return {
        tag: e.tagName.toLowerCase(),
        name: (e.getAttribute("aria-label") || e.textContent || e.id || "").trim().slice(0, 40),
        focusVisible: e.matches(":focus-visible"),
        outline: `${cs.outlineStyle} ${cs.outlineWidth}`,
        outlineVisible: cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0,
      };
    });
    if (!s) break;
    if (stops.length && s.name === stops[0].name && s.tag === stops[0].tag) break; // wrapped
    stops.push(s);
  }
  return stops;
}

const rl = readline.createInterface({ input: process.stdin });
const chunks = [];
rl.on("line", (l) => chunks.push(l));
rl.on("close", async () => {
  let job;
  try {
    job = JSON.parse(chunks.join("\n"));
  } catch (e) {
    process.stdout.write(JSON.stringify({ ok: false, reason: "bad job JSON" }) + "\n");
    process.exit(2);
  }
  const out = await run(job);
  // process.exit() truncates pending writes to a pipe, which cuts large JSON payloads
  // mid-object. Set the exit code and let stdout drain naturally.
  process.exitCode = out.ok ? 0 : 1;
  process.stdout.write(JSON.stringify(out) + "\n", () => process.exit(out.ok ? 0 : 1));
});
