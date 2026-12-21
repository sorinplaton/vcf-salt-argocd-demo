# Salt builds the platform on wld01.
# Order: NSX VPC and subnet -> Supervisor namespace on that VPC -> NSX segment.
# Run:   salt-call --local saltutil.sync_states && salt-call --local state.apply demo.platform test=True
{% set project = '38cbb16a-ab34-46b3-848d-df1e65d3f912' %}
{% set pp = '/orgs/default/projects/' ~ project %}

vpc-salt-demo:
  vcf_vpc.present:
    - project: {{ project }}
    - private_ips: [10.31.31.0/24]
    - service_profile: {{ pp }}/vpc-service-profiles/default--east-1
    - connectivity_profile: {{ pp }}/vpc-connectivity-profiles/default--east-1
    - subnets:
        - id: web
          access_mode: Private
          ipv4_subnet_size: 32
    - load_balancer:
        size: SMALL
    - profile: wld01

salt-demo:
  vcf_namespace.present:
    - supervisor: c2dcc9ea-e5be-40ed-bcb4-1ec1755e5644
    - vpc: {{ pp }}/vpcs/vpc-salt-demo
    - storage_policy: 28eec8dc-fc68-4386-9846-258491e03daf
    - storage_limit_mb: 100000
    - vm_classes: [best-effort-small, best-effort-medium]
    - profile: wld01
    - require:
      - vcf_vpc: vpc-salt-demo

seg-salt-demo:
  vcf_nsx_segment.present:
    - profile: wld01
    - display_name: seg-salt-demo
    - transport_zone_path: /global-infra/sites/site-a-wld01/enforcement-points/default/transport-zones/d7244067-d59d-48ff-99a3-7c21232dac8e
    - subnets:
        - gateway_address: 10.1.241.1/28
    - require:
      - vcf_namespace: salt-demo
