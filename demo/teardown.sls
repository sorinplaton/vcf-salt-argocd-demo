# Tear down in reverse order: application, Argo CD registration, cluster, segment, namespace, VPC.
{% from 'demo/conn.jinja' import nsx, NSX, VC, VCH, SUP, K8S, JSON, q with context %}
{% from 'demo/k8s.jinja' import delete with context %}
{% set project = '38cbb16a-ab34-46b3-848d-df1e65d3f912' %}
{% set vpc = NSX ~ '/policy/api/v1/orgs/default/projects/' ~ project ~ '/vpcs/vpc-salt-demo' %}
{% set argo = SUP ~ '/apis/argoproj.io/v1alpha1/namespaces/argocd-gitops-9xsrd' %}
{% set svc = SUP ~ '/apis/argocd-service.vsphere.vmware.com/v1alpha1/namespaces/argocd-gitops-9xsrd' %}

{{ delete('podinfo-application-absent', argo ~ '/applications/podinfo-salt-demo', K8S) }}
{{ delete('argocd-registration-absent', svc ~ '/managedentities/vks-salt-demo', K8S, require='podinfo-application-absent-gone', wait_for=300) }}
{{ delete('argocd-rolebinding-absent', SUP ~ '/apis/rbac.authorization.k8s.io/v1/namespaces/salt-demo/rolebindings/argocd-gitops-k8s-sa-edit', K8S, require='argocd-registration-absent-gone', wait_for=120) }}
{{ delete('vks-cluster-absent', SUP ~ '/apis/cluster.x-k8s.io/v1beta2/namespaces/salt-demo/clusters/vks-salt-demo', K8S, require='argocd-rolebinding-absent-gone', wait_for=2400) }}
{{ delete('seg-salt-demo-absent', NSX ~ '/policy/api/v1/infra/segments/seg-salt-demo', JSON, require='vks-cluster-absent-gone', wait_for=120, auth=nsx) }}
{{ delete('salt-demo-absent', VC ~ '/api/vcenter/namespaces/instances/salt-demo', VCH, require='seg-salt-demo-absent-gone', wait_for=900) }}
# NSX refuses to delete a VPC that still has children: load balancer, subnet, attachment.
{{ delete('vpc-lb-absent', vpc ~ '/vpc-lbs/default', JSON, require='salt-demo-absent-gone', wait_for=300, auth=nsx) }}
{{ delete('vpc-subnet-absent', vpc ~ '/subnets/web', JSON, require='vpc-lb-absent-gone', wait_for=300, auth=nsx) }}
{{ delete('vpc-attachment-absent', vpc ~ '/attachments/default', JSON, require='vpc-subnet-absent-gone', wait_for=300, auth=nsx) }}
{{ delete('vpc-salt-demo-absent', vpc, JSON, require='vpc-attachment-absent-gone', wait_for=300, auth=nsx) }}
