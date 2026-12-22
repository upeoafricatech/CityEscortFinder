"""Compose host operations, without mounting the Docker socket in any app."""
import io
import json
import os
import re
import subprocess as sp
import tarfile
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID

from vault import PARTS, manifest, read, seal

HERE = Path(__file__).resolve().parent
PROBE = (HERE / "probe.py").read_text()
MEDIA = "/var/lib/directory-media"
COMPOSE = ["docker", "compose"]
PG = "postgres:17-alpine"
REDIS = "redis:7.4-alpine"
EXTRACT = (
    "import tarfile,sys,os;tarfile.open(fileobj=sys.stdin.buffer,mode='r|').extractall("
    "os.environ['PRIVATE_MEDIA_ROOT'],filter='data')"
)


def execute(*args, timeout=60):
    return sp.check_output(args, timeout=timeout, stderr=sp.DEVNULL).decode().strip()


def inside(service, *args):
    return [*COMPOSE, "exec", "-T", service, *args]


def image():
    service = execute(*COMPOSE, "ps", "-q", "api")
    return execute("docker", "inspect", "-f", "{{.Image}}", service)


def encrypt(key, path, command):
    with sp.Popen(command, stdout=sp.PIPE, stderr=sp.DEVNULL) as process:
        seal(key, path, process.stdout)
        if process.wait():
            raise RuntimeError("Backup failed")


def feed(key, path, command):
    with sp.Popen(command, stdin=sp.PIPE, stdout=sp.DEVNULL, stderr=sp.DEVNULL) as process:
        read(key, path, process.stdin)
        process.stdin.close()
        if process.wait():
            raise RuntimeError(f"Recovery failed for {path.name}")


def capture(folder, key):
    api = image()
    files = json.loads(execute(*inside("api", "python", "-c", PROBE, "media"), timeout=3600))
    with sp.Popen(inside("api", "python", "-c", PROBE, "source"),
                  stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL) as source:
        token = source.stdout.readline().decode().strip()
        if not re.fullmatch(r"[a-fA-F0-9-]+", token):
            raise RuntimeError("Snapshot unavailable")
        encrypt(key, folder/"database", inside("postgres", "pg_dump", "-U", "directory",
                "--snapshot", token, "-Fc", "directory"))
        result, _ = source.communicate(b"dumped\n", timeout=3600)
        if source.returncode:
            raise RuntimeError("Database inventory failed")
        tables = json.loads(result)
    encrypt(key, folder/"media", inside("api", "tar", "-C", MEDIA, "-cf", "-", "."))
    encrypt(key, folder/"scheduler", inside("scheduler", "python", "-c",
        "import sqlite3,sys; c=sqlite3.connect('file:/var/lib/celery/schedule?mode=ro',uri=True);"
        "sys.stdout.buffer.write(c.serialize())"))
    encrypt(key, folder/"redis", inside("redis", "sh", "-ec",
        """p=$(mktemp /dev/shm/cef.XXXXXXXX)
trap 'rm -f "$p"' EXIT
redis-cli --rdb "$p" >/dev/null
cat "$p" """))
    metadata = {"image": api, "tables": tables, "files": files,
                "sizes": {name: (folder/name).stat().st_size for name in PARTS}}
    seal(key, folder/"manifest", io.BytesIO(json.dumps(metadata).encode()))


def isolated(image_id, *args):
    return ["docker", "run", "--rm", "-i", "--pull=never", "--network=none",
            "--log-driver=none", "--read-only", "--tmpfs", "/tmp:mode=1777", image_id, *args]


def cleanup(container, volumes, prefix):
    # Docker can acknowledge stop before --rm has detached a named volume.
    if container:
        execute("docker", "stop", "-t", "20", container)
    remaining = set(volumes)
    for _ in range(12):
        for name in tuple(remaining):
            if name not in (prefix+"-db", prefix+"-media"):
                raise RuntimeError("Unexpected recovery volume")
            label = execute("docker", "volume", "inspect", "-f",
                            '{{index .Labels "cef.recovery"}}', name)
            if label != prefix:
                raise RuntimeError("Unexpected recovery label")
            try:
                execute("docker", "volume", "rm", name)
            except sp.CalledProcessError:
                continue
            remaining.remove(name)
        if not remaining:
            return
        time.sleep(1)
    raise RuntimeError("Recovery volume cleanup incomplete")


def compare_visibility(client):
    # Neither the restored nor the current digest belongs in operator logs.
    command = ("python", "-c", PROBE, "visibility")
    try:
        restored = execute(*client, *command, timeout=3600)
        current = execute(*inside("api", *command), timeout=3600)
    except (OSError, sp.SubprocessError):
        return "unavailable"
    if not all(re.fullmatch("[0-9a-f]{64}", value) for value in (restored, current)):
        return "unavailable"
    return "matched" if current == restored else "changed"


