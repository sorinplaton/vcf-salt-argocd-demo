"""
Custom state: a Supervisor namespace on an existing NSX VPC, managed declaratively.

saltext-vcf 1.0.0 has vcf_vcenter_supervisor.create_namespace as a function but
no state, and it does not take a VPC. This state calls the vCenter
namespaces v2 API through the extension's connection helper
(saltext.vcf.utils.vcenter), with the same pillar and profiles.

    salt-demo:
      vcf_namespace.present:
        - supervisor: <supervisor id>
        - vpc: /orgs/default/projects/<project>/vpcs/vpc-salt-demo
        - storage_policy: <policy id>
        - storage_limit_mb: 100000
        - vm_classes: [best-effort-small, best-effort-medium]
        - profile: wld01
"""
import time

import requests

from saltext.vcf.utils import vcenter

API = "/api/vcenter/namespaces/instances/v2"


def __virtual__():
    return "vcf_namespace"


def _get(name, profile):
    try:
        return vcenter.api_get(__opts__, f"{API}/{name}", profile=profile)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            return None
        raise


def present(name, supervisor, vpc, storage_policy, storage_limit_mb=None, vm_classes=None,
            description="Managed by Salt", profile=None):
    ret = {"name": name, "result": True, "changes": {}, "comment": ""}
    storage = [{"policy": storage_policy, **({"limit": storage_limit_mb} if storage_limit_mb else {})}]
    vm_spec = {"vm_classes": sorted(vm_classes or [])}
    have = _get(name, profile)

    if have is None:
        body = {
            "namespace": name, "supervisor": supervisor, "description": description,
            "network_spec": {"network_provider": "NSX_VPC",
                             "vpc_network": {"vpc": vpc, "default_subnet_size": 32}},
            "storage_specs": storage, "vm_service_spec": vm_spec,
        }
        ret["changes"] = {"created": {"namespace": name, "vpc": vpc, "storage": storage, "vm_classes": vm_spec["vm_classes"]}}
        if __opts__["test"]:
            ret["result"] = None
            ret["comment"] = f"Namespace {name} would be created on {vpc.rsplit('/', 1)[-1]}"
            return ret
        vcenter.api_post(__opts__, API, body=body, profile=profile)
        # Wait until the Supervisor reports the namespace RUNNING, so the next state
        # (the VKS cluster) does not race the namespace's network setup.
        start = time.time()
        while time.time() - start < 600:
            st = (_get(name, profile) or {}).get("config_status")
            if st == "RUNNING":
                break
            time.sleep(10)
        ret["comment"] = f"Namespace {name} created ({_get(name, profile).get('config_status')} after {int(time.time() - start)} s)"
        return ret

    have_vpc = ((have.get("network_spec") or {}).get("vpc_network") or {}).get("vpc")
    if have_vpc != vpc:
        ret["result"] = False
        ret["comment"] = f"Namespace {name} exists on another network ({have_vpc}); the VPC cannot be changed in place"
        return ret

    patch, changes = {}, {}
    have_storage = [{k: s[k] for k in ("policy", "limit") if k in s} for s in have.get("storage_specs", [])]
    if have_storage != storage:
        patch["storage_specs"] = storage
        changes["storage_specs"] = {"old": have_storage, "new": storage}
    have_classes = sorted((have.get("vm_service_spec") or {}).get("vm_classes", []))
    if vm_classes is not None and have_classes != vm_spec["vm_classes"]:
        patch["vm_service_spec"] = vm_spec
        changes["vm_classes"] = {"old": have_classes, "new": vm_spec["vm_classes"]}

    if not patch:
        ret["comment"] = f"Namespace {name} matches the requested state"
        return ret
    ret["changes"] = changes
    if __opts__["test"]:
        ret["result"] = None
        ret["comment"] = f"Namespace {name}: {len(changes)} change(s) would be made"
        return ret
    # The v2 instances API has no PATCH; updates go through the v1 path.
    vcenter.api_patch(__opts__, f"/api/vcenter/namespaces/instances/{name}", body=patch, profile=profile)
    ret["comment"] = f"Namespace {name}: {len(changes)} change(s) made"
    return ret


def absent(name, profile=None, wait=True, timeout=900):
    ret = {"name": name, "result": True, "changes": {}, "comment": ""}
    if _get(name, profile) is None:
        ret["comment"] = f"Namespace {name} is already absent"
        return ret
    ret["changes"] = {"deleted": name}
    if __opts__["test"]:
        ret["result"] = None
        ret["comment"] = f"Namespace {name} would be deleted"
        return ret
    vcenter.api_delete(__opts__, f"/api/vcenter/namespaces/instances/{name}", profile=profile)  # v2 has no DELETE
    start = time.time()
    while wait and _get(name, profile) is not None:
        if time.time() - start > timeout:
            ret["result"] = False
            ret["comment"] = f"Namespace {name} still present after {timeout} s"
            return ret
        time.sleep(10)
    ret["comment"] = f"Namespace {name} deleted in {int(time.time() - start)} s"
    return ret
