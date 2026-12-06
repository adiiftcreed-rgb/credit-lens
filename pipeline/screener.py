"""Screener.in fetcher and parser (consolidated statements, top ratios, shareholding).

Screener renders statements as HTML tables inside <section id="profit-loss">,
"balance-sheet", "cash-flow", "ratios" and "shareholding". Figures are Rs crore.
Use responsibly: one request per company per refresh, cached for hours."""
import re
import requests
from bs4 import BeautifulSoup
from . import config
from .util import retry, now_iso

LABELS = {
    "profit-loss": {"Sales": "sales", "Revenue": "sales", "Expenses": "expenses", "Operating Profit": "ebitda",
                    "Financing Profit": "ebitda", "Other Income": "other_income", "Interest": "interest",
                    "Depreciation": "depreciation", "Profit before tax": "pbt", "Tax %": "tax_pct",
                    "Net Profit": "net_profit", "EPS in Rs": "eps", "Dividend Payout %": "payout_pct"},
    "balance-sheet": {"Equity Capital": "equity_capital", "Reserves": "reserves", "Borrowings": "borrowings",
                      "Other Liabilities": "other_liabilities", "Total Liabilities": "total_liabilities",
                      "Fixed Assets": "fixed_assets", "CWIP": "cwip", "Investments": "investments",
                      "Other Assets": "other_assets", "Total Assets": "total_assets"},
    "cash-flow": {"Cash from Operating Activity": "cfo", "Cash from Investing Activity": "cfi",
                  "Cash from Financing Activity": "cff", "Net Cash Flow": "net_cash_flow", "Free Cash Flow": "fcf"},
    "ratios": {"Debtor Days": "debtor_days", "Inventory Days": "inventory_days", "Days Payable": "payable_days",
               "Cash Conversion Cycle": "ccc", "Working Capital Days": "wc_days", "ROCE %": "roce_src"},
}
TOP = {"Market Cap": "mcap", "Current Price": "price", "Stock P/E": "pe", "Book Value": "book_value",
       "Dividend Yield": "div_yield", "ROCE": "roce", "ROE": "roe", "Face Value": "face_value"}


def _num(s):
    s = (s or "").replace(",", "").replace("%", "").replace("₹", "").replace("Cr.", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _label(td):
    t = td.get_text(" ", strip=True).replace("\xa0", " ")
    return re.sub(r"\s*\+\s*$", "", t).strip()


def parse_table(section):
    table = section.find("table")
    heads = [th.get_text(strip=True) for th in table.find("thead").find_all("th")][1:]
    rows = {}
    for tr in table.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        rows[_label(tds[0])] = [_num(td.get_text()) for td in tds[1:]]
    return heads, rows


def parse(html, symbol):
    soup = BeautifulSoup(html, "html.parser")
    out = {"symbol": symbol, "annual": {}, "ttm": {}, "interim_bs": {}}
    h1 = soup.find("h1")
    out["name"] = h1.get_text(strip=True) if h1 else symbol
    years = None
    for sec_id, mapping in LABELS.items():
        sec = soup.find("section", id=sec_id)
        if not sec or not sec.find("table"):
            continue
        heads, rows = parse_table(sec)
        annual_idx = [i for i, h in enumerate(heads) if re.match(r"Mar \d{4}$", h)]
        if sec_id == "profit-loss":
            years = [f"FY{heads[i][-4:]}" for i in annual_idx]
        for label, key in mapping.items():
            if label not in rows:
                continue
            vals = rows[label]
            out["annual"][key] = [vals[i] if i < len(vals) else None for i in annual_idx]
            extra = [i for i, h in enumerate(heads) if i not in annual_idx]
            if extra and extra[-1] < len(vals) and vals[extra[-1]] is not None:
                if sec_id == "profit-loss":
                    out["ttm"][key] = vals[extra[-1]]
                elif sec_id == "balance-sheet":
                    out["interim_bs"][key] = vals[extra[-1]]
                    out["interim_bs"]["period"] = heads[extra[-1]]
    out["years"] = years or []
    a = out["annual"]
    if "fcf" not in a and "cfo" in a and "cfi" in a:          # proxy if the row is absent
        a["fcf"] = [None if c is None or i is None else c + i for c, i in zip(a["cfo"], a["cfi"])]
        out["fcf_is_proxy"] = True
    for k in LABELS["ratios"].values():
        a.setdefault(k, [None] * len(out["years"]))
    # top ratios
    market = {}
    for li in soup.select("#top-ratios li"):
        name = li.find(class_="name"); nums = li.find_all(class_="number")
        if not name:
            continue
        n = name.get_text(strip=True)
        if n == "High / Low" and len(nums) == 2:
            market["high52"], market["low52"] = _num(nums[0].get_text()), _num(nums[1].get_text())
        elif n in TOP and nums:
            market[TOP[n]] = _num(nums[0].get_text())
    out["market"] = market
    # shareholding: latest quarter column
    sh = soup.find("section", id="shareholding")
    if sh and sh.find("table"):
        heads, rows = parse_table(sh)
        out["shareholding"] = {"period": heads[-1] if heads else ""}
        for k, v in rows.items():
            if v and v[-1] is not None and not k.startswith("No. of"):
                out["shareholding"][k] = v[-1]
    out["url"] = f"https://www.screener.in/company/{symbol}/consolidated/"
    out["fetched_at"] = now_iso()
    return out


@retry
def fetch(symbol):
    url = f"https://www.screener.in/company/{symbol}/consolidated/"
    r = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=config.HTTP_TIMEOUT)
    if r.status_code == 404:
        raise LookupError(f"{symbol} not found on Screener.in")
    r.raise_for_status()
    data = parse(r.text, symbol)
    if not data["annual"].get("sales") or len(data["years"]) < config.MIN_YEARS:
        # some companies have no consolidated accounts: fall back to standalone
        r = requests.get(url.replace("consolidated/", ""), headers={"User-Agent": config.USER_AGENT}, timeout=config.HTTP_TIMEOUT)
        r.raise_for_status()
        data = parse(r.text, symbol); data["basis"] = "standalone"; data["url"] = url.replace("consolidated/", "")
    return data
