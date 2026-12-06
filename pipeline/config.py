import os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = pathlib.Path(os.environ.get("CREDITLENS_CACHE", ROOT / "cache"))
SNAPSHOT = ROOT / "data" / "companies.json"
DASHBOARD = ROOT / "dashboard" / "index.html"

# Default coverage universe (NSE symbols). Add more with: python -m pipeline.cli add SYMBOL
UNIVERSE = ["TATASTEEL", "JSWSTEEL", "RELIANCE", "ADANIENT", "LT", "INFY"]

# How long cached data stays fresh before a refresh re-fetches it
TTL_STATEMENTS = 6 * 3600      # accounts change quarterly; re-check every 6 h
TTL_QUOTES = 60                # quotes: one minute

# Scheduler: automatic background refresh interval (seconds); 0 disables
AUTO_REFRESH = int(os.environ.get("CREDITLENS_REFRESH", "300"))

# Politeness / robustness
USER_AGENT = "Mozilla/5.0 (CreditLens academic project; contact: student)"
HTTP_TIMEOUT = 20
RETRIES = 3
BACKOFF = 1.5                  # seconds, doubled each retry
MIN_YEARS = 8                  # minimum annual history the engine needs
