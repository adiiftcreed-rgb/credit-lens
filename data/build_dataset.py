"""Parse verbatim Screener.in tables (data/raw/*.txt) into data/companies.json
and run accounting-identity checks so transcription errors are caught."""
import json, re, sys, pathlib

ROOT = pathlib.Path(__file__).parent
YEARS = [f"FY{y}" for y in range(2015, 2027)]          # 12 fiscal years
KEYMAP = {
    "Sales": "sales", "Expenses": "expenses", "Operating Profit": "ebitda", "Other Income": "other_income",
    "Interest": "interest", "Depreciation": "depreciation", "Profit before Tax": "pbt", "Tax %": "tax_pct",
    "Net Profit": "net_profit", "EPS": "eps", "Dividend Payout %": "payout_pct",
    "Equity Capital": "equity_capital", "Reserves": "reserves", "Borrowings": "borrowings",
    "Other Liabilities": "other_liabilities", "Total Liabilities": "total_liabilities",
    "Fixed Assets": "fixed_assets", "CWIP": "cwip", "Investments": "investments",
    "Other Assets": "other_assets", "Total Assets": "total_assets",
    "CFO": "cfo", "CFI": "cfi", "CFF": "cff", "Net Cash Flow": "net_cash_flow", "Free Cash Flow": "fcf",
    "Debtor Days": "debtor_days", "Inventory Days": "inventory_days", "Days Payable": "payable_days",
    "Cash Conversion Cycle": "ccc", "Working Capital Days": "wc_days", "ROCE %": "roce_src",
}

def num(s):
    s = s.strip().replace(",", "").replace("%", "")
    return None if s in ("", "-", "–", "—") else float(s)

def parse(path):
    out, extra, section = {}, {}, None
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        if line.startswith("#"):
            section = line[1:].strip(); continue
        cells = [c for c in line.split("|")]
        label, vals = cells[0].strip(), [num(c) for c in cells[1:]]
        key = KEYMAP[label]
        out[key] = vals[:12]
        if len(vals) > 12 and vals[12] is not None:
            extra[key] = vals[12]
        if len(out[key]) != 12:
            raise ValueError(f"{path.name}:{label} has {len(out[key])} year values")
    return out, extra

def checks(sym, d):
    errs = []
    def close(a, b, tol=2):   # Screener rounds each line to Rs 1 cr
        return abs(a - b) <= tol
    for i, y in enumerate(YEARS):
        g = lambda k: d[k][i]
        if not close(g("sales") - g("expenses"), g("ebitda")): errs.append(f"{y} Sales-Exp != OP")
        if not close(g("ebitda") + g("other_income") - g("interest") - g("depreciation"), g("pbt")): errs.append(f"{y} PBT identity")
        if not close(g("equity_capital") + g("reserves") + g("borrowings") + g("other_liabilities"), g("total_liabilities")): errs.append(f"{y} liabilities sum")
        if not close(g("fixed_assets") + g("cwip") + g("investments") + g("other_assets"), g("total_assets")): errs.append(f"{y} assets sum")
        if not close(g("total_assets"), g("total_liabilities")): errs.append(f"{y} A != L")
        if not close(g("cfo") + g("cfi") + g("cff"), g("net_cash_flow")): errs.append(f"{y} cash-flow sum")
    return errs

def main():
    meta = json.loads((ROOT / "meta.json").read_text())
    dataset = {k: v for k, v in meta.items() if k != "companies"}
    dataset["years"] = YEARS
    dataset["companies"] = {}
    bad = 0
    for sym, m in meta["companies"].items():
        annual, latest = parse(ROOT / "raw" / f"{sym}.txt")
        errs = checks(sym, annual)
        for e in errs:
            print(f"  ! {sym}: {e}")
        bad += len(errs)
        dataset["companies"][sym] = {**m, "annual": annual,
            "ttm": {k: latest[k] for k in ("sales","expenses","ebitda","other_income","interest","depreciation","pbt","net_profit","eps") if k in latest},
            "interim_bs": {"period": "Sep 2026", **{k: latest[k] for k in ("equity_capital","reserves","borrowings","other_liabilities","total_liabilities","fixed_assets","cwip","investments","other_assets","total_assets") if k in latest}}}
        print(f"{sym}: parsed, {len(errs)} identity exceptions")
    (ROOT / "companies.json").write_text(json.dumps(dataset, indent=1))
    print("wrote companies.json; total exceptions:", bad)

if __name__ == "__main__":
    main()
