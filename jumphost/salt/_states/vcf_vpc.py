"""
Custom state: an NSX VPC with its attachment and subnets, managed declaratively.

saltext-vcf 1.0.0 has no VPC module, so this state calls the NSX Policy API
through the extension's own connection helper (saltext.vcf.utils.nsx), which
reads the same pillar (saltext.vcf, profiles) as the built-in modules.

    vpc-salt-demo:
      vcf_vpc.present:
        - project: <project id>
        - private_ips: [10.31.31.0/24]
        - service_profile: <path>
        - connectivity_profile: <path>
        - subnets:
            - id: web
              access_mode: Private
              ipv4_subnet_size: 32
        - profile: wld01

It compares what NSX holds with the request and reports each difference, so
test=True doubles as a drift check.
"""
import requests

from saltext.vcf.utils import nsx

TAG = {"scope": "managed-by", "tag": "salt"}


def __virtual__():
    return "vcf_vpc"


def _base(project):
    return f"/policy/api/v1/orgs/default/projects/{project}/vpcs"


def _get(path, profile):
    try:
        return nsx.api_get(__opts__, path, profile=profile)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            return None
        raise


def _patch(path, body, profile):
    session, host = nsx._session(__opts__, profile=profile)
    resp = session.patch(f"https://{host}{path}", json=body, timeout=60)
    if not resp.ok:
        raise RuntimeError(f"PATCH {path}: HTTP {resp.status_code} {resp.text[:300]}")


def _diff(want, have):
    """{field: {'old': have, 'new': want}} for every requested field that differs."""
    out = {}
    for k, v in want.items():
        h = have.get(k) if have else None
        if isinstance(v, list) and isinstance(h, list):
            same = sorted(map(str, v)) == sorted(map(str, h))
        else:
            same = v == h
        if not same:
            out[k] = {"old": h, "new": v}
    return out


def present(name, project, private_ips, service_profile=None, connectivity_profile=None,
            subnets=None, load_balancer=None, description="Managed by Salt", profile=None):
    ret = {"name": name, "result": True, "changes": {}, "comment": ""}
    base = _base(project)
    vpc_path = f"{base}/{name}"
    plan = []   # (label, path, body, changes)

    want = {"private_ips": list(private_ips), "description": description}
    if service_profile:
        want["vpc_service_profile"] = service_profile
    have = _get(vpc_path, profile)
    if have is None:
        plan.append(("vpc", vpc_path, dict(want, display_name=name, tags=[TAG]), {"created": want}))
    else:
        d = _diff(want, have)
        if d:
            plan.append(("vpc", vpc_path, want, d))

    if connectivity_profile:
        att_path = f"{vpc_path}/attachments/default"
        att = _get(att_path, profile) if have else None
        d = _diff({"vpc_connectivity_profile": connectivity_profile}, att)
        if d:
            plan.append(("attachment", att_path, {"vpc_connectivity_profile": connectivity_profile}, d))

    for s in subnets or []:
        sid = s["id"]
        spec = {k: v for k, v in s.items() if k != "id"}
        s_path = f"{vpc_path}/subnets/{sid}"
        cur = _get(s_path, profile) if have else None
        if cur is None:
            plan.append((f"subnet {sid}", s_path, dict(spec, display_name=sid, tags=[TAG]), {"created": spec}))
        else:
            d = _diff(spec, cur)
            if d:
                plan.append((f"subnet {sid}", s_path, spec, d))

    if load_balancer:
        lb_path = f"{vpc_path}/vpc-lbs/default"
        lb_want = {"enabled": True, "size": load_balancer.get("size", "SMALL"),
                   "connectivity_path": vpc_path.replace("/policy/api/v1", "")}
        lb = _get(lb_path, profile) if have else None
        if lb is None:
            plan.append(("load balancer", lb_path,
                         dict(lb_want, resource_type="LBService", relax_scale_validation=True, display_name="default", tags=[TAG]),
                         {"created": lb_want}))
        else:
            d = _diff(lb_want, lb)
            if d:
                plan.append(("load balancer", lb_path, lb_want, d))

    if not plan:
        ret["comment"] = f"VPC {name} matches the requested state"
        return ret
    ret["changes"] = {label: ch for label, _, _, ch in plan}
    if __opts__["test"]:
        ret["result"] = None
        ret["comment"] = f"VPC {name}: {len(plan)} change(s) would be made"
        return ret
    for label, path, body, _ in plan:
        _patch(path, body, profile)
    ret["comment"] = f"VPC {name}: {len(plan)} change(s) made"
    return ret


def absent(name, project, profile=None):
    ret = {"name": name, "result": True, "changes": {}, "comment": ""}
    vpc_path = f"{_base(project)}/{name}"
    if _get(vpc_path, profile) is None:
        ret["comment"] = f"VPC {name} is already absent"
        return ret
    # System-owned subnets (such as _services) are removed by NSX together with the VPC.
    subs = [s for s in (_get(f"{vpc_path}/subnets", profile) or {}).get("results", []) if not s.get("_system_owned")]
    ret["changes"] = {"deleted": {"vpc": name, "subnets": [s["id"] for s in subs]}}
    if __opts__["test"]:
        ret["result"] = None
        ret["comment"] = f"VPC {name} and {len(subs)} subnet(s) would be deleted"
        return ret
    if _get(f"{vpc_path}/vpc-lbs/default", profile) is not None:
        nsx.api_delete(__opts__, f"{vpc_path}/vpc-lbs/default", profile=profile)
    for s in subs:
        nsx.api_delete(__opts__, f"{vpc_path}/subnets/{s['id']}", profile=profile)
    # The attachment (link to the connectivity profile) is a child too: NSX refuses
    # to delete a VPC that still has it.
    for a in (_get(f"{vpc_path}/attachments", profile) or {}).get("results", []):
        nsx.api_delete(__opts__, f"{vpc_path}/attachments/{a['id']}", profile=profile)
    nsx.api_delete(__opts__, vpc_path, profile=profile)
    ret["comment"] = f"VPC {name} deleted"
    return ret
