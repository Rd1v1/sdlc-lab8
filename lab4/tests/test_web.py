import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from lab4.client import Client, local_url
from lab4.protected import Store, serve

Path('.tmp').mkdir(exist_ok=True)
tempfile.tempdir = str(Path('.tmp').resolve())


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = [100.0]
        self.store = Store(Path(self.tmp.name) / 'test.db', 'password', lambda: self.now[0])

    def tearDown(self):
        self.tmp.cleanup()

    def attempt(self, password='wrong', ip='127.0.0.1', user='admin'):
        sid, token = self.store.nonce('')
        return self.store.login(sid, token, user, password, ip)

    def test_valid_password_and_single_use_token(self):
        sid, token = self.store.nonce('')
        self.assertEqual(200, self.store.login(sid, token, 'admin', 'password', 'a'))
        self.assertEqual(403, self.store.login(sid, token, 'admin', 'password', 'a'))

    def test_lockout_survives_new_ip_and_restart(self):
        self.assertEqual([401]*3, [self.attempt(ip=str(i)) for i in range(3)])
        self.store = Store(self.store.path, 'ignored', lambda: self.now[0])
        self.assertEqual(429, self.attempt('password', ip='new'))
        self.now[0] += 61
        self.assertEqual(200, self.attempt('password'))

    def test_spraying_ip_limit(self):
        for i in range(3):
            self.assertEqual(401, self.attempt(user=str(i)))
        self.assertEqual(429, self.attempt(user='new'))

    def test_token_expiration_and_session_binding(self):
        bad_sid, _ = self.store.nonce('')
        self.assertEqual(403, self.store.login(bad_sid, 'токен', 'admin', 'password', 'a'))
        sid, token = self.store.nonce('')
        self.assertEqual(403, self.store.login('other', token, 'admin', 'password', 'a'))
        self.now[0] += 301
        self.assertEqual(403, self.store.login(sid, token, 'admin', 'password', 'a'))

    def test_concurrent_limit(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(lambda _: self.attempt(), range(8)))
        self.assertEqual(3, statuses.count(401))
        self.assertEqual(5, statuses.count(429))

    def test_sql_payloads_and_data_persistence(self):
        for payload in ("1' OR '1'='1", '1 OR 1=1', '1 UNION SELECT 2,3', '-1', '١', '9'*100):
            self.assertIsNone(self.store.lookup(payload))
        self.assertEqual((1, 'Local laboratory object'), self.store.lookup('1'))


class HttpTests(unittest.TestCase):
    def test_same_online_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = serve('127.0.0.1', 0, Path(tmp)/'db', 'password')
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = Client(f'http://127.0.0.1:{server.server_port}')
                report = client.run(['wrong1','wrong2','wrong3','password'])
                self.assertFalse(report['found'])
                self.assertTrue(report['blocked'])
                self.assertEqual(404, client.request("/vulnerabilities/sqli/?id=1%27%20OR%201=1--")[0])
                self.assertEqual(200, client.request('/vulnerabilities/sqli/?username=1&password=x&user_token=x&Login=Login')[0])
                for query in ('id=1&id=2', '&'.join(f'x{i}=1' for i in range(21))):
                    self.assertEqual(400, client.request('/vulnerabilities/sqli/?' + query)[0])
                self.assertEqual(414, client.request('/?' + 'a' * 4096)[0])
                self.assertEqual(404, client.request('/missing')[0])
                response = client.opener.open(client.base + '/health')
                with response:
                    self.assertEqual('no-store', response.headers['Cache-Control'])
                    self.assertEqual('no-referrer', response.headers['Referrer-Policy'])
                    self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_refuses_remote_or_named_hosts(self):
        for url in ('https://127.0.0.1', 'http://example.com', 'http://192.168.1.1', 'http://localhost', 'http://x:y@127.0.0.1'):
            with self.assertRaises(ValueError):
                local_url(url)
