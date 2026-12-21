# Salt built into VCF 9.1: platform demo with a handover to Argo CD

State files and helper scripts for the blog post
"Salt builds the platform, Argo CD deploys the apps on VCF 9.1" on
[sorinplaton.github.io](https://sorinplaton.github.io/).

The demo runs on the Salt that ships inside VCF 9.1 (VMware Salt for VCF
Components), driven through its API. That Salt refuses custom Python modules, so
the build uses state files and Jinja only, with `http.query`.

One Salt job builds, on a workload domain whose Supervisor uses NSX VPC networking:

1. an NSX VPC with a subnet, an attachment and a load balancer
2. a Supervisor namespace on that VPC
3. an NSX segment
4. a VKS cluster
5. the handover: the cluster is registered in the Argo CD VCF Service and an
   Application is created. Argo CD then deploys podinfo.

This is lab code, written for a nested VCF 9.1.2 lab. It is not a supported
product and it is not hardened. Read every file before running it elsewhere.

The folder [`jumphost/`](jumphost/) holds a second variant: the same platform with
open-source Salt on a jumphost, `saltext-vcf` and custom Python states.

## Files

| File | Purpose |
| --- | --- |
| `raas.py` | Exchanges the API token for a bearer token and sends one call to `/raas/rpc` |
| `push.py` | Uploads `demo/` to the Salt environment `saltdemo` |
| `run.py` | Sends a job to the minion pod and prints one line per state |
| `jobs.py` | Lists the recent `state.apply` jobs |
| `demo/conn.jinja` | Connection settings read from pillar, vCenter session, Supervisor token |
| `demo/k8s.jinja` | Macros: server-side apply of a manifest, delete and wait |
| `demo/platform.sls` | VPC, namespace, segment |
| `demo/cluster.sls` | VKS cluster |
| `demo/handover.sls` | RoleBinding, Argo CD registration, Application |
| `demo/teardown.sls` | Removes everything in reverse order |
| `demo/manifests/` | The Kubernetes manifests applied on the Supervisor |

## Requirements

- VCF 9.1 with VCF Single Sign-On configured and Salt RaaS joined to it
- A custom VCF role with Salt RaaS > Config Admin, and an API client with an API token
- A Supervisor with NSX VPC networking and the Argo CD VCF Service
- Python 3 and `curl` on the machine that runs the scripts

## Settings

Two files hold the settings. Both are ignored by Git.

- `api-token.env`, from `api-token.env.example`: the token URL of the identity
  broker and the API token.
- `pillar.json`, from `pillar.example.json`: the vCenter, NSX and Supervisor
  addresses and credentials. They are sent as pillar data with each job, so they
  can appear wherever the built-in Salt records a job. Use a dedicated account.

`VCF_TOKEN_FILE` and `VCF_PILLAR_FILE` point to other locations. `VCF_FLEET` and
`VCF_GW` set the fleet FQDN and the address that serves it.

Values to change in the state files and manifests before a run: the NSX project
id, the VPC profiles, the storage policy id, the VM classes, the Argo CD
namespace and the Git repo of the application.

## Run

```console
$ python3 push.py
$ python3 run.py state.apply demo.platform,demo.handover
$ python3 run.py state.apply demo.platform test=True
$ python3 run.py state.apply demo.teardown
```

A dry run (`test=True`) on a platform that does not exist yet still waits: the
state `salt-demo-running` polls for its full `wait_for` of 600 seconds, then
reports `WOULD`. On an existing platform the dry run returns at once.
