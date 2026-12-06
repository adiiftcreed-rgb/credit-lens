# CreditLens: AI-Powered Credit Early-Warning & Forensic Decision Support

A working decision-support product for a **corporate credit analyst**. CreditLens turns public financial statements of NSE-listed companies into one decision: Approve, Approve with covenants, Reduce / monitor, or Decline / escalate. It does this through a new composite metric, the **Credit Early-Warning & Integrity Score (CEWIS)**.

## What's in the folder

| Path | What it is |
|---|---|
| `dashboard/index.html` | The dashboard, a single self-contained page with the engine and data inlined. Open it in a browser. |
| `dashboard/src.html`, `dashboard/build.py` | Dashboard source and the build script that inlines the engine and data. |
| `engine/engine.js` | The analytics engine: ratios, Altman Z''-EM, Beneish (partial), Piotroski, 14 red flags, CEWIS, triggers and anomalies. |
| `pipeline/` | The live data pipeline: Screener.in and Yahoo Finance fetchers, validation, cache, retry, scheduler, Flask API and CLI. |
| `data/raw/*.txt` | Verbatim Screener.in tables (consolidated, Rs crore), retrieved 5 Dec 2026. |
| `data/companies.json` | The validated dataset (built by `data/build_dataset.py`, which runs the identity checks). |
| `workbook/CreditLens_Calculations.xlsx` | Calculation workbook: raw data plus 2,311 Excel formulas reproducing every score, cross-checked against the engine. |
| `tests/` | `test_pipeline.py` (47 offline checks), `e2e_live.py` (browser end-to-end), `run.js` (engine on all companies). |

## Run it live

```bash
pip install -r requirements.txt
python -m pipeline.server          # then open http://localhost:8050
```

The dashboard switches from **Snapshot** to **Live** mode. Quotes come from Yahoo Finance (NSE, delayed) and statements from Screener.in. Both are cached and retried, and the last good data is served if a source is down.

```bash
python -m pipeline.cli add HINDALCO   # add any NSE company covered by Screener.in
python -m pipeline.cli refresh        # fetch everything now and print source status
python -m pipeline.cli snapshot       # write live data to data/companies.json and rebuild the dashboard
CREDITLENS_REFRESH=120 python -m pipeline.server   # background refresh every 2 minutes
```

## Verify

```bash
python3 data/build_dataset.py        # 5 accounting identities x 72 company-years
node tests/run.js                    # engine results for all companies
python3 tests/test_pipeline.py       # 47 offline pipeline checks
python3 workbook/build_workbook.py   # rebuild the workbook (then recalculate in Excel/LibreOffice)
```

## Data note

Every figure is real, public data from Screener.in consolidated pages (compiled from NSE/BSE filings). Prices are at the 4 Dec 2026 NSE close in the snapshot. Annual and quarterly accounts are never real-time, so the dashboard always shows the reporting period. Banks and NBFCs are out of scope because they need a capital-adequacy and asset-quality framework.
