"""
Custom execution module: a kubeconfig for a vSphere Supervisor.

saltext-vcf 1.0.0 has vcf_vks.fetch_kubeconfig, but on VCF 9.1 both vCenter
endpoints it calls return 404. This module logs in the way
`kubectl vsphere login` does: POST https://<supervisor>/wcp/login with the
vCenter user of the profile, which returns a session token (about 10 hours).

    salt-call vcf_supervisor.kubeconfig 10.1.1.165 /path/sup.config namespace=salt-demo profile=wld01
"""
import os
import stat

import requests
import urllib3
import yaml

from saltext.vcf.utils import vcenter


def __virtual__():
    return "vcf_supervisor"


def kubeconfig(server, path, namespace=None, profile=None, verify_ssl=False):
    """Log in to the Supervisor at *server* and write a kubeconfig to *path* (mode 600)."""
    cfg = vcenter.get_config(__opts__, profile=profile)
    if not verify_ssl:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    resp = requests.post(f"https://{server}/wcp/login", json={},
                         auth=(cfg["username"], cfg["password"]), verify=verify_ssl, timeout=30)
    resp.raise_for_status()
    token = resp.json()["session_id"]
    ctx = {"cluster": "supervisor", "user": "salt"}
    if namespace:
        ctx["namespace"] = namespace
    doc = {
        "apiVersion": "v1", "kind": "Config", "current-context": "supervisor",
        "clusters": [{"name": "supervisor",
                      "cluster": {"server": f"https://{server}:6443", "insecure-skip-tls-verify": not verify_ssl}}],
        "users": [{"name": "salt", "user": {"token": token}}],
        "contexts": [{"name": "supervisor", "context": ctx}],
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "w") as fh:
        yaml.safe_dump(doc, fh)
    return {"path": path, "server": server, "namespace": namespace}
