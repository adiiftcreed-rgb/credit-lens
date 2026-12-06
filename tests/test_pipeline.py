"""Offline tests: parser against a Screener-format fixture, fallback logic, API, identities."""
import json, sys, pathlib, tempfile, os
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["CREDITLENS_CACHE"] = tempfile.mkdtemp()
from pipeline import screener, store, market, config
from pipeline.validate import identity_exceptions
from pipeline.server import app

snap = json.loads((ROOT / "data/companies.json").read_text())
REV = {"profit-loss": {"sales": "Sales", "expenses": "Expenses", "ebitda": "Operating Profit", "other_income": "Other Income", "interest": "Interest", "depreciation": "Depreciation", "pbt": "Profit before tax", "tax_pct": "Tax %", "net_profit": "Net Profit", "eps": "EPS in Rs", "payout_pct": "Dividend Payout %"},
       "balance-sheet": {k: v for v, k in screener.LABELS["balance-sheet"].items()},
       "cash-flow": {k: v for v, k in screener.LABELS["cash-flow"].items()},
       "ratios": {k: v for v, k in screener.LABELS["ratios"].items()}}

def indian(v):
    if v is None: return ""
    neg, v = v < 0, abs(v)
    s = f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))
    ip, _, dp = s.partition(".")
    if len(ip) > 3:
        head, tail = ip[:-3], ip[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        ip = head + "," + tail
    return ("-" if neg else "") + ip + ("." + dp if dp else "")

def fixture(sym):
    c = snap["companies"][sym]; a = c["annual"]
    yrs = [f"Mar {y[2:]}" for y in snap["years"]]
    html = [f"<html><body><h1>{c['name']}</h1><ul id='top-ratios'>",
            f"<li><span class='name'>Market Cap</span><span class='number'>{indian(c['market']['mcap'])}</span></li>",
            f"<li><span class='name'>Current Price</span><span class='number'>{c['market']['price']}</span></li>",
            f"<li><span class='name'>High / Low</span><span class='number'>{c['market']['high52']}</span> / <span class='number'>{c['market']['low52']}</span></li>",
            f"<li><span class='name'>Stock P/E</span><span class='number'>{c['market']['pe']}</span></li></ul>"]
    for sec, m in REV.items():
        extra = {"profit-loss": ("TTM", c["ttm"]), "balance-sheet": ("Sep 2026", c["interim_bs"])}.get(sec)
        heads = yrs + ([extra[0]] if extra else [])
        html.append(f"<section id='{sec}'><table class='data-table'><thead><tr><th></th>{''.join(f'<th>{h}</th>' for h in heads)}</tr></thead><tbody>")
        for k, label in m.items():
            vals = [indian(v) + ("%" if k.endswith("pct") and v is not None else "") for v in a[k]]
            if extra: vals.append(indian(extra[1].get(k)))
            html.append(f"<tr><td class='text'><button>{label}&nbsp;<span>+</span></button></td>{''.join(f'<td>{v}</td>' for v in vals)}</tr>")
        html.append("</tbody></table></section>")
    html.append("<section id='shareholding'><table><thead><tr><th></th><th>Jun 2026</th><th>Sep 2026</th></tr></thead><tbody><tr><td>Promoters&nbsp;+</td><td>33.0%</td><td>32.94%</td></tr><tr><td>No. of Shareholders</td><td>1</td><td>2</td></tr></tbody></table></section></body></html>")
    return "".join(html)

ok = 0
def check(cond, msg):
    global ok
    assert cond, msg; ok += 1; print("PASS", msg)

# 1. parser reproduces every number in the snapshot
for sym in snap["companies"]:
    d = screener.parse(fixture(sym), sym)
    check(d["years"] == snap["years"], f"{sym}: years parsed")
    bad = [k for k, v in snap["companies"][sym]["annual"].items() if d["annual"].get(k) != v]
    check(not bad, f"{sym}: all {len(snap['companies'][sym]['annual'])} series identical {bad}")
    check(d["ttm"]["sales"] == snap["companies"][sym]["ttm"]["sales"] and d["interim_bs"]["period"] == "Sep 2026", f"{sym}: TTM and interim columns")
    check(d["market"]["high52"] == snap["companies"][sym]["market"]["high52"], f"{sym}: top ratios incl. 52w range")
    check(d["shareholding"]["Promoters"] == 32.94 and "No. of Shareholders" not in d["shareholding"], f"{sym}: latest shareholding column")
    check(identity_exceptions(d["annual"]) == [], f"{sym}: identities hold after parse")

# 2. identity check catches a corrupted number
a = json.loads(json.dumps(snap["companies"]["INFY"]["annual"])); a["sales"][3] += 500
check(len(identity_exceptions(a)) == 1, "identity check catches a 500 cr transcription error")

# 3. offline: every source fails -> snapshot served, labelled
def boom(*a, **k): raise ConnectionError("network down")
screener.fetch = boom; market.quote = boom; market.cash_balance = boom
config.RETRIES = 1
d = store.build(force=True)
check(d["status"]["mode"] == "snapshot" and set(d["companies"]) == set(snap["companies"]), "offline -> snapshot mode, all companies served")
check(all(c["data_state"] == "snapshot" for c in d["companies"].values()), "each company labelled as snapshot")
check(not d["status"]["sources"]["screener:INFY"]["ok"], "failed source reported in status")

# 4. live: fetch works -> live mode with quote merged
screener.fetch = lambda s: screener.parse(fixture(s), s) if s in snap["companies"] else (_ for _ in ()).throw(LookupError("nf"))
market.quote = lambda s: {"price": 100.5, "prev_close": 100.0, "chg_pct": 0.5, "volume": 10, "high52": None, "low52": None, "mcap_cr": None, "provider": "Yahoo Finance (NSE)", "delayed": True, "ts": "2026-12-05T10:00:00+05:30"}
d = store.build(force=True)
check(d["status"]["mode"] == "live" and d["companies"]["INFY"]["market"]["price"] == 100.5 and d["companies"]["INFY"]["market_live"]["delayed"], "live mode merges delayed quote")
check(d["companies"]["LT"]["annual"] == snap["companies"]["LT"]["annual"], "live statements match snapshot exactly")

# 5. source goes down after a success -> last good (stale) copy served
screener.fetch = boom
d = store.build(force=True)
check(d["companies"]["TATASTEEL"]["data_state"] == "stale" and d["companies"]["TATASTEEL"]["annual"]["sales"][-1] == 232140, "outage after success -> last good data, marked stale")

# 6. API
c = app.test_client()
r = c.get("/api/universe"); check(r.status_code == 200 and "companies" in r.json, "GET /api/universe")
r = c.get("/api/status"); check(r.status_code == 200 and "sources" in r.json, "GET /api/status")
r = c.get("/api/company/bad$sym"); check(r.status_code == 400, "symbol validation rejects bad input")
r = c.get("/"); check(r.status_code == 200 and b"CreditLens" in r.data, "GET / serves dashboard")
print(f"\n{ok} checks passed")
