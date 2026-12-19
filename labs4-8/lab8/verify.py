"""Check live Compose services and persistence in the chosen lab project."""

import json
from pathlib import Path
import secrets
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
COMPOSE = ("compose", "-f", str(ROOT / "compose.yml"))


def docker(*args):
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


def inspect_service(name):
    container = docker(*COMPOSE, "ps", "-q", name)
    if not container or "\n" in container:
        raise RuntimeError(f"Expected one running {name} container")
    return json.loads(docker("inspect", container))[0]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_service(container, user, memory_mib, pids):
    host = container["HostConfig"]
    name = container["Name"].lstrip("/")
    require(container["State"]["Health"]["Status"] == "healthy", f"{name} is unhealthy")
    require(container["Config"]["User"] == user, f"{name} user differs")
    require(host["ReadonlyRootfs"] and not host["Privileged"], f"{name} permissions differ")
    require("ALL" in host["CapDrop"] and not host["CapAdd"], f"{name} capabilities differ")
    require("no-new-privileges:true" in host["SecurityOpt"], f"{name} allows privilege changes")
    require(host["PidsLimit"] == pids, f"{name} PID limit differs")
    require(host["Memory"] == memory_mib * 1024 ** 2, f"{name} memory limit differs")
    require(host["NanoCpus"] == 1_000_000_000, f"{name} CPU limit differs")
    require(not any("docker.sock" in m["Source"] for m in container["Mounts"]), "Docker socket exposed")
    secret_mounts = [m for m in container["Mounts"] if m["Destination"].startswith("/run/secrets/")]
    require(all(not mount["RW"] for mount in secret_mounts), f"{name} has writable secrets")
    secret_files = {mount["Destination"] for mount in secret_mounts}
    expected = {"/run/secrets/app_password"}
    if user == "70:70":
        expected.add("/run/secrets/db_password")
    require(secret_files == expected, f"{name} secret mounts differ")
    env = container["Config"]["Env"]
    require(not any(item.startswith(("POSTGRES_PASSWORD=", "LAB8_APP_PASSWORD=")) for item in env),
            f"{name} received a password as a variable")
    print(f"PASS {name}: healthy, uid:gid={user}, memory={memory_mib} MiB, pids={pids}, cpu=1")
    print("     read-only root, no privileges/caps, read-only secret files, no Docker socket")


def check_db(db, project):
    check_service(db, "70:70", 384, 128)
    networks = db["NetworkSettings"]["Networks"]
    internal = f"{project}_database"
    require(set(networks) == {internal}, "Unexpected network on PostgreSQL")
    network = json.loads(docker("network", "inspect", internal))[0]
    require(network["Internal"], "Database network is external")
    require(not any(db["NetworkSettings"]["Ports"].values()), "Published database port")
    volumes = [m["Name"] for m in db["Mounts"] if m["Type"] == "volume"
               and m["Destination"] == "/var/lib/postgresql/data" and m["RW"]]
    require(volumes == [f"{project}_db_data"], "Unexpected PostgreSQL data volume")
    print(f"PASS {internal} internal, no published database ports, volume={volumes[0]}")
    query = """
        SELECT rolsuper, rolcreatedb, rolcreaterole,
               has_table_privilege(rolname,'notes','SELECT'),
               has_table_privilege(rolname,'notes','INSERT'),
               has_table_privilege(rolname,'notes','UPDATE'),
               has_table_privilege(rolname,'notes','DELETE'),
               has_table_privilege(rolname,'notes','TRUNCATE')
          FROM pg_roles WHERE rolname='lab8_app'
    """
    grants = docker("exec", db["Id"], "psql", "-At", "-U", "postgres", "-d", "lab8", "-c", query)
    require(grants == "f|f|f|t|t|f|f|f", "Unexpected application privileges")
    print("PASS lab8_app: SELECT and INSERT only among checked grants, no administrative rights")


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def check_http(site, marker):
    client = build_opener(ProxyHandler({}), NoRedirects())

    def request(path, status, note=None, *, origin=site):
        body = urlencode({"body": note}).encode("ascii") if note is not None else None
        req = Request(site + path, data=body, headers={"Origin": origin})
        try:
            response = client.open(req, timeout=8)
        except HTTPError as error:
            response = error
        with response:
            require(response.status == status, f"{path} expected {status}, got {response.status}")
            require(response.headers["Cache-Control"] == "no-store", "Unexpected cache policy")
            return response.read().decode("utf-8")

    require(json.loads(request("/health", 200)) == {"status": "ok"}, "Database query failed")
    request("/", 200)
    request("/notes", 403, "note", origin="http://other.invalid")
    request("/notes", 400, "  ")
    request("/notes", 400, "x" * 241)
    request("/notes", 303, marker)
    require(marker in request("/", 200), "The note was not saved")
    print(f"PASS {site}/, /health=200, invalid origin=403, invalid lengths=400, new note=303")


def main():
    project = json.loads(docker(*COMPOSE, "config", "--format", "json"))["name"]
    require(project.startswith("sdlc8-"), "Select a dedicated sdlc8- Compose project")
    web = inspect_service("web")
    db = inspect_service("db")
    check_service(web, "10001:10001", 256, 64)
    check_db(db, project)
    ports = web["NetworkSettings"]["Ports"]["8080/tcp"]
    require(len(ports) == 1 and ports[0]["HostIp"] == "127.0.0.1", "Unexpected web port binding")
    require(set(web["NetworkSettings"]["Networks"]) == {f"{project}_frontend", f"{project}_database"},
            "Web service networks differ")
    site = "http://127.0.0.1:" + ports[0]["HostPort"]
    marker = "Lab 8 - persistence check " + secrets.token_hex(5)
    check_http(site, marker)

    docker(*COMPOSE, "up", "--no-deps", "--force-recreate", "--wait", "--wait-timeout", "90", "db")
    new_db = inspect_service("db")
    require(db["Id"] != new_db["Id"], "PostgreSQL was not recreated")
    check_db(new_db, project)
    client = build_opener(ProxyHandler({}), NoRedirects())
    with client.open(site + "/", timeout=8) as response:
        require(marker in response.read().decode("utf-8"), "The note was lost")
    print(f"PASS db {db['Id'][:12]} -> {new_db['Id'][:12]}, note survived: {marker}")
    print("PASS runtime audit and persistence")


if __name__ == "__main__":
    main()
