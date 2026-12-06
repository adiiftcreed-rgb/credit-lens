"""Delayed NSE quotes and cash balances from Yahoo Finance (via yfinance).

Yahoo's NSE quotes are delayed (typically up to ~15 minutes) and are labelled as
such in the dashboard; they are never presented as real-time exchange data."""
from .util import retry, now_iso


@retry
def quote(symbol):
    import yfinance as yf
    t = yf.Ticker(f"{symbol}.NS")
    fi = t.fast_info
    price, prev = float(fi["last_price"]), float(fi["previous_close"])
    out = {
        "price": round(price, 2),
        "prev_close": round(prev, 2),
        "chg_pct": round((price / prev - 1) * 100, 2) if prev else None,
        "volume": int(fi.get("last_volume") or 0),
        "high52": float(fi.get("year_high") or 0) or None,
        "low52": float(fi.get("year_low") or 0) or None,
        "mcap_cr": round(float(fi.get("market_cap") or 0) / 1e7) or None,   # rupees -> crore
        "provider": "Yahoo Finance (NSE)",
        "delayed": True,
        "ts": now_iso(),
    }
    return out


@retry
def cash_balance(symbol):
    """Latest annual cash & equivalents in Rs crore, or None if Yahoo lacks it."""
    import yfinance as yf
    bs = yf.Ticker(f"{symbol}.NS").balance_sheet
    for row in ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"):
        if row in bs.index:
            v = bs.loc[row].dropna()
            if len(v):
                return {"cash_cr": round(float(v.iloc[0]) / 1e7), "period": str(v.index[0].date()), "provider": "Yahoo Finance"}
    return None
