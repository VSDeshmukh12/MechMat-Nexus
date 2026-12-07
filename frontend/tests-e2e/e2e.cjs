/* Browser integration test: real built frontend (vite preview :5173) against the REAL FastAPI backend (:8000).
   Degraded / unavailable / offline states are simulated with page.route inside this file only (no app code is mocked).
   Run: node tests-e2e/e2e.cjs   (needs `npm i -D playwright` + `npx playwright install chromium` on your machine) */
const { chromium } = require("playwright");
const path = require("path");
const BASE = process.env.MMN_WEB || "http://127.0.0.1:5173", API = process.env.MMN_API || "http://127.0.0.1:8000";
const OUT = path.resolve(__dirname, "../../docs/screenshots");
let pass = 0, fail = 0; const log = [];
const ok = (name, cond, extra = "") => { (cond ? pass++ : fail++); const l = `${cond ? "PASS" : "FAIL"}  ${name}${extra ? "  — " + extra : ""}`; log.push(l); console.log(l); };
(async () => {
  const browser = await chromium.launch(); const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } }); const page = await ctx.newPage();
  const consoleErrors = []; page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()); }); page.on("pageerror", (e) => consoleErrors.push(String(e)));
  const shot = (n) => page.screenshot({ path: path.join(OUT, n), fullPage: false });
  const full = (n) => page.screenshot({ path: path.join(OUT, n), fullPage: true });
  const health = await (await fetch(API + "/api/health")).json(); const realState = health.status;
  log.push(`Backend health at test time: ${realState}; sklearn ${health.sklearn_runtime_version}`);

  // 1 Dashboard
  await page.goto(BASE + "/"); await page.waitForSelector("[data-testid=chart-family] svg"); await page.waitForSelector("[data-testid=chart-model-r2] svg");
  ok("Dashboard: status pill reflects API", (await page.locator("[data-testid=status-pill]").getAttribute("data-state")) === realState);
  const total = await page.locator("text=Materials").first().locator("xpath=..").innerText();
  const apiTotal = (await (await fetch(API + "/api/materials?page_size=1")).json()).total;
  ok("Dashboard: material count equals API total", total.replace(/,/g, "").includes(String(apiTotal)), `API=${apiTotal}`);
  ok("Dashboard: model table has 6 task rows", (await page.locator("table tbody tr").count()) === 6);
  await page.waitForTimeout(500); await full("01_dashboard.png");

  // 2 Explorer
  await page.goto(BASE + "/explorer"); await page.waitForSelector("[data-testid=materials-table]");
  ok("Explorer: first page has 25 rows", (await page.locator("[data-testid=materials-table] tbody tr").count()) === 25);
  await page.fill("[aria-label='Search materials']", "6061"); await page.waitForTimeout(900);
  const apiSearch = (await (await fetch(API + "/api/materials?q=6061&page_size=1")).json()).total;
  await page.waitForFunction((n) => (document.querySelector("h2")?.textContent || "").replace(/,/g, "").startsWith(n), String(apiSearch), { timeout: 8000 }).catch(() => {});   // M6: wait for the condition, not a fixed sleep
  ok("Explorer: search result count matches API", (await page.locator("h2").first().innerText()).replace(/,/g, "").startsWith(String(apiSearch)), `API=${apiSearch}`);
  await page.fill("[aria-label='Search materials']", ""); await page.selectOption("[aria-label='Family filter']", { index: 1 }); await page.waitForTimeout(800);
  const famName = await page.locator("[aria-label='Family filter'] option:checked").innerText();
  const apiFam = (await (await fetch(API + "/api/materials?page_size=1&family=" + encodeURIComponent(famName))).json()).total;
  ok("Explorer: family filter count matches API", (await page.locator("h2").first().innerText()).startsWith(String(apiFam)), `${famName}=${apiFam}`);
  await page.click("text=Next →"); await page.waitForTimeout(600); ok("Explorer: pagination moves to page 2", (await page.locator("[data-testid=page-indicator]").innerText()).startsWith("Page 2"));
  await page.fill("[aria-label='Search materials']", "zzzzqq"); await page.waitForTimeout(900); ok("Explorer: empty state for no matches", (await page.locator("[data-testid=empty-state]").count()) === 1);
  await page.fill("[aria-label='Search materials']", ""); await page.selectOption("[aria-label='Family filter']", ""); await page.waitForTimeout(700);
  await page.selectOption("[aria-label='Sort by']", "Su"); await page.selectOption("[aria-label='Sort order']", "desc"); await page.waitForTimeout(800);
  const top = await (await fetch(API + "/api/materials?page_size=1&sort_by=Su&order=desc")).json();
  ok("Explorer: sort by Su desc shows API's top material", (await page.locator("[data-testid=materials-table] tbody tr").first().innerText()).includes(top.items[0].name), top.items[0].name);
  await page.locator("[data-testid=materials-table] tbody tr button.text-accent").first().click(); await page.waitForSelector("[data-testid=detail-panel] table");
  ok("Explorer: detail panel opens with Dataset badge", (await page.locator("[data-testid=detail-panel]").innerText()).includes("Dataset value"));
  await page.waitForSelector("[data-testid=chart-ashby] svg", { timeout: 30000 }); await page.waitForTimeout(600); await full("02_explorer.png");

  // 3 Predict
  await page.goto(BASE + "/predict"); await page.waitForSelector("[data-testid=predict-form]");
  ok("Predict: submit disabled until inputs valid", await page.locator("button[type=submit]").isDisabled());
  await page.fill("[aria-label='Su']", "600"); await page.locator("input[type=checkbox]").check(); await page.click("button[type=submit]"); await page.waitForSelector("[data-testid=prediction-result]");
  const shown = await page.locator("[data-testid=predicted-value]").innerText();
  const apiPred = await (await fetch(API + "/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ task: "Sy_from_Su", inputs: { Su: 600 }, family: "Aluminium alloy", heat_treatment_class: "annealed", allow_family_defaults: true }) })).json();
  ok("Predict: displayed value equals API value", shown.includes(Number(apiPred.predicted_value).toLocaleString("en-US", { maximumFractionDigits: 1 })), `${shown} vs ${apiPred.predicted_value}`);
  const rt = await page.locator("[data-testid=prediction-result]").innerText();
  ok("Predict: labelled as estimate, not measurement", /Not a measurement/.test(rt) && /Model estimate/.test(rt));
  ok("Predict: shows warnings + defaulted inputs", (await page.locator("[data-testid=prediction-warnings]").count()) === 1 && /Defaulted inputs/.test(rt));
  await page.waitForTimeout(300); await full("03_predict.png");
  await page.selectOption("[aria-label='Prediction task']", "Su_context_only"); await page.click("button[type=submit]"); await page.waitForTimeout(1200);
  ok("Predict: context-only task is labelled 'Typical Property Estimate'", /Typical Property Estimate/.test(await page.locator("[data-testid=prediction-result]").innerText()));
  await page.selectOption("[aria-label='Prediction task']", "Sy_from_Su"); await page.fill("[aria-label='Su']", "-5");
  ok("Predict: negative input blocked client-side", await page.locator("button[type=submit]").isDisabled());

  // 4 Recommend
  await page.goto(BASE + "/recommend"); await page.waitForSelector("[data-testid=criteria]"); await page.waitForTimeout(500);
  await page.click("text=+ Add constraint"); await page.fill("[aria-label='Constraint 2 max']", "3000"); await page.click("text=+ Add criterion");
  await page.click("text=Find materials"); await page.waitForSelector("[data-testid=ranking]", { timeout: 60000 }); await page.waitForTimeout(1200);
  const body = { criteria: [{ property: "Su", weight: 3 }, { property: "Ro", weight: 2 }, { property: "Sy", weight: 1 }], constraints: [{ property: "Su", min: 400 }, { property: "Ro", max: 3000 }], top_n: 10, sensitivity: true, sensitivity_samples: 300 };
  const apiRec = await (await fetch(API + "/api/recommend", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();
  const firstName = await page.locator("[data-testid=rank-card] h3").first().innerText();
  ok("Recommend: rank-1 material equals API rank-1", firstName === apiRec.ranking[0].name, firstName);
  ok("Recommend: score shown equals API score", (await page.locator("[data-testid=score]").first().innerText()) === apiRec.ranking[0].topsis_score.toFixed(3));
  ok("Recommend: funnel + sensitivity + score chart rendered", (await page.locator("[data-testid=funnel]").count()) === 1 && (await page.locator("[data-testid=sensitivity]").count()) === 1 && (await page.locator("[data-testid=chart-scores] svg").count()) === 1);
  await full("04_recommend.png");
  await page.fill("[aria-label='Constraint 1 min']", "99999"); await page.click("text=Find materials"); await page.waitForTimeout(2500);
  ok("Recommend: impossible constraints -> empty state", (await page.locator("[data-testid=empty-state]").count()) >= 1);
  await page.fill("[aria-label='Constraint 1 min']", "600"); await page.fill("[aria-label='Constraint 1 max']", "300");
  ok("Recommend: min>max blocked client-side", await page.locator("button:has-text('Find materials')").isDisabled());

  // 5 Compare
  await page.goto(BASE + "/explorer"); await page.waitForSelector("[data-testid=materials-table]");
  for (let i = 0; i < 3; i++) await page.locator("button:has-text('+ Compare')").nth(i * 2).click();
  await page.click("nav >> text=Comparison"); await page.waitForSelector("[data-testid=compare-table]"); await page.waitForSelector("[data-testid=chart-radar] svg"); await page.waitForTimeout(500);
  ok("Compare: table shows 3 materials + radar", (await page.locator("[data-testid=compare-table] thead th").count()) === 4);
  await full("05_compare.png");
  await page.locator("[aria-label^='Remove ']").nth(0).click(); await page.locator("[aria-label^='Remove ']").nth(0).click(); await page.waitForTimeout(400);
  ok("Compare: fewer than 2 -> guidance empty state", (await page.locator("[data-testid=empty-state]").count()) === 1);

  // 6 Explain
  await page.goto(BASE + "/explain"); await page.waitForSelector("[data-testid=chart-lofo] svg"); await page.waitForSelector("[data-testid=chart-curve] svg", { timeout: 40000 }); await page.waitForTimeout(500);
  ok("Explain: all-models table lists 6 candidates", (await page.locator("[data-testid=all-models] tbody tr").count()) === 6);
  await page.selectOption("[aria-label='Task']", "Bhn_from_Su"); await page.waitForTimeout(600);
  ok("Explain: switching task updates charts", (await page.locator("[data-testid=chart-importance] svg").count()) === 1);
  await page.selectOption("[aria-label='Task']", "Sy_from_Su"); await page.waitForTimeout(400); await full("06_explain.png");

  // 7 About
  await page.goto(BASE + "/about"); await page.waitForTimeout(1200);
  ok("About: live status from API", (await page.locator("[data-testid=about-status]").innerText()) === realState); await full("07_about.png");

  // Responsive + dark
  const m = await browser.newContext({ viewport: { width: 390, height: 800 } }); const mp = await m.newPage();
  for (const r of ["/", "/explorer", "/predict", "/recommend", "/compare", "/explain", "/about"]) {
    await mp.goto(BASE + r); await mp.waitForTimeout(1500); const sw = await mp.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    ok(`Mobile 390px ${r}: no horizontal page scroll`, sw <= 1, `overflow=${sw}px`);
  }
  await mp.goto(BASE + "/"); await mp.waitForTimeout(1200); await mp.screenshot({ path: path.join(OUT, "08_mobile_dashboard.png") });
  await page.goto(BASE + "/"); await page.waitForTimeout(800); await page.click("[aria-label='Toggle dark mode']"); await page.waitForTimeout(800); await shot("09_dark_dashboard.png");
  ok("Dark mode toggles", await page.evaluate(() => document.documentElement.classList.contains("dark"))); await page.click("[aria-label='Toggle dark mode']");

  // Simulated service states (route interception of the health endpoint only)
  const stateTest = async (name, handler, expectState, shotName) => {
    const p = await ctx.newPage(); await p.route("**/api/health", handler); await p.goto(BASE + "/"); await p.waitForSelector("[data-testid=status-banner]", { timeout: 15000 });
    ok(`State: ${name} banner`, (await p.locator("[data-testid=status-banner]").getAttribute("data-state")) === expectState); if (shotName) { await p.waitForTimeout(500); await p.screenshot({ path: path.join(OUT, shotName) }); } return p;
  };
  const real = health;
  const dp = await stateTest("degraded (sklearn mismatch)", (r) => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ...real, status: "degraded", sklearn_runtime_version: "1.8.0", warnings: ["scikit-learn 1.8.0 is installed but the models were trained with 1.9.1; predictions may differ from the validated results."] }) }), "degraded", "10_state_degraded.png");
  ok("State: degraded banner shows warning text", /trained with 1\.9\.1/.test(await dp.locator("[data-testid=status-banner]").innerText()));
  await stateTest("unavailable (503 body)", (r) => r.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ ...real, status: "unavailable", dataset: { loaded: false, detail: "file missing" }, warnings: ["Dataset not loaded."] }) }), "unavailable", "11_state_unavailable.png");
  const op = await ctx.newPage(); await op.route("http://127.0.0.1:8000/**", (r) => r.abort()); await op.goto(BASE + "/explorer"); await op.waitForSelector("[data-testid=status-banner]", { timeout: 15000 });
  ok("State: API offline banner on Explorer", (await op.locator("[data-testid=status-banner]").getAttribute("data-state")) === "offline");
  ok("State: offline page shows error with retry guidance", /run_api\.ps1/.test(await op.locator("body").innerText())); await op.waitForTimeout(500); await op.screenshot({ path: path.join(OUT, "12_state_offline.png") });
  const ep = await ctx.newPage(); await ep.route(/\/api\/materials\?/, (r) => r.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "Internal error", error_id: "abc123" }) })); await ep.goto(BASE + "/explorer"); await ep.waitForSelector("[data-testid=error-state]");
  ok("State: HTTP 500 shows error state with Retry", (await ep.locator("[data-testid=error-state] button:has-text('Retry')").count()) >= 1);
  ok("No uncaught browser console errors during normal flows", consoleErrors.filter((e) => !/Failed to load resource|net::ERR/.test(e)).length === 0, JSON.stringify(consoleErrors.slice(0, 3)));
  console.log(`\n${pass} passed, ${fail} failed`); require("fs").writeFileSync(path.resolve(__dirname, "E2E_RESULTS.txt"), log.join("\n") + `\n\n${pass} passed, ${fail} failed\n`);
  await browser.close(); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error("E2E crashed:", e); process.exit(2); });
