#!/usr/bin/env python3
"""Tiny client for the VMware Salt for VCF Components API (POST /raas/rpc).

Reads the API token from api-token.env (or the file named by VCF_TOKEN_FILE), exchanges it
for a bearer token at the identity broker, then sends one RPC call.
    raas.py <resource> <method> ['<kwarg json>']
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GW = os.environ.get("VCF_GW", "10.1.1.131")          # address that serves the fleet FQDN
FLEET = os.environ.get("VCF_FLEET", "fleet-01a.site-a.vcf.lab")
ENV = dict(l.strip().split("=", 1) for l in open(os.environ.get("VCF_TOKEN_FILE", os.path.join(HERE, "api-token.env"))) if "=" in l)


def _curl(url, *args):
    host = url.split("/")[2].split(":")[0]
    out = subprocess.run(["curl", "-sk", "--resolve", f"{host}:443:{GW}", url, *args], capture_output=True, text=True, timeout=180)
    return out.stdout


def bearer():
    r = _curl(ENV["VIDB_TOKEN_URL"], "-X", "POST", "-H", "Content-Type: application/x-www-form-urlencoded",
              "--data", "grant_type=urn:custom:vcf:params:oauth:grant-type:api-token",
              "--data-urlencode", "api_token=" + ENV["VIDB_API_TOKEN"])
    return json.loads(r)["access_token"]


def rpc(resource, method, kwarg=None, token=None):
    body = {"resource": resource, "method": method}
    if kwarg is not None:
        body["kwarg"] = kwarg
    r = _curl(f"https://{FLEET}/raas/rpc", "-X", "POST", "-H", "Authorization: Bearer " + (token or bearer()),
              "-H", "Content-Type: application/json", "-H", "Accept: application/json", "--data", json.dumps(body))
    try:
        return json.loads(r)
    except ValueError:
        return {"error": r[:400]}


if __name__ == "__main__":
    kw = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    print(json.dumps(rpc(sys.argv[1], sys.argv[2], kw), indent=1)[:6000])