def restore(folder, key, *, keep=False, compare_current=False):
    started = time.monotonic()
    info = manifest(key, folder, full=True)
    api = info["image"]
    if not re.fullmatch("sha256:[0-9a-f]{64}", api):
        raise ValueError("Invalid image")
    # These are evidence only. Never boot a worker or load old jobs.
    feed(key, folder/"redis", isolated(REDIS, "sh", "-ec", "cat >/tmp/rdb && redis-check-rdb /tmp/rdb"))
    feed(key, folder/"scheduler", isolated(api, "python", "-c",
        "import sys,sqlite3;open('/tmp/s','wb').write(sys.stdin.buffer.read());"
        "c=sqlite3.connect('/tmp/s');sys.exit(c.execute('pragma integrity_check').fetchone()!=('ok',))"))
    prefix = "cef-restore-" + os.urandom(8).hex()
    db = prefix + "-db"
    media = prefix + "-media"
    created = []
    container = None
    success = False
    try:
        for volume in (db, media):
            if volume in execute("docker", "volume", "ls", "-q").splitlines():
                raise RuntimeError("Volume exists")
            execute("docker", "volume", "create", "--label", "cef.recovery="+prefix, volume)
            created.append(volume)
        container = execute("docker", "run", "-d", "--rm", "--pull=never", "--network=none",
            "--log-driver=none", "-v", db+":/var/lib/postgresql/data",
            "-e", "POSTGRES_USER=directory", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
            PG, "-c", "listen_addresses=127.0.0.1")
        for _ in range(60):
            try:
                execute("docker", "exec", container, "pg_isready", "-h", "127.0.0.1", "-U", "directory")
                break
            except sp.CalledProcessError:
                time.sleep(1)
        else:
            raise RuntimeError("Isolated database unavailable")
        feed(key, folder/"database", ["docker", "exec", "-i", container, "pg_restore",
            "-U", "directory", "-d", "directory", "--exit-on-error", "--no-owner", "--no-acl"])
        client = ["docker", "run", "--rm", "-i", "--pull=never", "--log-driver=none",
                  "--network=container:"+container, "--read-only", "--tmpfs", "/tmp:mode=1777",
                  "-e", "APP_ENV=test", "-e", "DATABASE_URL=postgresql://directory@127.0.0.1/directory",
                  "-e", "PRIVATE_MEDIA_ROOT="+MEDIA, "-v", media+":"+MEDIA, api]
        feed(key, folder/"media", [*client, "python", "-c", EXTRACT])
        if json.loads(execute(*client, "python", "-c", PROBE, "restore", timeout=3600)) != info["tables"]:
            raise RuntimeError("Database mismatch")
        if json.loads(execute(*client, "python", "-c", PROBE, "media", timeout=3600)) != info["files"]:
            raise RuntimeError("File mismatch")
        for args in (["migrate", "--check"], ["check_private_media"]):
            execute(*client, "python", "manage.py", *args, timeout=3600)
        # Production secrets are deliberately unavailable here. Report policy exceptions separately.
        checks = json.loads(execute(*client, "python", "-c", PROBE, "offline"))
        visibility = compare_visibility(client) if compare_current else "not-checked"
        if compare_current and visibility != "matched":
            checks.append("visibility-" + visibility)
        # Never leave trust authentication on a retained volume.
        execute("docker", "exec", container, "sh", "-ec",
                """printf 'recovery postgres directory\\n' > "$PGDATA/pg_ident.conf"
printf 'local all directory peer map=recovery\\nhost all all all reject\\n' > "$PGDATA/pg_hba.conf" """)
        success = True
    finally:
        cleanup(container, [] if success and keep else created, prefix)
    return {"tables": len(info["tables"]), "files": info["files"][0], "offline_checks": checks,
            "visibility_comparison": visibility,
            "seconds": round(time.monotonic()-started), "retained": prefix if keep else None}


def backup(root, key, *, compare_current=False):
    name = f"cef5-{int(time.time())}-{os.urandom(8).hex()}"
    with tempfile.TemporaryDirectory(dir=root, prefix=".staging-") as tmp:
        folder = Path(tmp)/name
        folder.mkdir(mode=0o700)
        capture(folder, key)
        report = restore(folder, key, compare_current=compare_current)
        folder.rename(root/name)
    return report

MEDIA_MODELS = ("profiles.ProfilePhoto", "profiles.ProfileVideo", "locations.AgencyPhoto", "locations.AgencyRosterMedia")


def recover_file(folder, key, model, item_id):
    """Authenticate first, then extract just one expected regular file in memory."""
    manifest(key, folder, full=True)
    pk = UUID(item_id).hex
    if model not in MEDIA_MODELS:
        raise ValueError("Invalid media type")
    expected = f"{model.split('.')[1].lower()}/{pk[:2]}/{pk}"
    data = None
    reader, writer = os.pipe()

    def decrypt():
        with os.fdopen(writer, "wb") as stream:
            read(key, folder/"media", stream)

    with ThreadPoolExecutor(max_workers=1) as pool, os.fdopen(reader, "rb") as stream:
        task = pool.submit(decrypt)
        with tarfile.open(fileobj=stream, mode="r|") as archive:
            for entry in archive:
                if entry.name.removeprefix("./") == expected:
                    if data is not None or not entry.isfile() or not 0 < entry.size <= 8*1024*1024:
                        raise ValueError("Invalid file")
                    data = archive.extractfile(entry).read()
        while stream.read(1024*1024):
            pass
        task.result()
    if not data:
        raise ValueError("File missing from backup")
    sp.run(inside("api", "python", "manage.py", "recover_private_media", model, pk),
           input=data, timeout=60, check=True, stderr=sp.DEVNULL)
