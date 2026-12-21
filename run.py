#!/usr/bin/env python3
"""Run a Salt function on the built-in Salt through its API and print the result.
    run.py <fun> [arg ...] [key=value ...]      e.g.  run.py state.apply demo.platform test=True
The demo runs on the minion that sits next to the Salt master (grain vcfops_resource_kind:vmsp)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raas
TGT = {"*": {"tgt": "G@vcfops_resource_kind:vmsp", "tgt_type": "compound"}}
PILLAR = json.load(open(os.environ.get("VCF_PILLAR_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pillar.json"))))
fun, rest = sys.argv[1], sys.argv[2:]
args = [a for a in rest if "=" not in a]
def _v(v):
    return True if v.lower() == "true" else False if v.lower() == "false" else int(v) if v.isdigit() else v
kw = {k: _v(v) for k, v in (a.split("=", 1) for a in rest if "=" in a)}
if fun.startswith("state."):
    kw.update(saltenv="saltdemo", pillar=PILLAR, queue=True)
t0 = time.time()
jid = raas.rpc("cmd", "route_cmd", {"cmd": "local", "fun": fun, "tgt": TGT, "arg": {"arg": args, "kwarg": kw}})
if jid.get("error"):
    sys.exit(json.dumps(jid["error"]))
jid = jid["ret"]; print("jid", jid, flush=True)
tok, t_tok = raas.bearer(), time.time()
while True:
    if time.time() - t_tok > 1200: tok, t_tok = raas.bearer(), time.time()
    r = raas.rpc("ret", "get_returns", {"jid": jid}, tok).get("ret") or {}
    res = r.get("results") or []
    if res: break
    if time.time() - t0 > 3600: sys.exit("timeout")
    time.sleep(5)
ret = res[0].get("return")
if isinstance(ret, dict) and all(isinstance(v, dict) and "result" in v for v in ret.values()):
    ok = bad = 0
    for k, v in sorted(ret.items(), key=lambda kv: kv[1].get("__run_num__", 0)):
        good = v["result"] is not False; ok += good; bad += not good
        print(f"{'OK  ' if v['result'] else ('WOULD' if v['result'] is None else 'FAIL')} {v.get('__id__', k)[:42]:42} {str(v.get('comment', ''))[:150]}  ({v.get('duration', 0) / 1000:.1f} s)")
    print(f"Succeeded: {ok}  Failed: {bad}  Total time: {time.time() - t0:.0f} s")
else:
    print(json.dumps(ret, indent=1)[:3000])
