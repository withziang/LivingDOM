import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from editions import Editions, digest, render


class EditionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 12 * 3600
        self.generate = Mock(side_effect=render)
        self.store = Editions(tmp.name, lambda: self.now, self.generate)

    def publish(self):
        self.store.resolve()
        self.assertTrue(self.store.work())
        return self.store.resolve()["version"]

    def test_concurrent_visits_and_restart(self):
        def visit(_):
            self.store.resolve()
            self.store.work()

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(visit, range(100)))
        self.generate.assert_called_once()
        version = self.store.resolve()["version"]
        fresh = Editions(self.store.directory, lambda: self.now, self.generate)
        for _ in range(10):
            self.assertEqual(fresh.resolve()["version"], version)
            self.assertFalse(fresh.work())
        self.assertEqual(digest(fresh.artifact(version)), version)
        self.generate.assert_called_once()

    def test_reject_unknown_html_and_bound_retries(self):
        version = self.publish()
        self.generate.side_effect = lambda seed: b"<script>unexpected()</script>"
        self.store.resolve(replace=True)
        self.assertFalse(self.store.work())
        self.now += 299
        self.assertFalse(self.store.work())
        self.now += 1
        self.assertFalse(self.store.work())
        self.assertEqual(self.store.resolve()["status"], "failed")
        self.now += 301
        self.assertFalse(self.store.work())
        self.assertEqual(self.generate.call_count, 3)
        self.assertEqual(self.store.resolve()["version"], version)
        self.assertEqual(digest(self.store.artifact(version)), version)

    def test_corruption(self):
        version = self.publish()
        (self.store.directory / f"{version}.html").write_bytes(b"bad")
        self.assertIsNone(self.store.artifact(version))
        self.assertIsNone(self.store.resolve()["version"])
        self.assertTrue(self.store.work())

    def test_midnight(self):
        def late(seed):
            self.now += 86400
            return render(seed)
        self.store.resolve()
        self.generate.side_effect = late
        self.assertFalse(self.store.work())
        self.assertIsNone(self.store.resolve()["version"])

    def test_stale_worker_cannot_replace_winner(self):
        def slow(seed):
            self.now += 91
            self.generate.side_effect = render
            self.assertTrue(self.store.work())
            self.winner = self.store.resolve()["version"]
            return render(seed)
        self.store.resolve()
        self.generate.side_effect = slow
        self.assertFalse(self.store.work())
        self.assertEqual(self.store.resolve()["version"], self.winner)
