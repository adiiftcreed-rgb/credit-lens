import functools, json, logging, time, datetime as dt
from . import config

log = logging.getLogger("creditlens")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def now_iso():
    return dt.datetime.now(IST).isoformat(timespec="seconds")

def retry(fn):
    """Retry a flaky network call with exponential back-off."""
    @functools.wraps(fn)
    def wrapper(*a, **k):
        delay, last = config.BACKOFF, None
        for attempt in range(1, config.RETRIES + 1):
            try:
                return fn(*a, **k)
            except Exception as e:          # noqa: BLE001 - we re-raise after the last try
                last = e
                log.warning("%s failed (attempt %d/%d): %s", fn.__name__, attempt, config.RETRIES, e)
                if attempt < config.RETRIES:
                    time.sleep(delay); delay *= 2
        raise last
    return wrapper


class Cache:
    """Tiny JSON-on-disk cache: one file per key, stores payload + fetched-at time."""
    def __init__(self, root=config.CACHE_DIR):
        self.root = root; self.root.mkdir(parents=True, exist_ok=True)

    def _p(self, key):
        return self.root / (key.replace("/", "_") + ".json")

    def get(self, key, ttl=None):
        p = self._p(key)
        if not p.exists():
            return None
        rec = json.loads(p.read_text())
        if ttl is not None and time.time() - rec["t"] > ttl:
            return None
        return rec["data"]

    def get_stale(self, key):
        """Last good value regardless of age (used when a source is down)."""
        return self.get(key, ttl=None)

    def put(self, key, data):
        self._p(key).write_text(json.dumps({"t": time.time(), "data": data}))
