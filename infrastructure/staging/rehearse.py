"""Offline smoke test of local images and production routing. No external services or host ports."""
import json
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
NGINX = HERE.parent / "nginx"
ROOT = HERE.parents[1]

PROBE = """
import http.client
import time
for host, path, expected in (
    ("directory.test", "/health/ready", 200),
    ("directory.test", "/", 200),
    ("directory.test", "/manifest.webmanifest", 200),
    ("directory.test", "/admin/", 404),
    ("directory.test", "/static/admin/css/base.css", 404),
    ("directory.test", "/internal/", 404),
    ("directory.test", "/api/v1/billing/me/receipts/", 403),
    ("staff.test", "/", 302),
    ("staff.test", "/static/admin/css/base.css", 403),
    ("staff.test", "/admin/login/", 403),
    ("staff.test", "/api/v1/billing/me/receipts/", 404),
    ("unknown.test", "/", 421),
):
    for attempt in range(20):
        try:
            conn = http.client.HTTPConnection("nginx", timeout=10)
            conn.request("GET", path, headers={"Host": host})
            res = conn.getresponse()
            status = res.status
            res.read()
            conn.close()
            if status < 500:
                break
        except OSError:
            status = 0
        time.sleep(1)
    print(host, path, status)
    if status != expected:
        raise SystemExit("Unexpected status, expected " + str(expected))
"""


def rehearsal_routes():
    template = (NGINX / "prod.conf.template").read_text()
    # No TLS keys for the offline drill. Keep the HTTPS vhosts and drop port 80 redirects.
    output = re.sub(r"server \{[^{}]*?listen 80;.*?\n\}", "", template, flags=re.DOTALL)
    output = re.sub(r"^    ssl_.*?;\n", "", output, flags=re.MULTILINE)
    output = output.replace("listen 443 ssl;", "listen 80;")
    output = output.replace("${CONSOLE_ALLOWED_CIDR}", "127.0.0.1/32")
    return output.replace("${APP_DOMAIN}", "directory.test").replace("${CONSOLE_HOST}", "staff.test")


def check_private_overlay():
    files = ["compose.yml", "compose.prod.yml", "compose.scan.yml", "compose.private.yml"]
    # Interpolation sentinels are only used for config rendering. Never start these services.
    values = {}
    for name in files:
        for variable in re.findall(r"\$\{(\w+):\?", (ROOT / name).read_text()):
            values[variable] = "unused"
    values["STAGE_TLS_DIR"] = str(HERE)
    import os
    env = {**os.environ, **values, "COMPOSE_DISABLE_ENV_FILE": "1"}
    env.pop("COMPOSE_ENV_FILES", None)
    args = ["docker", "compose", "-p", "cef-private-stage"]
    for name in files:
        args.extend(["-f", str(ROOT / name)])
    plan = json.loads(subprocess.check_output([*args, "config", "--format", "json"], env=env))
    services = plan["services"]
    for name, service in services.items():
        if name == "nginx":
            ports = service["ports"]
            if len(ports) != 1 or ports[0].get("host_ip") != "127.0.0.1" or ports[0]["target"] != 443:
                raise RuntimeError("Unsafe private ingress")
        elif service.get("ports") or any(not plan["networks"][n].get("internal") for n in service["networks"]):
            raise RuntimeError("Unexpected exposure " + name)
        if name in {"api", "worker", "scheduler", "migrate"}:
            config = service["environment"]
            if (config["DARAJA_LIVE_ENABLED"] != "0" or config["WEB_PUSH_PRIVATE_KEY"]
                    or config["SMTP_HOST"] != "mail-disabled.invalid" or config["APP_ENV"] != "production"):
                raise RuntimeError("Unsafe stage provider configuration")
    print("Private overlay checked. Loopback TLS only, isolated application services.")


def main():
    check_private_overlay()
    project = "cef-drill-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix=project) as directory:
        tmp = Path(directory)
        shutil.copy(HERE / "compose.yml", tmp)
        shutil.copy(NGINX / "routes.conf", tmp)
        (tmp / "rehearsal.conf").write_text(rehearsal_routes(), encoding="utf-8")
        (tmp / "empty.env").touch()

        def run(*args, check=True):
            return subprocess.run(
                ["docker", "compose", "--env-file", "empty.env", "-p", project, "-f", "compose.yml", *args],
                cwd=tmp, capture_output=True, text=True, check=check,
            )

        plan = json.loads(run("config", "--format", "json").stdout)
        if (plan["name"] != project or not plan["networks"]["default"]["internal"]
                or any(s.get("ports") for s in plan["services"].values())):
            raise RuntimeError("Unsafe rehearsal configuration")
        try:
            run("up", "-d", "--pull", "never", "--no-build")
            api = ["exec", "-T", "api", "python"]
            run("exec", "-T", "nginx", "nginx", "-t")
            run("exec", "-T", "nginx", "wget", "-q", "-O", "/dev/null", "--header", "Host: staff.test",
                "http://127.0.0.1/static/admin/css/base.css")
            run(*api, "manage.py", "migrate", "--check")
            run(*api, "manage.py", "check")
            print(run(*api, "-c", PROBE).stdout)
            result = run(*api, "manage.py", "check_release", check=False)
            report = json.loads(result.stdout)
            checks = report["checks"]
            if (result.returncode != 1 or report["status"] != "blocked"
                    or "development-environment" not in checks["configuration"]
                    or any(checks.get(key) for key in ("migrations", "data", "safeguarding"))):
                raise RuntimeError("Unexpected gate result")
            print("Expected launch block", checks)
        except subprocess.CalledProcessError as exc:
            print(exc.stdout[-1200:], exc.stderr[-1200:])
            raise SystemExit("Rehearsal failed") from None
        finally:
            run("down", "--volumes", "--timeout", "3")
            print("Removed disposable rehearsal", project)


if __name__ == "__main__":
    main()
