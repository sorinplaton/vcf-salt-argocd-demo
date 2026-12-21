# register vks-salt-demo with Argo CD and seed the podinfo Application.
include:
  - demo.cluster

argocd-handover:
  kubernetes.manifest_present:
    - source: salt://demo/manifests/argocd-handover.yaml
    - require:
      - kubernetes: vks-salt-demo
