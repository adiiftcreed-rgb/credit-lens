"""Command line:
    python -m pipeline.cli refresh            # fetch everything now, report status
    python -m pipeline.cli add HINDALCO       # add a company to the universe and fetch it
    python -m pipeline.cli snapshot           # write the live dataset back to data/companies.json
                                              # and rebuild the standalone dashboard
"""
import json, sys, subprocess
from . import config, store


def main(argv=None):
    argv = argv or sys.argv[1:]
    cmd = argv[0] if argv else "refresh"
    if cmd == "add" and len(argv) > 1:
        store.add_symbol(argv[1].upper())
        d = store.build(force=True)
    elif cmd in ("refresh", "snapshot"):
        d = store.build(force=True)
    else:
        print(__doc__); return 1
    print(f"mode={d['status']['mode']} companies={list(d['companies'])} years={d['years'][0]}..{d['years'][-1]}")
    for k, v in d["status"]["sources"].items():
        print(f"  {'OK ' if v['ok'] else 'ERR'} {k} {v['msg']}")
    if cmd == "snapshot":
        keep = {k: v for k, v in d.items() if k != "status"}
        config.SNAPSHOT.write_text(json.dumps(keep, indent=1))
        subprocess.run([sys.executable, str(config.ROOT / "dashboard" / "build.py")], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
