/* MMN Milestone 6 browser integration test (adds to, and does not replace, tests-e2e/e2e.cjs).
   Real built frontend (vite preview :5173) + REAL FastAPI backends. Failure modes are produced by REAL servers, not hand-written bodies:
     8000 healthy project backend        8101 degraded (registry says other scikit-learn version)
     8102 one model file missing         8103 cleaned dataset missing (HTTP 503)
     8104 healthy copy that this test KILLS while the page is open, then restarts (real offline + recovery)
   The page still calls http://127.0.0.1:8000 (the URL built into the frontend); Playwright only forwards those requests to the chosen
   real server. Servers are prepared by tests_integration/run_m6_stack.sh (see docs/TEST_REPORT.md).
   Run: node tests-e2e/e2e_m6.cjs */
const { chromium } = require("playwright");
const path = require("path");
const { execSync } = require("child_process");
const BASE = process.env.MMN_WEB || "http://127.0.0.1:5173", API = "http://127.0.0.1:8000";
const OUT = path.resolve(__dirname, "../../docs/screenshots");
const VARIANT_DIR = process.env.MMN_VARIANTS, PY = process.env.MMN_PY || "python3";
let pass = 0, fail = 0; const log = [];
const ok = (name, cond, extra = "") => { (cond ? pass++ : fail++); const l = `${cond ? "PASS" : "FAIL"}  ${name}${extra ? "  — " + extra : ""}`; log.push(l); console.log(l); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PAGES = [["/", "Dashboard"], ["/explorer", "Explorer"], ["/predict", "Prediction"], ["/recommend", "Recommend"], ["/compare", "Comparison"], ["/explain", "Explain"], ["/about", "About"]];

// Send every request the page makes to :8000 to another REAL server (port) instead.
const redirectTo = async (pg, port) => pg.route(`${API}/**`, (r) => r.continue({ url: r.request().url().replace(":8000", ":" + port) }));
const startServer = (name, port) => execSync(`cd "${VARIANT_DIR}/${name}" && (nohup ${PY} -m uvicorn mmn_api.main:app --app-dir src --host 127.0.0.1 --port ${port} > /dev/null 2>&1 &) ; sleep 5`);
const killServer = (port) => { try { execSync(`pkill -f "uvicorn mmn_api.main:app --app-dir src --host 127.0.0.1 --port ${port}"`); } catch (e) {} };

(async () => {
  const browser = await chromium.launch(); const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } });
  const errors = []; const track = (p, tag) => { p.on("pageerror", (e) => errors.push(`[${tag}] ${e}`)); };
  const page = await ctx.newPage(); track(page, "main");
  const consoleErrs = []; page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|net::ERR/.test(m.text())) consoleErrs.push(m.text()); });

  // ---------- A. Navigation ----------
  await page.goto(BASE + "/"); await page.waitForSelector("[data-testid=status-pill]");
  for (const [route, label] of PAGES) {
    await page.locator("nav[aria-label=Main] a").filter({ hasText: new RegExp(label, "i") }).first().click(); await page.waitForTimeout(500);
    const u = new URL(page.url()).pathname; const h1 = (await page.locator("main h1").first().innerText().catch(() => "")).trim();
    ok(`Nav: sidebar link '${label}' opens ${route}`, u === route && h1.length > 0, `h1="${h1}"`);
    ok(`Nav: '${label}' link is marked active`, (await page.locator("nav[aria-label=Main] a[aria-current=page]").count()) === 1);
  }
  await page.goto(BASE + "/no-such-page"); await page.waitForTimeout(400);
  ok("Nav: unknown route shows 'Page not found' (no blank page)", /Page not found/.test(await page.locator("main").innerText()));
  await page.goto(BASE + "/explorer"); await page.goto(BASE + "/about"); await page.goBack(); await page.waitForTimeout(300);
  ok("Nav: browser Back works", new URL(page.url()).pathname === "/explorer"); await page.goForward(); await page.waitForTimeout(300);
  ok("Nav: browser Forward works", new URL(page.url()).pathname === "/about");
  for (const r of ["/compare", "/explain", "/recommend"]) { await page.goto(BASE + r); await page.reload(); await page.waitForTimeout(500); ok(`Nav: deep link + reload works on ${r}`, new URL(page.url()).pathname === r && (await page.locator("main h1").count()) >= 1); }

  // ---------- B. State kept across pages / missing data in the UI ----------
  await page.goto(BASE + "/explorer"); await page.waitForSelector("[data-testid=materials-table]");
  await page.locator("button:has-text('+ Compare')").nth(0).click(); await page.locator("button:has-text('+ Compare')").nth(2).click();
  await page.click("nav[aria-label=Main] >> text=Dashboard"); await page.waitForTimeout(400); await page.click("nav[aria-label=Main] >> text=Comparison"); await page.waitForSelector("[data-testid=compare-table]");
  ok("State: compare selection survives navigation to another page and back", (await page.locator("[data-testid=compare-table] thead th").count()) === 3);
  await page.reload(); await page.waitForTimeout(800);
  ok("State: compare selection after full reload is either restored or shows a clear empty state (never a crash)", (await page.locator("[data-testid=compare-table], [data-testid=empty-state]").count()) >= 1);

  // material that has no HV value in the real data: the UI must show 'missing', never 0
  const all = []; { const f = await (await fetch(API + "/api/materials?page_size=200&page=1")).json(); all.push(...f.items); for (let p = 2; p <= f.total_pages; p++) all.push(...(await (await fetch(API + `/api/materials?page_size=200&page=${p}`)).json()).items); }
  const noHV = all.find((m) => m.properties.HV === null && m.properties.Su !== null && m.name.length < 45);
  await page.goto(BASE + "/explorer"); await page.waitForSelector("[data-testid=materials-table]");
  await page.fill("[aria-label='Search materials']", noHV.name); await page.waitForTimeout(1200);
  await page.locator("[data-testid=materials-table] tbody tr button.text-accent").first().click(); await page.waitForSelector("[data-testid=detail-panel] table");
  const rowHV = page.locator("[data-testid=detail-panel] tr", { hasText: /Vickers|HV/ }).first();
  const hvText = (await rowHV.count()) ? (await rowHV.innerText()) : "";
  ok("Missing data: material without HV shows a 'missing/not available' marker, not 0", (await rowHV.count()) === 0 || (!/\b0(\.0)?\s*(HV)?\s*$/.test(hvText.trim()) && /—|n\/a|not available|missing|no value/i.test(hvText)), JSON.stringify(hvText.slice(0, 90)));
  await page.waitForSelector("[data-testid=chart-ashby] svg", { timeout: 30000 }).catch(() => {});
  await page.screenshot({ path: path.join(OUT, "13_missing_data_detail.png") });

  // ---------- C. Button sweep: click every enabled button on every page; nothing may throw ----------
  for (const [route, label] of PAGES) {
    await page.goto(BASE + route); await page.waitForTimeout(1500);
    const n = await page.locator("main button:visible").count(); let clicked = 0;
    for (let i = 0; i < Math.min(n, 40); i++) {
      if (i >= (await page.locator("main button:visible").count())) break;            // buttons can disappear after a click (e.g. Remove)
      const b = page.locator("main button:visible").nth(i); if (!(await b.isEnabled({ timeout: 800 }).catch(() => false))) continue;
      await b.click({ timeout: 1500 }).catch(() => {}); clicked++; await page.waitForTimeout(120);
      if (new URL(page.url()).pathname !== route) { await page.goto(BASE + route); await page.waitForTimeout(600); }
    }
    ok(`Controls: sweep of ${clicked}/${n} buttons on ${label} caused no uncaught error`, errors.length === 0, errors.slice(0, 2).join(" | "));
  }

  // ---------- D. Rapid double submit & slow API ----------
  await page.goto(BASE + "/predict"); await page.waitForSelector("[data-testid=predict-form]"); await page.fill("[aria-label='Su']", "500"); await page.locator("input[type=checkbox]").check();
  await page.dblclick("button[type=submit]"); await page.waitForSelector("[data-testid=prediction-result]");
  ok("Predict: double-click submit shows exactly one result", (await page.locator("[data-testid=prediction-result]").count()) === 1);
  const slow = await ctx.newPage(); track(slow, "slow"); await slow.route(`${API}/api/materials**`, async (r) => { await sleep(2500); r.continue(); });
  await slow.goto(BASE + "/explorer"); await slow.waitForTimeout(700);
  ok("Slow API: Explorer shows a loading indicator while waiting", (await slow.locator("[data-testid=loading], [role=status]").count()) >= 1);
  await slow.waitForSelector("[data-testid=materials-table]", { timeout: 15000 }); ok("Slow API: Explorer finishes loading afterwards", true); await slow.close();

  // ---------- E. REAL degraded / partial / unavailable backends ----------
  if (VARIANT_DIR) {
    const dg = await ctx.newPage(); track(dg, "degraded"); await redirectTo(dg, 8101); await dg.goto(BASE + "/predict"); await dg.waitForSelector("[data-testid=status-banner]", { timeout: 15000 });
    ok("Real degraded server (8101): banner state = degraded", (await dg.locator("[data-testid=status-banner]").getAttribute("data-state")) === "degraded");
    ok("Real degraded server: banner shows the server's own scikit-learn warning", /scikit-learn/.test(await dg.locator("[data-testid=status-banner]").innerText()));
    await dg.fill("[aria-label='Su']", "500"); await dg.locator("input[type=checkbox]").check(); await dg.click("button[type=submit]"); await dg.waitForSelector("[data-testid=prediction-result]", { timeout: 20000 }).catch(() => {});
    ok("Real degraded server: prediction still usable and still labelled an estimate", /Model estimate/.test(await dg.locator("[data-testid=prediction-result]").innerText().catch(() => "")));
    await dg.screenshot({ path: path.join(OUT, "14_real_degraded_predict.png") });
    await dg.goto(BASE + "/explorer"); await dg.waitForSelector("[data-testid=materials-table]"); ok("Real degraded server: Explorer (data only) works normally", (await dg.locator("[data-testid=materials-table] tbody tr").count()) === 25); await dg.close();

    const nm = await ctx.newPage(); track(nm, "nomodel"); await redirectTo(nm, 8102); await nm.goto(BASE + "/predict"); await nm.waitForSelector("[data-testid=predict-form]"); await nm.waitForTimeout(1500);
    ok("Real server with a missing model (8102): banner = degraded", (await nm.locator("[data-testid=status-banner]").getAttribute("data-state")) === "degraded");
    await nm.selectOption("[aria-label='Prediction task']", "Bhn_from_Su"); await nm.waitForTimeout(500);
    ok("Missing model: Predict shows the 'Model not loaded' callout AND blocks submit", /Model not loaded/.test(await nm.locator("main").innerText()) && (await nm.locator("button[type=submit]").isDisabled()));
    ok("Missing model: banner names the missing model and does not blame scikit-learn", /Models not loaded: Bhn_from_Su/.test(await nm.locator("[data-testid=status-banner]").innerText()) && !/Installed scikit-learn/.test(await nm.locator("[data-testid=status-banner]").innerText()));
    await nm.locator("[aria-label='Prediction task']").scrollIntoViewIfNeeded();
    await nm.screenshot({ path: path.join(OUT, "15_real_missing_model.png") });
    await nm.selectOption("[aria-label='Prediction task']", "Sy_from_Su"); await nm.fill("[aria-label='Su']", "500"); await nm.locator("input[type=checkbox]").check(); await nm.click("button[type=submit]");
    ok("Missing model: the other models still work", await nm.waitForSelector("[data-testid=prediction-result]", { timeout: 20000 }).then(() => true).catch(() => false)); await nm.close();

    const nd = await ctx.newPage(); track(nd, "nodata"); await redirectTo(nd, 8103); await nd.goto(BASE + "/explorer"); await nd.waitForSelector("[data-testid=status-banner]", { timeout: 15000 });
    ok("Real server without dataset (8103, HTTP 503): banner = unavailable", (await nd.locator("[data-testid=status-banner]").getAttribute("data-state")) === "unavailable");
    await nd.waitForTimeout(1500); ok("No dataset: Explorer shows an error/empty state, not a blank or crashed page", (await nd.locator("[data-testid=error-state], [data-testid=empty-state]").count()) >= 1);
    await nd.screenshot({ path: path.join(OUT, "16_real_no_dataset.png") });
    for (const r of ["/", "/predict", "/recommend", "/compare", "/explain", "/about"]) { await nd.goto(BASE + r); await nd.waitForTimeout(1200); ok(`No dataset: ${r} renders without crashing`, (await nd.locator("main").innerText()).length > 20); }
    await nd.close();

    // ---------- F. REAL offline: kill the backend while the page is open, then bring it back ----------
    const off = await ctx.newPage(); track(off, "offline"); await redirectTo(off, 8104); await off.goto(BASE + "/explorer"); await off.waitForSelector("[data-testid=materials-table]");
    ok("Before kill: copy backend (8104) serves Explorer", (await off.locator("[data-testid=status-pill]").getAttribute("data-state")) === "ok");
    killServer(8104); await sleep(1500);
    await off.fill("[aria-label='Search materials']", "steel"); await off.waitForTimeout(2500);
    ok("After kill: Explorer shows an error state (no blank page, no crash)", (await off.locator("[data-testid=error-state]").count()) >= 1);
    await off.reload(); await off.waitForSelector("[data-testid=status-banner]", { timeout: 15000 });
    ok("After kill + reload: banner = offline and tells the user how to start the API", (await off.locator("[data-testid=status-banner]").getAttribute("data-state")) === "offline" && /run_api\.ps1/.test(await off.locator("body").innerText()));
    await off.goto(BASE + "/predict"); await off.waitForTimeout(1500); await off.screenshot({ path: path.join(OUT, "17_real_offline_predict.png") });
    ok("Offline: Predict page does not allow a misleading result (no prediction shown)", (await off.locator("[data-testid=prediction-result]").count()) === 0);
    startServer("normal", 8104); await off.goto(BASE + "/explorer"); await off.waitForTimeout(2500);
    ok("Recovery: after restarting the backend a reload shows healthy status again", (await off.locator("[data-testid=status-pill]").getAttribute("data-state")) === "ok" && (await off.locator("[data-testid=materials-table] tbody tr").count()) === 25);
    killServer(8104); await off.close();
  } else { log.push("SKIPPED real degraded/offline sections: MMN_VARIANTS not set"); console.log("SKIPPED real degraded/offline sections (MMN_VARIANTS not set)"); }

  // ---------- G. Mobile menu, theme persistence, console ----------
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }); const mp = await mctx.newPage(); track(mp, "mobile");
  await mp.goto(BASE + "/"); await mp.waitForSelector("[data-testid=status-pill]");
  ok("Mobile 390px: sidebar hidden, menu button visible", (await mp.locator("aside").first().isHidden()) && (await mp.locator("[aria-label='Open menu']").isVisible()));
  for (const [route, label] of PAGES.slice(1)) {
    await mp.click("[aria-label='Open menu']"); await mp.waitForTimeout(250); await mp.locator("aside nav a").filter({ hasText: new RegExp(label, "i") }).last().click(); await mp.waitForTimeout(500);
    ok(`Mobile 390px: menu opens, link '${label}' navigates to ${route} and closes the menu`, new URL(mp.url()).pathname === route && (await mp.locator("div.fixed.inset-0").count()) === 0);
  }
  await mp.goto(BASE + "/predict"); await mp.waitForTimeout(800); await mp.fill("[aria-label='Su']", "500"); await mp.locator("input[type=checkbox]").check(); await mp.click("button[type=submit]"); await mp.waitForSelector("[data-testid=prediction-result]");
  ok("Mobile 390px: prediction works end-to-end and page does not scroll sideways", (await mp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)) <= 0);
  await mp.screenshot({ path: path.join(OUT, "18_mobile_predict.png"), fullPage: true });
  await page.goto(BASE + "/"); await page.waitForTimeout(500); const wasDark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
  await page.click("[aria-label='Toggle dark mode']"); await page.click("nav[aria-label=Main] >> text=Explorer"); await page.waitForTimeout(500);
  ok("Theme: dark/light choice persists when changing page", (await page.evaluate(() => document.documentElement.classList.contains("dark"))) === !wasDark); await page.click("[aria-label='Toggle dark mode']");
  ok("No uncaught page errors anywhere in the M6 run", errors.length === 0, errors.slice(0, 3).join(" | "));
  ok("No console errors (excluding expected network failures) in normal flows", consoleErrs.length === 0, consoleErrs.slice(0, 2).join(" | "));
  console.log(`\n${pass} passed, ${fail} failed`); require("fs").writeFileSync(path.resolve(__dirname, "E2E_M6_RESULTS.txt"), log.join("\n") + `\n\n${pass} passed, ${fail} failed\n`);
  await browser.close(); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error("M6 E2E crashed:", e); process.exit(2); });
