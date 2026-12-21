# The handover: register vks-salt-demo with Argo CD and seed the podinfo Application.
{% from 'demo/conn.jinja' import SUP, K8S with context %}
{% from 'demo/k8s.jinja' import apply with context %}
include:
  - demo.cluster

{{ apply('argocd-rolebinding', 'demo/manifests/rolebinding.yaml', 'rolebindings', SUP, K8S, require='vks-salt-demo') }}
{{ apply('argocd-registration', 'demo/manifests/managedentity.yaml', 'managedentities', SUP, K8S, require='argocd-rolebinding') }}
{{ apply('podinfo-application', 'demo/manifests/application.yaml', 'applications', SUP, K8S, require='argocd-registration') }}
