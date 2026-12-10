#!/usr/bin/env node
/**
 * Ferrule performance probe.
 *
 * Runs Lighthouse against a URL and returns the metrics Ferrule cares about. Kept
 * separate from probe.js so a design run does not pay for a Lighthouse pass unless it
 * asks for one.
 *
 * Job:   { "url": "...", "form_factor": "mobile"|"desktop", "timeout_ms": 60000 }
 * Out:   { "ok": true, "scores": {...}, "metrics": {...}, "opportunities": [...] }
 *
 * Exit codes: 0 ok, 1 probe failure reported in JSON, 2 bad job.
 */
const readline = require("readline");

function loadLighthouse() {
  try {
    const mod = require("lighthouse");
    // Lighthouse 12 exports the runner as the default of an ES module interop object.
    const lh = typeof mod === "function" ? mod : mod.default;
    if (typeof lh !== "function") return { error: "lighthouse export is not a function" };
    return { lh };
  } catch (e) {
    return { error: "lighthouse is not installed next to this script" };
  }
}

async function run(job) {
  const { lh, error } = loadLighthouse();
  if (error) return { ok: false, reason: error };

  let chrome;
  try {
    chrome = require("chrome-launcher");
  } catch (e) {
    return { ok: false, reason: "chrome-launcher is not installed" };
  }

  const exe = ["/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"].find(
    (p) => require("fs").existsSync(p)
  );

  let launcher;
  try {
    launcher = await chrome.launch({
      chromePath: exe,
      chromeFlags: ["--no-sandbox", "--headless=new", "--disable-dev-shm-usage"],
    });
  } catch (e) {
    return { ok: false, reason: `chrome launch failed: ${String(e.message).split("\n")[0]}` };
  }

  try {
    const result = await lh(job.url, {
      port: launcher.port,
      output: "json",
      logLevel: "error",
      onlyCategories: ["performance", "accessibility", "best-practices", "seo"],
      formFactor: job.form_factor || "mobile",
      screenEmulation:
        job.form_factor === "desktop"
          ? { mobile: false, width: 1440, height: 900, deviceScaleFactor: 1, disabled: false }
          : undefined,
    });
    const audits = result.lhr.audits;
    const metric = (id) => {
      const a = audits[id];
      if (!a) return null;
      return { display: a.displayValue || "", value: a.numericValue };
    };
    const scores = {};
    for (const [k, v] of Object.entries(result.lhr.categories)) scores[k] = v.score;
    const opportunities = Object.values(audits)
      .filter((a) => a.details && a.details.type === "opportunity" && a.numericValue > 0)
      .sort((a, b) => (b.numericValue || 0) - (a.numericValue || 0))
      .slice(0, 8)
      .map((a) => ({ id: a.id, title: a.title, saving_ms: Math.round(a.numericValue || 0) }));
    return {
      ok: true,
      scores,
      metrics: {
        lcp: metric("largest-contentful-paint"),
        cls: metric("cumulative-layout-shift"),
        tbt: metric("total-blocking-time"),
        fcp: metric("first-contentful-paint"),
        si: metric("speed-index"),
        inp: metric("interaction-to-next-paint"),
      },
      opportunities,
    };
  } catch (e) {
    return { ok: false, reason: `lighthouse failed: ${String(e.message).split("\n")[0]}` };
  } finally {
    try {
      launcher.kill();
    } catch (e) {}
  }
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
  process.exitCode = out.ok ? 0 : 1;
  process.stdout.write(JSON.stringify(out) + "\n", () => process.exit(out.ok ? 0 : 1));
});
