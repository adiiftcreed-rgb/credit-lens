/* CreditLens analytics engine — single source of truth for every ratio, score and flag.
   Runs in the browser (window.CreditLens) and in Node (module.exports) so the dashboard,
   the tests and the Excel cross-check all use identical logic.
   Inputs: Screener.in-style consolidated annual arrays (Rs crore). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CreditLens = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const CAP = 99;
  const div = (a, b) => (a == null || b == null || b === 0 ? null : a / b);
  const avg2 = (a, b) => (a == null || b == null ? a : (a + b) / 2);
  const lin = (x, bad, good) => {           // 0 at "bad", 100 at "good", clamped
    if (x == null || !isFinite(x)) return null;
    const t = (x - bad) / (good - bad);
    return Math.max(0, Math.min(100, t * 100));
  };
  const mean = (xs) => { const v = xs.filter((x) => x != null && isFinite(x)); return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null; };
  const sum = (xs) => xs.reduce((s, x) => s + (x || 0), 0);
  const std = (xs) => { const m = mean(xs); const v = xs.filter((x) => x != null); return v.length > 1 ? Math.sqrt(v.reduce((s, x) => s + (x - m) ** 2, 0) / (v.length - 1)) : null; };
  const median = (xs) => { const v = xs.filter((x) => x != null && isFinite(x)).sort((a, b) => a - b); if (!v.length) return null; const m = Math.floor(v.length / 2); return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2; };
  const cagr = (a, b, n) => (a > 0 && b > 0 ? Math.pow(b / a, 1 / n) - 1 : null);

  /* Score weights and thresholds — documented in the report and the workbook "Method" sheet */
  const WEIGHTS = { debtService: 25, cashQuality: 20, leverageTrend: 15, distress: 15, forensic: 15, operating: 10 };
  const BANDS = [
    { min: 75, label: "Low risk", color: "green", action: "Approve", detail: "Approve at requested limit; standard covenants; annual review." },
    { min: 60, label: "Moderate risk", color: "yellow", action: "Approve with covenants", detail: "Approve; add leverage (Debt/EBITDA) and interest-cover covenants; half-yearly review." },
    { min: 45, label: "Elevated risk", color: "orange", action: "Reduce / monitor closely", detail: "Cap or reduce exposure, seek security or shorter tenor; quarterly monitoring of triggers." },
    { min: -1, label: "High risk", color: "red", action: "Decline / escalate", detail: "Do not extend new exposure without credit-committee escalation and full forensic review." },
  ];
  const band = (s) => BANDS.find((b) => s >= b.min);

  /* ---------- 1. Year-by-year ratios ---------- */
  function yearMetrics(a, i) {
    const g = (k, j = i) => (j < 0 ? null : a[k][j]);
    const equity = g("equity_capital") + g("reserves");
    const equityP = i > 0 ? g("equity_capital", i - 1) + g("reserves", i - 1) : null;
    const ta = g("total_assets"), taP = g("total_assets", i - 1);
    const ebit = g("pbt") + g("interest");            // reported EBIT (incl. other income)
    const ebitCore = g("ebitda") - g("depreciation");  // core operating EBIT, used for ROCE and Z''
    const capEmp = equity + g("borrowings");
    const capEmpP = i > 0 ? equityP + g("borrowings", i - 1) : null;
    const m = {
      equity, ebit, ebitCore,
      opm: div(g("ebitda"), g("sales")),
      npm: div(g("net_profit"), g("sales")),
      icr: g("interest") > 0 ? Math.min(CAP, g("ebitda") / g("interest")) : CAP,
      ebitIcr: g("interest") > 0 ? Math.min(CAP, ebit / g("interest")) : CAP,
      debtEbitda: g("ebitda") > 0 ? g("borrowings") / g("ebitda") : CAP,
      de: div(g("borrowings"), equity),
      cfoDebt: g("borrowings") > 0 ? g("cfo") / g("borrowings") : 9.99,
      cfoEbitda: div(g("cfo"), g("ebitda")),
      fcfNp: div(g("fcf"), g("net_profit")),
      accruals: div(g("net_profit") - g("cfo"), avg2(ta, taP)),
      roa: div(g("net_profit"), avg2(ta, taP)),
      roce: div(ebitCore, avg2(capEmp, capEmpP)),
      costOfDebt: div(g("interest"), avg2(g("borrowings"), g("borrowings", i - 1))),
      otherIncShare: g("pbt") > 0 ? g("other_income") / g("pbt") : null,
      taxPct: g("tax_pct") == null ? null : g("tax_pct") / 100,
      depRate: div(g("depreciation"), g("depreciation") + g("fixed_assets")),
      cwipShare: div(g("cwip"), g("cwip") + g("fixed_assets")),
      assetTurn: div(g("sales"), avg2(ta, taP)),
      wcProxy: g("other_assets") - g("other_liabilities"),
      currentProxy: div(g("other_assets"), g("other_liabilities")),
      leverage: div(g("borrowings"), ta),
      totLev: div(g("borrowings") + g("other_liabilities"), ta),
      debtorDays: g("debtor_days"), inventoryDays: g("inventory_days"),
    };
    m.spread = m.roce != null && m.costOfDebt != null ? m.roce - m.costOfDebt : m.roce;
    // Altman Z''-EM (emerging-market, non-manufacturer form). X1 uses Other Assets − Other Liabilities
    // as a working-capital proxy because the source does not split current items (disclosed limitation).
    const X1 = m.wcProxy / ta, X2 = g("reserves") / ta, X3 = ebitCore / ta, X4 = equity / (g("borrowings") + g("other_liabilities"));
    m.z = 3.25 + 6.56 * X1 + 3.26 * X2 + 6.72 * X3 + 1.05 * X4;
    m.zParts = { X1, X2, X3, X4 };
    m.zZone = m.z > 5.85 ? "Safe" : m.z >= 4.35 ? "Grey" : "Distress";
    return m;
  }

  /* ---------- 2. Piotroski F-score (9 binary tests) ---------- */
  function piotroski(a, M, i) {
    if (i < 1) return null;
    const c = M[i], p = M[i - 1];
    const eqG = a.equity_capital[i] / a.equity_capital[i - 1] - 1;
    const tests = [
      ["ROA positive", c.roa > 0],
      ["Operating cash flow positive", a.cfo[i] > 0],
      ["ROA improving", c.roa > p.roa],
      ["Cash flow exceeds profit (low accruals)", a.cfo[i] > a.net_profit[i]],
      ["Leverage falling", c.leverage <= p.leverage],
      ["Liquidity proxy improving", c.currentProxy > p.currentProxy],
      ["No equity dilution (bonus issues excluded)", !(eqG > 0.01 && eqG < 0.95)],
      ["Operating margin improving", c.opm > p.opm],
      ["Asset turnover improving", c.assetTurn > p.assetTurn],
    ];
    return { score: tests.filter((t) => t[1]).length, tests: tests.map(([name, pass]) => ({ name, pass: !!pass })) };
  }

  /* ---------- 3. Beneish M-score (partial: AQI and SGAI held at 1, GMI proxied by operating margin) ---------- */
  function beneish(a, M, i) {
    if (i < 1) return null;
    const c = M[i], p = M[i - 1];
    const DSRI = c.debtorDays != null && p.debtorDays ? c.debtorDays / p.debtorDays : 1;
    const GMI = p.opm > 0 && c.opm > 0 ? p.opm / c.opm : 1;
    const AQI = 1, SGAI = 1;
    const SGI = a.sales[i] / a.sales[i - 1];
    const DEPI = c.depRate ? p.depRate / c.depRate : 1;
    const LVGI = c.totLev / p.totLev;
    const TATA = (a.net_profit[i] - a.cfo[i]) / a.total_assets[i];
    const m = -4.84 + 0.92 * DSRI + 0.528 * GMI + 0.404 * AQI + 0.892 * SGI + 0.115 * DEPI - 0.172 * SGAI + 4.679 * TATA - 0.327 * LVGI;
    return { m, parts: { DSRI, GMI, AQI, SGI, DEPI, SGAI, LVGI, TATA },
      zone: m > -1.78 ? "Likely manipulator" : m > -2.22 ? "Watch" : "Unlikely" };
  }

  /* ---------- 4. Forensic red flags ---------- */
  function redFlags(a, M, i, B) {
    const f = [];
    const add = (id, w, title, evidence) => f.push({ id, weight: w, severity: w >= 2 ? "High" : "Medium", title, evidence });
    const r = (x, d = 1) => (x == null ? "n/a" : (x * 100).toFixed(d) + "%");
    const n0 = (x) => Math.round(x).toLocaleString("en-IN");
    const c = M[i], p = M[i - 1], pp = M[i - 2];
    if (i >= 2) {
      const cfo3 = sum([a.cfo[i], a.cfo[i - 1], a.cfo[i - 2]]), np3 = sum([a.net_profit[i], a.net_profit[i - 1], a.net_profit[i - 2]]);
      if (np3 > 0 && cfo3 < np3) add("F1", 2, "Profits not backed by cash", `3-yr CFO Rs ${n0(cfo3)} cr vs 3-yr PAT Rs ${n0(np3)} cr`);
      const fcf3 = [a.fcf[i], a.fcf[i - 1], a.fcf[i - 2]], negs = fcf3.filter((x) => x < 0).length;
      if (negs === 3 && sum(fcf3) < -0.1 * a.total_assets[i]) add("F6", 2, "Persistent cash burn", `FCF negative in all of last 3 yrs; cumulative Rs ${n0(sum(fcf3))} cr (${r(sum(fcf3) / a.total_assets[i])} of assets)`);
      else if (negs >= 2) add("F6", 1, "Recurring negative free cash flow", `FCF negative in ${negs} of last 3 yrs`);
      if (pp && pp.icr < CAP && c.icr < pp.icr * 0.7) add("F12", 1, "Interest cover deteriorating", `EBITDA/interest ${pp.icr.toFixed(1)}x → ${c.icr.toFixed(1)}x over 2 yrs`);
    }
    if (i >= 3) {
      const dg = cagr(a.borrowings[i - 3], a.borrowings[i], 3), eg = cagr(a.ebitda[i - 3], a.ebitda[i], 3);
      if (dg != null && eg != null && dg - eg > 0.10) add("F5", 2, "Debt growing faster than earnings", `3-yr borrowings CAGR ${r(dg)} vs EBITDA CAGR ${r(eg)}`);
    }
    if (c.debtorDays != null && p.debtorDays) {
      const ch = c.debtorDays / p.debtorDays - 1;
      if (B && B.parts.DSRI > 1.465) add("F2", 2, "Receivables surging relative to sales", `Debtor days ${p.debtorDays} → ${c.debtorDays} (DSRI ${B.parts.DSRI.toFixed(2)})`);
      else if (ch > 0.15 && c.debtorDays - p.debtorDays >= 5) add("F2", 1, "Receivables growing faster than revenue", `Debtor days ${p.debtorDays} → ${c.debtorDays}`);
    }
    if (c.inventoryDays != null && p.inventoryDays && c.inventoryDays / p.inventoryDays - 1 > 0.2 && c.inventoryDays - p.inventoryDays >= 10)
      add("F3", 1, "Inventory build-up", `Inventory days ${p.inventoryDays} → ${c.inventoryDays}`);
    if (c.otherIncShare != null && c.otherIncShare > 0.25)
      add("F4", c.otherIncShare > 0.4 ? 2 : 1, "Profit reliant on other income", `Other income is ${r(c.otherIncShare)} of PBT`);
    if (c.cwipShare > 0.25) add("F7", 1, "Large capital work-in-progress", `CWIP is ${r(c.cwipShare)} of gross block; returns not yet earning`);
    if (a.pbt[i] > 0 && c.taxPct != null && (c.taxPct < 0.15 || c.taxPct > 0.45)) add("F8", 1, "Unusual effective tax rate", `Effective tax ${r(c.taxPct, 0)} (normal band 15–45%)`);
    const eqG = a.equity_capital[i] / a.equity_capital[i - 1] - 1;
    if (eqG > 0.01 && eqG < 0.95) add("F9", 1, "Fresh equity issued", `Share capital up ${r(eqG)} (not a bonus issue)`);
    if (B && B.parts.DEPI > 1.077 && c.depRate < p.depRate) add("F10", 1, "Depreciation rate slowed", `Depreciation/(dep+fixed assets) ${r(p.depRate)} → ${r(c.depRate)}`);
    if (c.accruals > 0.05) add("F11", c.accruals > 0.1 ? 2 : 1, "High accruals", `(PAT − CFO)/avg assets = ${r(c.accruals)}`);
    if (B && B.m > -2.22) add("F13", B.m > -1.78 ? 2 : 1, "Beneish screen elevated", `Partial M-score ${B.m.toFixed(2)} (threshold −1.78; watch −2.22)`);
    if (c.opm > p.opm && c.cfoEbitda != null && p.cfoEbitda != null && p.cfoEbitda - c.cfoEbitda > 0.15)
      add("F14", 1, "Margins up but cash conversion down", `OPM ${r(p.opm)} → ${r(c.opm)} while CFO/EBITDA ${r(p.cfoEbitda, 0)} → ${r(c.cfoEbitda, 0)}`);
    return f;
  }

  /* ---------- 5. Credit Early-Warning & Integrity Score (CEWIS) ---------- */
  function cewis(a, M, i, flags, B) {
    if (i < 3) return null;
    const c = M[i];
    const cfo3 = sum([a.cfo[i], a.cfo[i - 1], a.cfo[i - 2]]);
    // post-tax EBITDA: CFO is after tax, so compare like with like (tax = PBT x effective rate, floored at 0)
    const taxAmt = (j) => Math.max(0, a.pbt[j] * (a.tax_pct[j] || 0) / 100);
    const eb3 = sum([0, 1, 2].map((k) => a.ebitda[i - k] - taxAmt(i - k)));
    const fcf3 = sum([a.fcf[i], a.fcf[i - 1], a.fcf[i - 2]]), np3 = sum([a.net_profit[i], a.net_profit[i - 1], a.net_profit[i - 2]]);
    const dg = cagr(a.borrowings[i - 3], a.borrowings[i], 3), eg = cagr(a.ebitda[i - 3], a.ebitda[i], 3);
    const gap = dg == null || eg == null ? (a.borrowings[i] <= a.borrowings[i - 3] ? -0.1 : 0.2) : dg - eg;
    const dDE = Math.min(c.debtEbitda, 10) - Math.min(M[i - 2].debtEbitda, 10);
    const opmVol = std([M[i].opm, M[i - 1].opm, M[i - 2].opm, M[i - 3].opm, i >= 4 ? M[i - 4].opm : null]);
    const sg = cagr(a.sales[i - 3], a.sales[i], 3);
    const flagPts = sum(flags.map((f) => f.weight));
    const inputs = {
      icr: c.icr, debtEbitda: c.debtEbitda, cfoDebt: c.cfoDebt,
      cfoEbitda3: div(cfo3, eb3), accruals: c.accruals, fcfNp3: np3 > 0 ? fcf3 / np3 : -1,
      debtMinusEbitdaGrowth: gap, dDebtEbitda2y: dDE,
      z: c.z, spread: c.spread, flagPoints: flagPts,
      opmVol, salesCagr3: sg, roce: c.roce,
    };
    const P = {
      debtService: mean([lin(c.icr, 1.5, 8), lin(c.debtEbitda, 6, 1), lin(c.cfoDebt, 0.05, 0.5)]),
      cashQuality: mean([lin(inputs.cfoEbitda3, 0.6, 1.0), lin(c.accruals, 0.10, -0.05), lin(inputs.fcfNp3, -0.5, 0.8)]),
      leverageTrend: mean([lin(gap, 0.20, -0.10), lin(dDE, 1.5, -1.0)]),
      distress: mean([lin(c.z, 3.25, 7.0), lin(c.spread, -0.02, 0.10)]),
      forensic: Math.max(0, 100 - 10 * flagPts),
      operating: mean([lin(opmVol, 0.08, 0.01), lin(sg, -0.05, 0.15), lin(c.roce, 0.05, 0.20)]),
    };
    const total = Object.keys(WEIGHTS).reduce((s, k) => s + (P[k] ?? 50) * WEIGHTS[k], 0) / 100;
    const health = (P.debtService * 25 + P.distress * 15 + P.operating * 10) / 50;
    const eq = 0.7 * P.cashQuality + 0.3 * (B ? lin(B.m, -1.78, -3.0) : 50);
    const forensicLevel = flagPts <= 2 ? "Low" : flagPts <= 4 ? "Moderate" : flagPts <= 7 ? "Elevated" : "High";
    return { total, pillars: P, inputs, health, earningsQuality: eq, flagPoints: flagPts, forensicLevel, band: band(total) };
  }

  /* ---------- 6. Early-warning triggers (latest vs prior year) ---------- */
  function triggers(a, M, i, S) {
    const t = [];
    const c = M[i], p = M[i - 1];
    if (c.debtEbitda - p.debtEbitda > 0.5 && c.debtEbitda < CAP) t.push(`Debt/EBITDA up ${(c.debtEbitda - p.debtEbitda).toFixed(1)}x to ${c.debtEbitda.toFixed(1)}x`);
    if (p.icr < CAP && c.icr < p.icr * 0.8) t.push(`Interest cover down ${((1 - c.icr / p.icr) * 100).toFixed(0)}% to ${c.icr.toFixed(1)}x`);
    if (c.cfoEbitda != null && c.cfoEbitda < 0.7) t.push(`Cash conversion weak: CFO/EBITDA ${(c.cfoEbitda * 100).toFixed(0)}%`);
    if (c.zZone !== "Safe" && p.zZone === "Safe") t.push(`Altman Z'' slipped from Safe to ${c.zZone}`);
    if (c.zZone === "Distress") t.push(`Altman Z'' in distress zone (${c.z.toFixed(2)})`);
    if (a.borrowings[i] / a.borrowings[i - 1] - 1 > 0.15) t.push(`Borrowings up ${((a.borrowings[i] / a.borrowings[i - 1] - 1) * 100).toFixed(0)}% in a year`);
    if (S.prev && S.cur.total - S.prev.total < -5) t.push(`CEWIS fell ${(S.prev.total - S.cur.total).toFixed(0)} points year on year`);
    if (c.spread != null && c.spread < 0) t.push(`Return on capital below cost of debt (spread ${(c.spread * 100).toFixed(1)} pp)`);
    return t;
  }

  /* ---------- 7. Statistical anomaly detection (robust z vs own history) ---------- */
  // [key, label, +1 if higher is better / -1 if lower is better]
  const ANOMALY_KEYS = [["opm", "Operating margin", 1], ["cfoEbitda", "CFO / EBITDA", 1], ["debtEbitda", "Debt / EBITDA", -1], ["icr", "Interest cover", 1], ["accruals", "Accrual ratio", -1], ["otherIncShare", "Other income / PBT", -1], ["roce", "ROCE (core)", 1], ["debtorDays", "Debtor days", -1], ["inventoryDays", "Inventory days", -1], ["cwipShare", "CWIP share", -1]];
  function anomalies(M, i) {
    const out = [];
    for (const [k, label, dir] of ANOMALY_KEYS) {
      const hist = M.slice(0, i).map((m) => m[k]).filter((x) => x != null && isFinite(x) && x < CAP);
      const x = M[i][k];
      if (hist.length < 5 || x == null || x >= CAP) continue;
      const med = median(hist), mad = median(hist.map((h) => Math.abs(h - med))) * 1.4826;
      if (!mad) continue;
      const z = (x - med) / mad;
      if (Math.abs(z) >= 2.5) out.push({ key: k, label, value: x, median: med, z, adverse: z * dir < 0 });
    }
    return out.sort((a, b) => Math.abs(b.z) - Math.abs(a.z));
  }

  /* ---------- Public: analyse one company, all years ---------- */
  function analyse(co, years) {
    const a = co.annual, n = a.sales.length;
    const M = [], F = [], B = [], P = [], S = [];
    for (let i = 0; i < n; i++) M.push(yearMetrics(a, i));
    for (let i = 0; i < n; i++) {
      B.push(beneish(a, M, i));
      P.push(piotroski(a, M, i));
      F.push(i >= 1 ? redFlags(a, M, i, B[i]) : []);
      S.push(cewis(a, M, i, F[i], B[i]));
    }
    const L = n - 1;
    const trig = triggers(a, M, L, { cur: S[L], prev: S[L - 1] });
    return {
      years, metrics: M, beneish: B, piotroski: P, flags: F, scores: S,
      latest: { i: L, year: years[L], m: M[L], score: S[L], flags: F[L], beneish: B[L], piotroski: P[L], triggers: trig, anomalies: anomalies(M, L) },
      recommendation: recommend(S[L], F[L], M[L], trig),
    };
  }

  function recommend(S, flags, m, trig) {
    let b = S.band;
    const reasons = [];
    const hi = flags.filter((f) => f.weight >= 2).length;
    if (S.forensicLevel === "High" && b.min >= 45) { b = BANDS[2]; reasons.push("Forensic flags override: capped at Elevated risk pending review"); }
    if (m.zZone === "Distress" && m.icr < 2) { b = BANDS[3]; reasons.push("Distress zone with interest cover below 2x"); }
    return { ...b, overrides: reasons, highFlags: hi, triggerCount: trig.length };
  }

  /* ---------- Peer statistics ---------- */
  function peers(results, key, getter) {
    const vals = Object.entries(results).map(([s, r]) => [s, getter(r)]).filter(([, v]) => v != null && isFinite(v));
    return { median: median(vals.map((v) => v[1])), values: Object.fromEntries(vals) };
  }

  return { analyse, peers, lin, cagr, median, WEIGHTS, BANDS, band, CAP };
});
