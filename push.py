#!/usr/bin/env python3
"""Upload the demo state files to the file server of the built-in Salt (saltenv saltdemo)."""
import base64, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raas
ROOT = os.path.dirname(os.path.abspath(__file__)); ENV = "saltdemo"
tok = raas.bearer()
files = [f for p in ("demo/*.sls", "demo/*.jinja", "demo/manifests/*.yaml") for f in sorted(glob.glob(os.path.join(ROOT, p)))]
for f in files:
    path = "/" + os.path.relpath(f, ROOT)
    data = open(f, "rb").read()
    kw = {"saltenv": ENV, "path": path, "contents": base64.b64encode(data).decode()}
    if raas.rpc("fs", "file_exists", {"saltenv": ENV, "path": path}, tok).get("ret"):
        r = raas.rpc("fs", "update_file", kw, tok)
    else:
        r = raas.rpc("fs", "save_file", kw, tok)
    print(path, "->", r.get("ret") or r.get("error"))
have = raas.rpc("fs", "get_env", {"saltenv": ENV}, tok).get("ret") or []
want = {"/" + os.path.relpath(f, ROOT) for f in files}
for h in have:
    if h["path"] not in want:
        print("remove", h["path"], raas.rpc("fs", "delete_file", {"saltenv": ENV, "path": h["path"]}, tok).get("error") or "ok")
print(sorted(x["path"] for x in raas.rpc("fs", "get_env", {"saltenv": ENV}, tok).get("ret")))
