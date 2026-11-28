#!/usr/bin/env python3
"""Department Budget Manager server (Python standard library only)."""
import base64, datetime, hmac, json, os, re, sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = os.environ.get("BUDGET_DB", str(ROOT / "budget.db"))
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
PASSWORD = os.environ.get("APP_PASSWORD", "")
MAX_CENTS = 10**14
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")

def connect():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def integer(v, low, high):
    if type(v) is not int or not low <= v <= high:
        raise ValueError("Number out of range")
    return v

def text(v, limit, required=False):
    if not isinstance(v, str) or len(v.strip()) > limit or (required and not v.strip()):
        raise ValueError("Invalid text")
    return v.strip()

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body=b"", ctype="application/json", extra=()):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        for k, v in [("Content-Type", ctype), ("Content-Length", str(len(body))),
                     ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), *extra]:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        if not PASSWORD:
            # Local mode: reject other host names (blocks DNS rebinding).
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host in ("localhost", "127.0.0.1"):
                return True
            self.reply(403, {"error": "Forbidden"})
            return False
        try:
            raw = base64.b64decode(self.headers.get("Authorization", "")[6:]).decode()
            if hmac.compare_digest(raw.split(":", 1)[1].encode(), PASSWORD.encode()):
                return True
        except Exception:
            pass
        self.reply(401, {"error": "Login required"},
                   extra=[("WWW-Authenticate", 'Basic realm="Budget Manager"')])
        return False

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/":
            return self.reply(200, (ROOT / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path != "/api/data":
            return self.reply(404, {"error": "Not found"})
        with closing(connect()) as con:
            self.reply(200, {
                "departments": [dict(r) for r in con.execute(
                    "SELECT id, name, budget_cents AS budgetCents, created_at AS createdAt FROM departments")],
                "expenses": [dict(r) for r in con.execute(
                    "SELECT id, dept_id AS deptId, cents, date, note, created_at AS createdAt FROM expenses")]})

    def do_PUT(self):
        self.write()

    def do_DELETE(self):
        self.write()

    def write(self):
        if not self.allowed():
            return
        # A custom header cannot be sent cross-site without CORS approval (CSRF protection).
        if self.headers.get("X-Budget-App") != "1":
            return self.reply(403, {"error": "Forbidden"})
        parts = self.path.strip("/").split("/")
        try:
            data = {}
            if self.command == "PUT":
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 10000:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Invalid data")
            with closing(connect()) as con, con:  # commits, or rolls back on error
                if len(parts) == 3 and parts[0] == "api" and parts[1] in ("departments", "expenses") \
                        and ID_RE.fullmatch(parts[2]):
                    table, key = parts[1], parts[2]
                    if self.command == "DELETE":
                        con.execute(f"DELETE FROM {table} WHERE id=?", (key,))
                    elif table == "departments":
                        con.execute(
                            "INSERT INTO departments VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                            "name=excluded.name, budget_cents=excluded.budget_cents",
                            (key, text(data.get("name"), 60, True),
                             integer(data.get("budgetCents"), 0, MAX_CENTS),
                             integer(data.get("createdAt"), 0, 10**15)))
                    else:
                        day = text(data.get("date"), 10, True)
                        datetime.date.fromisoformat(day)
                        con.execute(
                            "INSERT INTO expenses VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                            "dept_id=excluded.dept_id, cents=excluded.cents, date=excluded.date, note=excluded.note",
                            (key, text(data.get("deptId"), 40, True),
                             integer(data.get("cents"), 1, MAX_CENTS), day,
                             text(data.get("note"), 200),
                             integer(data.get("createdAt"), 0, 10**15)))
                else:
                    return self.reply(404, {"error": "Not found"})
        except ValueError as e:
            return self.reply(400, {"error": str(e)})
        except sqlite3.IntegrityError:
            return self.reply(409, {"error": "Duplicate name or missing department"})
        self.reply(200, {"ok": True})

if __name__ == "__main__":
    if HOST not in ("127.0.0.1", "localhost") and not PASSWORD:
        raise SystemExit("Set APP_PASSWORD before exposing the app on the network.")
    with closing(connect()) as con, con:
        con.executescript((ROOT / "schema.sql").read_text())
    print(f"Running at http://{HOST}:{PORT}  (database: {DB_PATH})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
