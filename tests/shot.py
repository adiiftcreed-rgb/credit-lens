import sys, asyncio
from playwright.async_api import async_playwright
CJ = open("/tmp/cj/package/dist/chart.umd.js").read()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for skin, w in [("dark",1400),("light",1400),("dark",390)]:
            pg = await b.new_page(viewport={"width":w,"height":1000})
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("console", lambda m: m.type=="error" and errs.append(m.text))
            await pg.route("https://cdnjs.cloudflare.com/**", lambda r: r.fulfill(body=CJ, content_type="application/javascript"))
            await pg.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
            await pg.goto("file:///home/claude/fsafa/dashboard/index.html")
            if skin=="light": await pg.click("#skin")
            for v in sys.argv[1].split(","):
                await pg.evaluate(f"location.hash='{v}'"); await pg.wait_for_timeout(500)
                await pg.screenshot(path=f"/tmp/shot_{v}_{skin}_{w}.png", full_page=True)
            await pg.close()
        print("ERRORS:", errs[:10])
        await b.close()
asyncio.run(main())
