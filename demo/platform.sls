# Salt builds the platform on wld01: NSX VPC -> Supervisor namespace on that VPC -> NSX segment.
# Pure state file: only built-in Salt functions (http.query), so it runs on the Salt that ships with VCF 9.1.
{% from 'demo/conn.jinja' import nsx, NSX, VC, VCH, JSON, q with context %}
{% set project = '38cbb16a-ab34-46b3-848d-df1e65d3f912' %}
{% set pp = '/orgs/default/projects/' ~ project %}
{% set vpc_path = '/policy/api/v1' ~ pp ~ '/vpcs/vpc-salt-demo' %}
{% set tag = [{'scope': 'managed-by', 'tag': 'salt'}] %}
{% set A = {'username': nsx.username, 'password': nsx.password, 'verify_ssl': False} %}

{# Each object: the wanted fields, compared with what the API returns now. #}
{% set objects = [
  ('vpc-salt-demo', NSX ~ vpc_path,
     {'private_ips': ['10.31.31.0/24'], 'description': 'Managed by Salt',
      'vpc_service_profile': pp ~ '/vpc-service-profiles/default--east-1'}),
  ('vpc-salt-demo-attachment', NSX ~ vpc_path ~ '/attachments/default',
     {'vpc_connectivity_profile': pp ~ '/vpc-connectivity-profiles/default--east-1'}),
  ('vpc-salt-demo-subnet-web', NSX ~ vpc_path ~ '/subnets/web',
     {'access_mode': 'Private', 'ipv4_subnet_size': 32}),
  ('vpc-salt-demo-load-balancer', NSX ~ vpc_path ~ '/vpc-lbs/default',
     {'enabled': True, 'size': 'SMALL', 'connectivity_path': pp ~ '/vpcs/vpc-salt-demo'}),
] %}

{% for id, url, want in objects %}
{% set have = q(url, decode=True, decode_type='json', status=True, **A) %}
{% set cur = have.get('dict', {}) if have.get('status') == 200 else {} %}
{% set diff = [] %}
{% for k, v in want.items() if cur.get(k) != v %}{% do diff.append(k) %}{% endfor %}
{% if diff %}
{% set body = dict(want) %}
{% if not cur %}{% do body.update({'tags': tag}) %}{% endif %}
{% if id == 'vpc-salt-demo-load-balancer' and not cur %}{% do body.update({'resource_type': 'LBService', 'relax_scale_validation': True}) %}{% endif %}
{{ id }}:
  http.query:
    - name: {{ url }}
    - method: PATCH
    - data: '{{ body | json }}'
    - header_dict: {{ JSON | json }}
    - username: {{ nsx.username }}
    - password: {{ nsx.password | json }}
    - verify_ssl: False
    - status: 200
    # {{ 'created' if not cur else 'drift on: ' ~ diff | join(', ') }}
{% else %}
{{ id }}:
  test.succeed_without_changes:
    - name: {{ id }} matches the requested state
{% endif %}
{% endfor %}

{# ---- Supervisor namespace on the VPC (vCenter namespaces v2 API) ---- #}
{% set ns_url = VC ~ '/api/vcenter/namespaces/instances/v2' %}
{% set ns_storage = [{'policy': '28eec8dc-fc68-4386-9846-258491e03daf', 'limit': 100000}] %}
{% set ns_classes = ['best-effort-medium', 'best-effort-small'] %}
{% set ns = q(ns_url ~ '/salt-demo', header_dict=VCH, verify_ssl=False, decode=True, decode_type='json', status=True) %}
{% if ns.get('status') != 200 %}
salt-demo:
  http.query:
    - name: {{ ns_url }}
    - method: POST
    - data: '{{ {'namespace': 'salt-demo', 'supervisor': 'c2dcc9ea-e5be-40ed-bcb4-1ec1755e5644', 'description': 'Managed by Salt',
                 'network_spec': {'network_provider': 'NSX_VPC', 'vpc_network': {'vpc': pp ~ '/vpcs/vpc-salt-demo', 'default_subnet_size': 32}},
                 'storage_specs': ns_storage, 'vm_service_spec': {'vm_classes': ns_classes}} | json }}'
    - header_dict: {{ VCH | json }}
    - verify_ssl: False
    - status: 204
    - require:
      - vpc-salt-demo-load-balancer
{% else %}
{% set have_storage = [] %}
{% for s in ns['dict'].get('storage_specs', []) %}{% do have_storage.append({'policy': s.policy, 'limit': s.get('limit')}) %}{% endfor %}
{% set have_classes = ns['dict'].get('vm_service_spec', {}).get('vm_classes', []) | sort %}
{% if have_storage != ns_storage or have_classes != ns_classes %}
salt-demo:
  http.query:
    - name: {{ VC }}/api/vcenter/namespaces/instances/salt-demo
    - method: PATCH
    - data: '{{ {'storage_specs': ns_storage, 'vm_service_spec': {'vm_classes': ns_classes}} | json }}'
    - header_dict: {{ VCH | json }}
    - verify_ssl: False
    - status: 204
    # drift on: {{ 'storage ' if have_storage != ns_storage else '' }}{{ 'vm_classes' if have_classes != ns_classes else '' }}
{% else %}
salt-demo:
  test.succeed_without_changes:
    - name: salt-demo matches the requested state
{% endif %}
{% endif %}

{% if ns.get('status') != 200 or ns['dict'].get('config_status') != 'RUNNING' %}
# The next states need the namespace network to be ready.
salt-demo-running:
  http.wait_for_successful_query:
    - name: {{ ns_url }}/salt-demo
    - header_dict: {{ VCH | json }}
    - verify_ssl: False
    - match: '"config_status":\s*"RUNNING"'
    - match_type: pcre
    - wait_for: 600
    - request_interval: 10
    - require:
      - salt-demo
{% else %}
salt-demo-running:
  test.succeed_without_changes:
    - name: salt-demo is RUNNING
{% endif %}

{# ---- NSX segment ---- #}
{% set seg_url = NSX ~ '/policy/api/v1/infra/segments/seg-salt-demo' %}
{% set seg_want = {'transport_zone_path': '/global-infra/sites/site-a-wld01/enforcement-points/default/transport-zones/d7244067-d59d-48ff-99a3-7c21232dac8e', 'description': 'Managed by Salt'} %}
{% set seg = q(seg_url, decode=True, decode_type='json', status=True, **A) %}
{% set segc = seg.get('dict', {}) if seg.get('status') == 200 else {} %}
{% set gw = (segc.get('subnets') or [{}])[0].get('gateway_address') %}
{% if not segc or gw != '10.1.241.1/28' or segc.get('transport_zone_path') != seg_want.transport_zone_path %}
seg-salt-demo:
  http.query:
    - name: {{ seg_url }}
    - method: PATCH
    - data: '{{ dict(seg_want, subnets=[{'gateway_address': '10.1.241.1/28'}], display_name='seg-salt-demo', tags=tag) | json }}'
    - header_dict: {{ JSON | json }}
    - username: {{ nsx.username }}
    - password: {{ nsx.password | json }}
    - verify_ssl: False
    - status: 200
    - require:
      - salt-demo-running
{% else %}
seg-salt-demo:
  test.succeed_without_changes:
    - name: seg-salt-demo matches the requested state
{% endif %}
