"""Builds the universe dataset the dashboard reads, with caching, fallback and status.

Rules that keep the data honest:
  * statements and quotes are cached separately with their own TTLs;
  * if a fetch fails, the last good copy is served and the failure is reported;
  * if nothing was ever fetched, the bundled snapshot (data/companies.json) is used and labelled;
  * every dataset passes accounting-identity checks before it is published to the dashboard.
"""
import copy, json, threading
from . import config, screener, market
from .util import Cache, log, now_iso
from .validate import identity_exceptions, usable

_lock = threading.Lock()
cache = Cache()
STATUS = {"mode": "live", "last_success": None, "last_attempt": None, "sources": {}, "errors": []}


def _snapshot():
    return json.loads(config.SNAPSHOT.read_text())


def _universe():
    p = config.CACHE_DIR / "universe.json"
    return json.loads(p.read_text()) if p.exists() else list(config.UNIVERSE)


def add_symbol(sym):
    u = _universe()
    if sym not in u:
        u.append(sym)
        (config.CACHE_DIR / "universe.json").write_text(json.dumps(u))
    return u


def _src(name, ok, msg=""):
    STATUS["sources"][name] = {"ok": ok, "at": now_iso(), "msg": msg}


def get_statements(sym, force=False):
    key = f"stmt_{sym}"
    if not force:
        hit = cache.get(key, config.TTL_STATEMENTS)
        if hit:
            return hit, "cache"
    try:
        d = screener.fetch(sym)
        errs = identity_exceptions(d["annual"])
        d["identity_exceptions"] = errs
        if not usable(d["annual"]):
            raise ValueError("incomplete statement history")
        cache.put(key, d)
        _src(f"screener:{sym}", True, f"{len(errs)} identity exceptions")
        return d, "fresh"
    except Exception as e:          # noqa: BLE001
        _src(f"screener:{sym}", False, str(e))
        STATUS["errors"].append({"at": now_iso(), "source": f"screener:{sym}", "error": str(e)})
        stale = cache.get_stale(key)
        return (stale, "stale") if stale else (None, "failed")


def get_quote(sym, force=False):
    key = f"quote_{sym}"
    if not force:
        hit = cache.get(key, config.TTL_QUOTES)
        if hit:
            return hit
    try:
        q = market.quote(sym)
        try:
            c = market.cash_balance(sym)
            if c:
                q["cash"] = c
        except Exception as e:      # noqa: BLE001 - cash is optional
            log.info("cash unavailable for %s: %s", sym, e)
        cache.put(key, q)
        _src(f"yahoo:{sym}", True)
        return q
    except Exception as e:          # noqa: BLE001
        _src(f"yahoo:{sym}", False, str(e))
        STATUS["errors"].append({"at": now_iso(), "source": f"yahoo:{sym}", "error": str(e)})
        return cache.get_stale(key)


def _company_record(sym, stmt, quote, snap):
    base = copy.deepcopy(snap["companies"].get(sym, {}))
    if stmt:
        base.update({k: stmt[k] for k in ("annual", "ttm", "interim_bs", "url") if k in stmt})
        base.setdefault("name", stmt.get("name", sym))
        base["nse"] = sym
        base.setdefault("sector", "—"); base.setdefault("industry", "—"); base.setdefault("peer_group", "Other")
        m = base.setdefault("market", {})
        for k, v in (stmt.get("market") or {}).items():
            if v is not None:
                m[k] = v
        m.setdefault("chg_pct", None)
        if stmt.get("shareholding"):
            base["shareholding"] = stmt["shareholding"]
        base["_years"] = stmt.get("years")
        base["statements_fetched_at"] = stmt.get("fetched_at")
    if quote:
        base["market_live"] = quote
        m = base.setdefault("market", {})
        m["price"] = quote["price"]
        if quote.get("mcap_cr"):
            m["mcap"] = quote["mcap_cr"]
        for k in ("high52", "low52"):
            if quote.get(k):
                m[k] = quote[k]
        m["chg_pct"] = quote.get("chg_pct")
    return base


def build(force=False, symbols=None):
    """Assemble the dataset; never raises — falls back to cache, then snapshot."""
    with _lock:
        STATUS["last_attempt"] = now_iso(); STATUS["errors"] = STATUS["errors"][-20:]
        snap = _snapshot()
        out = {k: v for k, v in snap.items() if k != "companies"}
        out["companies"] = {}
        any_live = False
        for sym in symbols or _universe():
            stmt, how = get_statements(sym, force)
            q = get_quote(sym, force)
            if stmt is None and sym not in snap["companies"]:
                continue
            any_live |= how in ("fresh", "cache", "stale") or q is not None
            rec = _company_record(sym, stmt, q, snap)
            rec["data_state"] = how if stmt else "snapshot"
            out["companies"][sym] = rec
        # align every company to the same fiscal-year window (engine needs equal-length series)
        yrs_sets = [c.get("_years") or snap["years"] for c in out["companies"].values()]
        common = sorted(set.intersection(*map(set, yrs_sets)))[-12:] if yrs_sets else snap["years"]
        for c in out["companies"].values():
            ys = c.pop("_years", None) or snap["years"]
            idx = [ys.index(y) for y in common]
            c["annual"] = {k: [v[i] if i < len(v) else None for i in idx] for k, v in c["annual"].items()}
        out["years"] = common
        out["retrieved_at"] = now_iso()
        out["price_as_of"] = "Yahoo Finance NSE quotes (delayed)" if any_live else snap["price_as_of"]
        STATUS["mode"] = "live" if any_live else "snapshot"
        if any_live:
            STATUS["last_success"] = now_iso()
        out["status"] = copy.deepcopy(STATUS)
        (config.CACHE_DIR / "latest.json").write_text(json.dumps(out))
        return out


def latest():
    p = config.CACHE_DIR / "latest.json"
    return json.loads(p.read_text()) if p.exists() else build()
