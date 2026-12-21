# tear down in reverse order. Apps first (Argo CD prunes podinfo and its load
# balancer service), then the Argo CD registration, then the cluster, then the network.
{# same path as kubernetes.kubeconfig in the pillar #}
{% set kc = '/path/to/kube/sup-salt-demo.config' %}
{% set project = '38cbb16a-ab34-46b3-848d-df1e65d3f912' %}

supervisor-kubeconfig:
  module.run:
    - vcf_supervisor.kubeconfig:
      - server: 10.1.1.165
      - path: {{ kc }}
      - namespace: salt-demo
      - profile: wld01

podinfo-app-absent:
  k8s_object.absent:
    - name: podinfo-salt-demo
    - api_version: argoproj.io/v1alpha1
    - kind: Application
    - namespace: argocd-gitops-9xsrd
    - timeout: 600
    - require:
      - module: supervisor-kubeconfig

argocd-registration-absent:
  k8s_object.absent:
    - name: vks-salt-demo
    - api_version: argocd-service.vsphere.vmware.com/v1alpha1
    - kind: ManagedEntity
    - namespace: argocd-gitops-9xsrd
    - timeout: 300
    - require:
      - k8s_object: podinfo-app-absent

argocd-rolebinding-absent:
  k8s_object.absent:
    - name: argocd-gitops-k8s-sa-edit
    - api_version: rbac.authorization.k8s.io/v1
    - kind: RoleBinding
    - namespace: salt-demo
    - require:
      - k8s_object: argocd-registration-absent

vks-cluster-absent:
  k8s_object.absent:
    - name: vks-salt-demo
    - api_version: cluster.x-k8s.io/v1beta2
    - kind: Cluster
    - namespace: salt-demo
    - timeout: 2400
    - interval: 20
    - require:
      - k8s_object: argocd-rolebinding-absent

seg-salt-demo-absent:
  vcf_nsx_segment.absent:
    - name: seg-salt-demo
    - profile: wld01
    - require:
      - k8s_object: vks-cluster-absent

salt-demo-absent:
  vcf_namespace.absent:
    - name: salt-demo
    - profile: wld01
    - require:
      - vcf_nsx_segment: seg-salt-demo-absent

vpc-salt-demo-absent:
  vcf_vpc.absent:
    - name: vpc-salt-demo
    - project: {{ project }}
    - profile: wld01
    - require:
      - vcf_namespace: salt-demo-absent
