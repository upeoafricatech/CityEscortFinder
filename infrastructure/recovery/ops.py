"""Run from the Compose project root. Only 'drill' uses ephemeral storage."""
import argparse
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import monitor
from snapshot import HERE, backup, recover_file, restore
from vault import NAME, prune, snapshots


def settings():
    root = Path(os.environ["CEF_BACKUP_ROOT"]).resolve(strict=True)
    file = Path(os.environ["CEF_BACKUP_KEY_FILE"]).resolve(strict=True)
    if not root.is_dir() or any(p.is_relative_to(HERE.parents[1]) for p in (root, file)):
        raise ValueError("Use external locations")
    if file.is_relative_to(root) or not file.is_file() or file.stat().st_size != 32:
        raise ValueError("Invalid key file")
    if os.name == "posix" and any(p.stat().st_mode & 0o077 for p in (root, file)):
        raise ValueError("Restrict backup access")
    return root, file.read_bytes()


def cycle(root, key, *, compare_current=False):
    result = backup(root, key, compare_current=compare_current)
    print(json.dumps(result), flush=True)
    prune(root, key)
    return result


def watch(root, key, endpoint):
    # A slow restore must not suppress periodic alerts.
    job = None
    failed = False
    retry_at = 0
    with ThreadPoolExecutor(max_workers=1) as pool:
        while True:
            if job and job.done():
                failed = job.exception() is not None
                retry_at = time.monotonic() + (900 if failed else 0)
                job = None
            issues = monitor.check(root, key)
            if failed:
                issues.append("backup-failed")
            if (not job and time.monotonic() >= retry_at and "backup-unavailable" not in issues
                    and monitor.age(root, key) >= monitor.INTERVAL):
                job = pool.submit(cycle, root, key)
            monitor.report(issues, endpoint)
            # A failed receiver must never leave a fresh healthy signal in the console.
            try:
                seconds = float("inf") if "backup-unavailable" in issues else monitor.age(root, key)
                monitor.publish_status(issues, seconds)
            except Exception:
                # Keep the backup loop alive even when the console is unavailable.
                print("Readiness heartbeat unavailable", file=sys.stderr, flush=True)
            time.sleep(60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["drill", "backup", "check", "watch", "restore", "recover-file"])
    parser.add_argument("--generation")
    parser.add_argument("--media", nargs=2, metavar=("MODEL", "UUID"))
    parser.add_argument("--retain-isolated-volumes", action="store_true")
    parser.add_argument("--compare-current", action="store_true",
                        help="Compare restored publication state with the running source before cutover.")
    args = parser.parse_args()
    if args.compare_current and args.action not in ("restore", "drill"):
        parser.error("--compare-current requires restore or drill")
    if args.action == "drill":
        with tempfile.TemporaryDirectory() as tmp:
            root, key = Path(tmp), os.urandom(32)
            result = cycle(root, key, compare_current=True)
            issues = monitor.check(root, key)
            monitor.report(issues)
            return int(bool(issues or result["offline_checks"]))
    endpoint = os.environ.get("CEF_HEARTBEAT_URL")
    try:
        root, key = settings()
        if args.action == "watch":
            if not endpoint:
                raise ValueError("Watch requires heartbeat")
            watch(root, key, endpoint)
        if args.action == "recover-file":
            if not args.media or not args.generation or not NAME.fullmatch(args.generation):
                raise ValueError("Explicit generation and media are required")
            recover_file(root/args.generation, key, *args.media)
            return 0
        if args.action == "restore":
            name = args.generation or snapshots(root)[0].name
            if not NAME.fullmatch(name):
                raise ValueError("Invalid generation")
            result = restore(root/name, key, keep=args.retain_isolated_volumes, compare_current=args.compare_current)
            print(json.dumps(result))
            return int(bool(result["offline_checks"]))
        if args.action == "backup":
            cycle(root, key)
        issues = monitor.check(root, key)
    except Exception:  # noqa: BLE001 - never emit private command output or webhook URLs
        issues = [args.action+"-failed"]
    monitor.report(issues, endpoint)
    return int(bool(issues))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - logs contain only fixed failure categories
        print("Operation or heartbeat failed", file=sys.stderr)
        sys.exit(1)
