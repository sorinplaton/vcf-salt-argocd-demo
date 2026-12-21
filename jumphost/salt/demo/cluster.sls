# the VKS cluster in salt-demo, applied on the Supervisor.
# The kubeconfig is refreshed on every run (Supervisor tokens last about 10 hours).
{# same path as kubernetes.kubeconfig in the pillar #}
{% set kc = '/path/to/kube/sup-salt-demo.config' %}

supervisor-kubeconfig:
  module.run:
    - vcf_supervisor.kubeconfig:
      - server: 10.1.1.165
      - path: {{ kc }}
      - namespace: salt-demo
      - profile: wld01

vks-salt-demo:
  kubernetes.manifest_present:
    - source: salt://demo/manifests/vks-salt-demo.yaml
    - kubeconfig: {{ kc }}
    - context: supervisor
    # Right after the namespace is created, the Supervisor may still be publishing its
    # VPC load balancer; the admission webhook refuses the cluster until then.
    - retry:
        attempts: 10
        interval: 30
    - require:
      - module: supervisor-kubeconfig
