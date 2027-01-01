"""Local shared-edition authority and a worker for trusted demo art."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

WEB = Path(__file__).parent / "web"
TEMPLATE = (WEB / "tide.html").read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


REVISION = digest(TEMPLATE)


def render(seed):
    return TEMPLATE.replace(b"__SEED__", str(seed).encode())


def validate(data, seed):
    # This is a positive allowlist for the local demo ONLY. No arbitrary JS.
    if len(data) > 2 * 1024 * 1024 or data != render(seed):
        raise ValueError("Unexpected artwork")


class Editions:
    def __init__(self, directory, clock=time.time, generator=render):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.clock = clock
        self.generator = generator
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS editions (
                    edition TEXT PRIMARY KEY, version TEXT, seed INTEGER,
                    status TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
                    due REAL, fence INTEGER NOT NULL DEFAULT 0
                );
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.directory / "index.sqlite")
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def key(self):
        day = datetime.fromtimestamp(self.clock(), timezone.utc).date()
        return f"tide/{REVISION}/{day}/shared"

    def read(self, version, seed):
        try:
            data = (self.directory / f"{version}.html").read_bytes()
        except FileNotFoundError:
            return None
        if digest(data) == version and data == render(seed):
            return data
        return None

    def resolve(self, replace=False):
        with self.transaction() as db:
            key = self.key()
            db.execute("INSERT OR IGNORE INTO editions(edition,status,due) VALUES(?, 'queued',0)", (key,))
            row = db.execute("SELECT * FROM editions WHERE edition=?", (key,)).fetchone()
            version = row["version"]
            if version and self.read(version, row["seed"]) is None:
                version = None
                db.execute("UPDATE editions SET version=NULL WHERE edition=?", (key,))
            status = row["status"]
            if (status == "ready" and not version) or (replace and status in ("ready", "failed")):
                db.execute("UPDATE editions SET status='queued', attempt=0, due=0 WHERE edition=?", (key,))
                status = "queued"
            return dict(version=version, status=status, day=key.split("/")[2])

    def artifact(self, version):
        with self.transaction() as db:
            row = db.execute("SELECT seed FROM editions WHERE edition=? AND version=?",
                             (self.key(), version)).fetchone()
        return self.read(version, row["seed"]) if row else None

    def work(self):
        """Claim one due job. A crashed worker's lease expires after 90s."""
        with self.transaction() as db:
            key = self.key()
            row = db.execute("""SELECT * FROM editions WHERE edition=?
                AND status IN ('queued','running') AND due<=?""", (key, self.clock())).fetchone()
            if not row:
                return False
            if row["attempt"] >= 2:
                db.execute("UPDATE editions SET status='failed' WHERE edition=?", (key,))
                return False
            fence = row["fence"] + 1
            db.execute("""UPDATE editions SET status='running', fence=?, attempt=attempt+1,
                       due=? WHERE edition=?""", (fence, self.clock()+90, key))

        seed = secrets.randbits(32)
        try:
            data = self.generator(seed)
            validate(data, seed)
            version = digest(data)
            # Nothing is served until the index transaction publishes the digest.
            temp = self.directory / f"{secrets.token_hex(16)}.tmp"
            temp.write_bytes(data)
            temp.replace(self.directory / f"{version}.html")
        except Exception:
            with self.transaction() as db:
                db.execute("""UPDATE editions SET status=CASE WHEN attempt<2 THEN 'queued'
                           ELSE 'failed' END, due=? WHERE edition=? AND fence=? AND due>?""",
                           (self.clock()+300, key, fence, self.clock()))
            return False

        with self.transaction() as db:
            if key != self.key():
                return False
            return db.execute("""UPDATE editions SET version=?, seed=?, status='ready'
                WHERE edition=? AND fence=? AND status='running' AND due>?""",
                (version, seed, key, fence, self.clock())).rowcount == 1
