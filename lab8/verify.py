"""Live container hardening audit and real persistence test (own local compose)."""
import json
import os
from pathlib import Path
import secrets
import subprocess
from urllib.request import urlopen

os.chdir(Path(__file__).resolve().parents[1])

OUT = Path('artifacts/labs4-8')
OUT.mkdir(parents=True, exist_ok=True)

def docker(*args):
    return subprocess.check_output(['docker', *args], text=True)

reports = []
for name in ('sdlc-lab8-site-app-1', 'sdlc-lab8-site-proxy-1'):
    obj = json.loads(docker('inspect', name))[0]
    host = obj['HostConfig']
    ports = host.get('PortBindings') or {}
    checks = {
        'non_root': obj['Config']['User'].split(':')[0] not in ('', '0', 'root'),
        'running': obj['State']['Running'],
        'read_only_root': host['ReadonlyRootfs'],
        'not_privileged': not host['Privileged'],
        'drop_all_capabilities': 'ALL' in host['CapDrop'],
        'no_new_privileges': any('no-new-privileges' in s for s in host['SecurityOpt']),
        'memory_limit': host['Memory'] > 0,
        'pid_limit': host['PidsLimit'] > 0,
        'cpu_limit': host['NanoCpus'] > 0,
        'loopback_ports_only': all(p['HostIp'] == '127.0.0.1' for entries in ports.values() for p in entries),
        'no_docker_socket': all('docker.sock' not in m['Source'] for m in obj['Mounts']),
        'backend_network': 'sdlc-lab8-site_backend' in obj['NetworkSettings']['Networks'],
        'expected_ports': ports == {} if name == 'sdlc-lab8-site-app-1' else ports == {'8080/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '4281'}]},
        'no_host_namespaces': host['NetworkMode'] != 'host' and host['PidMode'] != 'host' and host['IpcMode'] != 'host',
        'expected_mount': any(m['Destination'] == ('/data' if name == 'sdlc-lab8-site-app-1' else '/etc/nginx/nginx.conf') and m['Type'] == 'bind' and m['RW'] == (name == 'sdlc-lab8-site-app-1') for m in obj['Mounts']),
    }
    reports.append({'container': name, 'image_id': obj['Image'], 'checks': checks})
    assert all(checks.values()), reports[-1]
network = json.loads(docker('network', 'inspect', 'sdlc-lab8-site_backend'))[0]
assert network['Internal']
marker = 'Persistent verification ' + secrets.token_hex(8)
code = "import sqlite3,sys; db=sqlite3.connect('/data/site.sqlite3'); db.execute('INSERT OR REPLACE INTO objects VALUES(99,?)',(sys.argv[1],)); db.commit(); db.close()"
docker('exec', 'sdlc-lab8-site-app-1', 'python', '-c', code, marker)
before = urlopen('http://127.0.0.1:4281/vulnerabilities/sqli/?id=99', timeout=5).read().decode()
docker('compose', '--env-file', '.state/labs.env', '-f', 'lab8/compose.yaml', 'up', '-d', '--force-recreate', '--wait')
after = urlopen('http://127.0.0.1:4281/vulnerabilities/sqli/?id=99', timeout=5).read().decode()
assert marker in before and marker in after and before == after
report = {'runtime_audit': reports, 'internal_backend': network['Internal'], 'persistence': {'marker': marker, 'before': before, 'after_recreation': after, 'passed': before == after}}
(OUT/'lab8-verify.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
