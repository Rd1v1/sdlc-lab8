"""Local teaching website: bounded login and parameterized object lookup.

GET credentials are an assignment constraint, not a production recommendation.
Run behind the LAB8 proxy; do not expose this standard-library demo publicly.
"""
import argparse
import base64
from contextlib import contextmanager
import hashlib
import hmac
import html
import os
import secrets
import sqlite3
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

STYLE = '''body{font:17px/1.6 system-ui,sans-serif;background:#eef3f7;color:#18334a;margin:0;padding:48px}main{box-sizing:border-box;max-width:880px;margin:auto;background:white;padding:36px;border-top:6px solid #167e82;border-radius:8px}h1{line-height:1.2}a{color:#126e79}label{display:block;margin:18px 0}input{display:block;padding:9px;font:inherit;border:1px solid #a4b4c0;border-radius:4px}button{padding:10px 22px;background:#146e77;color:white;border:0;border-radius:4px;font:inherit}footer{margin-top:36px;font-size:13px;color:#546e7a}'''
STYLE_HASH = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()


class Store:
    def __init__(self, path, password, clock=time.time):
        self.path, self.clock = str(path), clock
        self.lock = threading.Lock()
        self.sessions = {}
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, digest BLOB);
                CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY, count INTEGER, until REAL);
                CREATE TABLE IF NOT EXISTS objects(id INTEGER PRIMARY KEY, name TEXT);
                INSERT OR IGNORE INTO objects VALUES(1, 'Local laboratory object');
                INSERT OR IGNORE INTO objects VALUES(2, 'Persistent SQLite record');
            ''')
            if not db.execute('SELECT 1 FROM users WHERE name=?', ('admin',)).fetchone():
                salt = secrets.token_bytes(16)
                db.execute('INSERT INTO users VALUES(?,?,?)', ('admin', salt, self.derive(password, salt)))
        self.dummy_salt = secrets.token_bytes(16)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def derive(password, salt):
        return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)

    def nonce(self, sid):
        with self.lock:
            now = self.clock()
            self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
            if sid not in self.sessions:
                if len(self.sessions) >= 1024:
                    return None, None
                sid = secrets.token_urlsafe(32)
            token = secrets.token_urlsafe(32)
            self.sessions[sid] = (token, now + 300)
            return sid, token

    def login(self, sid, token, username, password, ip):
        with self.lock, self.connect() as db:
            session = self.sessions.pop(sid, None)  # one use, even on failed login
            now = self.clock()
            if not session or session[1] <= now or not token.isascii() or not hmac.compare_digest(session[0], token):
                return 403
            if len(username) > 64 or len(password) > 256:
                return 400
            username = username.casefold()
            # Account key survives new sessions / source-IP changes. IP key bounds
            # password spraying. BEGIN IMMEDIATE serializes other app processes.
            keys = ('user:' + username, 'ip:' + ip)
            db.execute('BEGIN IMMEDIATE')
            db.execute('DELETE FROM attempts WHERE until<=?', (now,))
            for key in keys:
                row = db.execute('SELECT count FROM attempts WHERE key=?', (key,)).fetchone()
                if row and row[0] >= 3:
                    return 429
            for key in keys:
                db.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1', (key, now + 60))
            row = db.execute('SELECT salt,digest FROM users WHERE name=?', (username,)).fetchone()
            digest = self.derive(password, row[0] if row else self.dummy_salt)
            if row and hmac.compare_digest(digest, row[1]):
                # Keep the IP budget so successful logins cannot erase spraying limits.
                db.execute('DELETE FROM attempts WHERE key=?', (keys[0],))
                return 200
            return 401

    def lookup(self, selector):
        # Exact parameter binding is the SQLi fix; validation is additional defense.
        if not selector.isascii() or not selector.isdecimal() or len(selector) > 9:
            return None
        with self.connect() as db:
            return db.execute('SELECT id,name FROM objects WHERE id=?', (int(selector),)).fetchone()


class Handler(BaseHTTPRequestHandler):
    server_version = 'LocalLab'

    def log_message(self, format, *args):
        # GET query contains passwords; never write it to access logs.
        pass

    def send(self, status, body, cookie=None):
        document = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SDLC laboratory</title><style>' + STYLE + '</style><main>' + body + '<footer>Local SDLC lab · GET interface required by assignment · SQLite persistence</footer></main></html>'
        payload = document.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'sha256-" + STYLE_HASH + "'; form-action 'self'; frame-ancestors 'none'")
        if cookie:
            self.send_header('Set-Cookie', f'sid={cookie}; HttpOnly; SameSite=Strict; Path=/')
        if status == 429:
            self.send_header('Retry-After', '60')
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if len(self.path) > 4096:
            return self.send(414, 'Request too long')
        url = urlsplit(self.path)
        try:
            fields = parse_qs(url.query, keep_blank_values=True, max_num_fields=20)
        except ValueError:
            return self.send(400, 'Too many parameters')
        if any(len(v) != 1 for v in fields.values()):
            return self.send(400, 'Duplicate parameter')
        q = {k: v[0] for k, v in fields.items()}
        store = self.server.store
        if url.path == '/health':
            return self.send(200, 'ok')
        if url.path == '/':
            return self.send(200, '<h1>Secure SDLC laboratory</h1><p>LAB 4 / 5 / 8</p><a href="/vulnerabilities/brute/">Authentication</a><br><a href="/vulnerabilities/sqli/?id=1">Database object</a>')
        if url.path in ('/vulnerabilities/sqli/', '/vulnerabilities/sqli_blind/'):
            # LAB5 wording lists login fields; username is supported as legacy selector.
            row = store.lookup(q.get('id', q.get('username', '')))
            return self.send(200 if row else 404, f'<h1>Object {row[0]}</h1><p>{html.escape(row[1])}</p>' if row else 'User ID is MISSING from the database.')
        if url.path != '/vulnerabilities/brute/':
            return self.send(404, 'Not found')
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get('Cookie', ''))
        except Exception:
            return self.send(400, 'Invalid cookie')
        sid = cookies['sid'].value if 'sid' in cookies else ''
        if 'Login' in q:
            status = store.login(sid, q.get('user_token', ''), q.get('username', ''), q.get('password', ''), self.client_address[0])
            message = {200: 'Welcome to the password protected area', 401: 'Username and/or password incorrect.', 403: 'Invalid or expired token', 429: 'Too many attempts; retry after 60 seconds', 400: 'Invalid input'}[status]
            return self.send(status, message)
        sid, token = store.nonce(sid)
        if sid is None:
            return self.send(503, 'Session capacity reached')
        self.send(200, '<h1>Protected authentication</h1><p>Local teaching demo. Three attempts per minute.</p><form method="get"><label>Username <input name="username" maxlength="64"></label><label>Password <input type="password" name="password" maxlength="256"></label><input type="hidden" name="user_token" value="' + token + '"><button name="Login" value="Login">Login</button></form>', cookie=sid)


def serve(host, port, database, password):
    server = ThreadingHTTPServer((host, port), Handler)
    server.store = Store(database, password)
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=4281)
    parser.add_argument('--database', default='.state/protected.sqlite3')
    args = parser.parse_args()
    password = os.environ.get('LAB_ADMIN_PASSWORD')
    if not password:
        parser.error('Set LAB_ADMIN_PASSWORD (used only to initialize a new database)')
    serve(args.host, args.port, args.database, password).serve_forever()
