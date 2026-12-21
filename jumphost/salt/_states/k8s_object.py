"""
Custom state: delete any Kubernetes object, custom resources included, and wait until it is gone.

saltext.kubernetes has delete states for built-in kinds only (deployments, services, ...).
The teardown also needs Argo CD Applications, ManagedEntities and Cluster API clusters,
so this state uses the dynamic client with the same kubeconfig and context as the
extension (pillar: kubernetes.kubeconfig, kubernetes.context).
"""
import time

try:
    from kubernetes import config, dynamic
    from kubernetes.dynamic.exceptions import NotFoundError

    HAS_K8S = True
except ImportError:
    HAS_K8S = False


def __virtual__():
    return "k8s_object" if HAS_K8S else (False, "kubernetes python client not available")


def _resource(api_version, kind):
    kc = __salt__["config.option"]("kubernetes.kubeconfig")
    ctx = __salt__["config.option"]("kubernetes.context")
    client = dynamic.DynamicClient(config.new_client_from_config(config_file=kc, context=ctx))
    return client.resources.get(api_version=api_version, kind=kind)


def _exists(res, name, namespace):
    try:
        res.get(name=name, namespace=namespace)
        return True
    except NotFoundError:
        return False


def absent(name, api_version, kind, namespace=None, wait=True, timeout=1800, interval=10):
    ret = {"name": name, "result": True, "changes": {}, "comment": ""}
    res = _resource(api_version, kind)
    where = f"{kind} {namespace + '/' if namespace else ''}{name}"
    if not _exists(res, name, namespace):
        ret["comment"] = f"{where} is already absent"
        return ret
    ret["changes"] = {"deleted": where}
    if __opts__["test"]:
        ret["result"] = None
        ret["comment"] = f"{where} would be deleted"
        return ret
    res.delete(name=name, namespace=namespace)
    if not wait:
        ret["comment"] = f"{where} deletion requested"
        return ret
    start = time.time()
    while _exists(res, name, namespace):
        if time.time() - start > timeout:
            ret["result"] = False
            ret["comment"] = f"{where} still present after {timeout} s"
            return ret
        time.sleep(interval)
    ret["comment"] = f"{where} deleted in {int(time.time() - start)} s"
    return ret
