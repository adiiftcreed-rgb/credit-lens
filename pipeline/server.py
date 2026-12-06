"""Local CreditLens server: serves the dashboard and a JSON API, refreshes in the background.

    python -m pipeline.server            # http://localhost:8050
    CREDITLENS_REFRESH=120 python -m pipeline.server   # refresh every 2 minutes
"""
import logging, threading, time, re
from flask import Flask, jsonify, send_file, abort
from . import config, store

app = Flask(__name__)
SYM = re.compile(r"^[A-Z0-9&\-]{1,20}$")


@app.get("/")
def index():
    return send_file(config.DASHBOARD)


@app.get("/api/universe")
def universe():
    return jsonify(store.latest())


@app.post("/api/refresh")
def refresh():
    return jsonify(store.build(force=True))


@app.get("/api/status")
def status():
    return jsonify(store.STATUS)


@app.get("/api/company/<sym>")
def company(sym):
    sym = sym.upper()
    if not SYM.match(sym):
        abort(400)
    store.add_symbol(sym)
    data = store.build(symbols=None)
    if sym not in data["companies"]:
        abort(404)
    return jsonify(data["companies"][sym])


def _scheduler():
    while config.AUTO_REFRESH:
        time.sleep(config.AUTO_REFRESH)
        try:
            store.build()
        except Exception:               # noqa: BLE001 - keep the loop alive
            logging.exception("scheduled refresh failed")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    store.build()                       # warm the cache (falls back to snapshot if offline)
    threading.Thread(target=_scheduler, daemon=True).start()
    app.run(host="127.0.0.1", port=8050)


if __name__ == "__main__":
    main()
