import io
import json
import json
import os
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import monitor
import ops
import snapshot
import vault
from cryptography.exceptions import InvalidTag


class Recovery(unittest.TestCase):
    def test_readiness_signal_is_redacted_and_reports_stale_backups(self):
        with patch("monitor.execute") as run:
            monitor.publish_status(["sensitive", "scan-backlog", "push-delivery"], float("inf"))
            status = json.loads(run.call_args.args[-1])
            self.assertIsNone(status["age"])
            self.assertEqual(status["issues"], [
                "backup-attention", "delivery-attention", "monitor-attention", "scan-attention",
            ])
            monitor.publish_status([], 90)
            status = json.loads(run.call_args.args[-1])
            self.assertEqual((status["age"], status["issues"]), (90, []))

    def test_visibility_drift_fails_closed_without_exposing_data(self):
        digest = "a" * 64
        for source, expected in (
            (digest, "matched"), ("b" * 64, "changed"), ("", "unavailable"),
            (snapshot.sp.CalledProcessError(1, ["private"]), "unavailable"),
        ):
            with patch("snapshot.execute", side_effect=[digest, source]) as execute:
                self.assertEqual(snapshot.compare_visibility(["isolated"]), expected)
                self.assertEqual(execute.call_args_list[0].args[0], "isolated")
                self.assertIn("api", execute.call_args_list[1].args)

    def test_local_drill_requires_visibility_match(self):
        with patch("sys.argv", ["ops.py", "drill"]), patch("ops.cycle") as cycle, \
                patch("monitor.check", return_value=[]), patch("monitor.report"):
            cycle.return_value = {"offline_checks": ["visibility-changed"]}
            self.assertEqual(ops.main(), 1)
            self.assertTrue(cycle.call_args.kwargs["compare_current"])

    def test_detach_retry_and_source_protection(self):
        prefix = "cef-restore-test"
        busy = snapshot.sp.CalledProcessError(1, ["docker"])
        with patch("snapshot.execute", side_effect=[prefix, busy, prefix, ""]) as docker, patch("snapshot.time.sleep"):
            snapshot.cleanup(None, [prefix+"-db"], prefix)
            self.assertEqual(docker.call_count, 4)
        with patch("snapshot.execute", return_value="other") as docker, self.assertRaises(RuntimeError):
            snapshot.cleanup(None, [prefix+"-media"], prefix)
        docker.assert_called_once()
        with patch("snapshot.execute") as docker, self.assertRaises(RuntimeError):
            snapshot.cleanup(None, ["database"], prefix)
        docker.assert_not_called()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = os.urandom(32)

    def sample(self, days=0):
        folder = self.root/f"cef5-{int(time.time())-days*86400}-0123456789abcdef"
        folder.mkdir()
        for part in vault.PARTS:
            vault.seal(self.key, folder/part, io.BytesIO(b"confidential"))
        data = {"sizes": {p: (folder/p).stat().st_size for p in vault.PARTS}}
        vault.seal(self.key, folder/"manifest", io.BytesIO(json.dumps(data).encode()))
        return folder

    def test_selected_file_only(self):
        folder = self.sample()
        pk = "ab"*16
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as archive:
            for name in ("other", f"./profilephoto/ab/{pk}"):
                entry = tarfile.TarInfo(name)
                entry.size = 4
                archive.addfile(entry, io.BytesIO(b"data"))
        buf.seek(0)
        (folder/"media").unlink()
        vault.seal(self.key, folder/"media", buf)
        (folder/"manifest").unlink()
        sizes = {p: (folder/p).stat().st_size for p in vault.PARTS}
        vault.seal(self.key, folder/"manifest", io.BytesIO(json.dumps({"sizes": sizes}).encode()))
        with patch("snapshot.sp.run") as run:
            snapshot.recover_file(folder, self.key, "profiles.ProfilePhoto", pk)
            self.assertEqual(run.call_args.kwargs["input"], b"data")
            for model in ("profiles.ProfileVideo", "../other"):
                with self.assertRaises(ValueError):
                    snapshot.recover_file(folder, self.key, model, pk)
            with self.assertRaises(InvalidTag):
                snapshot.recover_file(folder, os.urandom(32), "profiles.ProfilePhoto", pk)
            run.assert_called_once()

    def test_roundtrip(self):
        p = self.root/"media"
        content = b"private"*400000
        vault.seal(self.key, p, io.BytesIO(content))
        self.assertNotIn(b"private", p.read_bytes())
        out = io.BytesIO()
        vault.read(self.key, p, out)
        self.assertEqual(content, out.getvalue())

    def test_reject_before_starting_postgres(self):
        folder = self.sample()
        with patch("snapshot.execute") as cli:
            with self.assertRaises(InvalidTag):
                snapshot.restore(folder, os.urandom(32))
            file = folder/"database"
            file.write_bytes((folder/"redis").read_bytes())
            with self.assertRaises(InvalidTag):
                snapshot.restore(folder, self.key)
            file.write_bytes(b"short")
            with self.assertRaises(ValueError):
                snapshot.restore(folder, self.key)
            cli.assert_not_called()

    def test_keep_two_and_skip_foreign(self):
        old = self.sample(40)
        retained = [self.sample(22), self.sample(21), self.root/"other"]
        retained[-1].mkdir()
        vault.prune(self.root, self.key)
        self.assertFalse(old.exists())
        self.assertTrue(all(p.exists() for p in retained))
        self.sample()
        vault.prune(self.root, self.key)
        self.assertFalse(retained[0].exists())

    def test_abort_before_publication(self):
        with patch("snapshot.capture"), patch("snapshot.restore", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            snapshot.backup(self.root, self.key)
        self.assertFalse(list(self.root.iterdir()))

    @patch("monitor.http.client.HTTPSConnection")
    def test_stale_backup_and_alert(self, client):
        self.sample(1)
        with patch("monitor.services", return_value=["worker"]), patch("monitor.capacity", return_value=[]), \
                patch("monitor.certificate", return_value=["tls-expiry"]), patch("monitor.execute", side_effect=OSError):
            issues = monitor.check(self.root, self.key)
        self.assertTrue({"worker", "database-unavailable", "backup-stale", "tls-expiry"} <= set(issues))
        conn = client.return_value
        conn.getresponse.return_value.status = 204
        monitor.report(issues, "https://example.test/monitor")
        self.assertEqual(json.loads(conn.request.call_args.args[2])["issues"], issues)
        conn.getresponse.return_value.status = 302
        with self.assertRaises(RuntimeError):
            monitor.report(issues, "https://example.test/monitor")
        with self.assertRaises(ValueError):
            monitor.report(issues, "http://example.test/monitor")

    def test_failed_job_alert_and_backoff(self):
        from concurrent.futures import Future
        failed = Future()
        failed.set_exception(OSError("private"))
        with patch("ops.ThreadPoolExecutor") as executor, patch("monitor.publish_status") as publish, \
                patch("monitor.check", side_effect=lambda *_: []), patch("monitor.report") as report, \
                patch("ops.time.sleep", side_effect=[None, None, KeyboardInterrupt]):
            job = executor.return_value.__enter__.return_value.submit
            job.return_value = failed
            with self.assertRaises(KeyboardInterrupt):
                ops.watch(self.root, self.key, "https://example.test/monitor")
            job.assert_called_once()
            report.assert_called_with(["backup-failed"], "https://example.test/monitor")
            publish.assert_called_with(["backup-failed"], float("inf"))

    @unittest.skipUnless(os.environ.get("CEF_DOCKER_TEST") == "1", "requires local API image")
    def test_private_file_and_path_escape(self):
        for name in ("profilephoto/ab/abcd", "../escape"):
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w") as archive:
                item = tarfile.TarInfo(name)
                item.size = 7
                archive.addfile(item, io.BytesIO(b"fixture"))
            data.seek(0)
            path = self.root/name.split("/")[-1]
            vault.seal(self.key, path, data)
            cmd = snapshot.isolated(snapshot.image(), "python", "-c",
                "import os;os.mkdir('/tmp/media',0o700);os.environ['PRIVATE_MEDIA_ROOT']='/tmp/media';"
                + snapshot.EXTRACT + ";sys.exit(open('/tmp/media/profilephoto/ab/abcd','rb').read()!=b'fixture')")
            if name.startswith(".."):
                with self.assertRaises(RuntimeError):
                    snapshot.feed(self.key, path, cmd)
            else:
                snapshot.feed(self.key, path, cmd)
