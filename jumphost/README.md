# Jumphost variant: open-source Salt, saltext-vcf and custom Python

The same platform as the root of this repo, built with open-source Salt installed
on a jumphost instead of the Salt built into VCF 9.1. It uses the community
extensions [saltext-vcf](https://github.com/salt-extensions/saltext-vcf) and
[saltext-kubernetes](https://github.com/salt-extensions/saltext-kubernetes), plus
three custom states and one custom module for what the extensions do not cover.

Lab code, written for a nested VCF 9.1.2 lab with `saltext-vcf` 1.0.0. It is not
a supported product and it is not hardened.

## Custom code

| File | What it adds |
| --- | --- |
| `salt/_states/vcf_vpc.py` | State for an NSX VPC with its attachment, subnets and load balancer. Compares every field it receives. |
| `salt/_states/vcf_namespace.py` | State for a Supervisor namespace on an NSX VPC: storage limit and VM classes. Compares every field it receives. |
| `salt/_states/k8s_object.py` | State that deletes any Kubernetes object, custom resources included, and waits until it is gone. |
| `salt/_modules/vcf_supervisor.py` | Module that logs in to the Supervisor as `kubectl vsphere login` does and writes a kubeconfig at mode 600. |

The custom code reuses the connection helpers of `saltext-vcf`, so it reads the
same pillar and the same profiles as the extension's own modules.

## State files

| File | Purpose |
| --- | --- |
| `salt/demo/platform.sls` | VPC, namespace, segment |
| `salt/demo/cluster.sls` | Supervisor kubeconfig, then the VKS cluster |
| `salt/demo/handover.sls` | Argo CD registration and Application |
| `salt/demo/teardown.sls` | Removes everything in reverse order |
| `salt/demo/namespace-absent.sls` | Removes the namespace only |
| `salt/demo/manifests/` | The Kubernetes manifests applied on the Supervisor |

## Settings

- `pillar/vcf.sls`, from `pillar/vcf.sls.example`: vCenter and NSX addresses and
  credentials, as `saltext-vcf` profiles. Keep it out of Git, at mode 600.
- `pillar/kube.sls`, from `pillar/kube.sls.example`: the kubeconfig path and
  context for `saltext-kubernetes`. The same path is set as `kc` in
  `cluster.sls` and `teardown.sls`.

Values to change before a run: the NSX project id, the VPC profiles, the
Supervisor id, the storage policy id, the transport zone path, the Supervisor
address, the Argo CD namespace and the Git repo of the application.

## Run

Masterless, with `salt/` as the file root and `pillar/` as the pillar root:

```console
$ salt-call --local saltutil.sync_all
$ salt-call --local state.apply demo.platform test=True
$ salt-call --local state.apply demo.platform,demo.handover
$ salt-call --local state.apply demo.teardown
```
