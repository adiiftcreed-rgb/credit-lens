import sys, os, json, threading, tempfile, time, pathlib, asyncio
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
os.environ["CREDITLENS_CACHE"] = tempfile.mkdtemp()
sys.argv = ["x"]; exec(open(ROOT/"tests/test_pipeline.py").read().split("ok = 0")[0])  # reuse fixture()
from pipeline import screener, market, store
from pipeline.server import app
screener.fetch = lambda s: screener.parse(fixture(s), s)
market.quote = lambda s: {"price": 999.0, "prev_close": 990.0, "chg_pct": 0.91, "volume": 1, "high52": None, "low52": None, "mcap_cr": None, "provider": "Yahoo Finance (NSE)", "delayed": True, "ts": "2026-12-05T15:29:00+05:30"}
market.cash_balance = lambda s: None
store.build(force=True)
threading.Thread(target=lambda: app.run(port=8050), daemon=True).start(); time.sleep(1.5)
from playwright.async_api import async_playwright
CJ = open("/tmp/cj/package/dist/chart.umd.js").read()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1300, "height": 900}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route("https://cdnjs.cloudflare.com/**", lambda r: r.fulfill(body=CJ, content_type="application/javascript"))
        await pg.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
        await pg.goto("http://127.0.0.1:8050/"); await pg.wait_for_timeout(1500)
        print("status:", await pg.text_content("#stext"))
        print("price cell:", (await pg.text_content("#o-mkt"))[:80])
        await pg.click("#refresh"); await pg.wait_for_timeout(1200)
        print("after manual refresh:", await pg.text_content("#stext"), "errors:", errs)
        await b.close()
asyncio.run(main())
