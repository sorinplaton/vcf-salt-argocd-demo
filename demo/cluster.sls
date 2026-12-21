# The VKS cluster in salt-demo, applied on the Supervisor with server-side apply.
{% from 'demo/conn.jinja' import SUP, K8S with context %}
{% from 'demo/k8s.jinja' import apply with context %}
# Right after the namespace is created, the Supervisor may still be publishing its
# VPC load balancer. The admission webhook refuses the cluster until then, so retry.
{{ apply('vks-salt-demo', 'demo/manifests/cluster.yaml', 'clusters', SUP, K8S, retry=True) }}
