import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener
import json

from editions import digest
from server import APP, ART

client = build_opener(ProxyHandler({}))


@contextmanager
def running(directory):
    proc = subprocess.Popen([sys.executable, "server.py", "--data", directory],
                            stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL)
    try:
        if proc.stdout.readline().strip() != APP:
            raise RuntimeError("Local demo failed to start. Are ports 8000 and 8001 free?")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        proc.stdout.close()


def resolve():
    request = Request(APP + "/v1/components/tide/resolve", method="POST", headers={"Origin": APP})
    with client.open(request, timeout=2) as response:
        return json.load(response)


class HTTPTests(unittest.TestCase):
    def test_first_visit_and_process_restart(self):
        with tempfile.TemporaryDirectory() as data:
            with running(data):
                for path in ("/", "/app.js", "/style.css"):
                    with client.open(APP + path, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                with self.assertRaises(HTTPError) as error:
                    client.open(Request(APP + "/v1/components/tide/resolve", method="POST"))
                self.assertEqual(error.exception.code, 403)
                self.assertIsNone(resolve()["version"])
                for _ in range(50):
                    state = resolve()
                    if state["version"]:
                        break
                    time.sleep(.05)
                version = state["version"]
                self.assertTrue(version)
                with client.open(ART + "/art/" + version) as response:
                    self.assertIn("sandbox allow-scripts", response.headers["Content-Security-Policy"])
                    self.assertEqual(digest(response.read()), version)
                with client.open(APP + "/trusted-demo/" + version) as response:
                    self.assertIn("sandbox allow-scripts", response.headers["Content-Security-Policy"])
                    self.assertEqual(digest(response.read()), version)
                for path in ("/art/" + version, "/trusted-demo/unknown"):
                    with self.assertRaises(HTTPError) as error:
                        client.open(APP + path)
                    self.assertEqual(error.exception.code, 404)
            with running(data):
                self.assertEqual(resolve()["version"], version)
                with client.open(ART + "/art/" + version) as response:
                    self.assertEqual(digest(response.read()), version)
