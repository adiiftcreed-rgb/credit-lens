import json, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
src = (R/"dashboard/src.html").read_text()
eng = (R/"engine/engine.js").read_text()
data = json.dumps(json.loads((R/"data/companies.json").read_text()), separators=(",",":")).replace("<","\\u003c")
out = src.replace("/*__ENGINE__*/", eng).replace("/*__DATA__*/", data)
(R/"dashboard/index.html").write_text(out)
print("index.html", len(out)//1024, "KB")
