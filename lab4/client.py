"""Bounded educational client; numeric loopback targets only, no off-site redirects."""
import argparse
import http.cookiejar
import ipaddress
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, ProxyHandler, Request, build_opener


def local_url(url):
    parts = urlsplit(url)
    if parts.scheme != 'http' or parts.username or parts.password or not parts.hostname:
        raise ValueError('Use an HTTP numeric loopback URL')
    if not ipaddress.ip_address(parts.hostname).is_loopback:
        raise ValueError('Only the owned loopback lab is allowed')
    return url


class LocalRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        local_url(newurl)
        if urlsplit(req.full_url).netloc != urlsplit(newurl).netloc:
            raise ValueError('Cross-origin redirect refused')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, base, proxy=None):
        self.base = local_url(base).rstrip('/')
        self.cookies = http.cookiejar.CookieJar()
        handlers = [HTTPCookieProcessor(self.cookies), LocalRedirect(), ProxyHandler({'http': local_url(proxy)} if proxy else {})]
        self.opener = build_opener(*handlers)

    def request(self, path, fields=None):
        req = Request(self.base + path, data=urlencode(fields).encode() if fields is not None else None)
        try:
            response = self.opener.open(req, timeout=10)
        except HTTPError as err:
            response = err
        with response:
            return response.status, response.read(1_000_000).decode('utf-8', errors='replace')

    @staticmethod
    def token(body):
        match = re.search(r'name=[\'\"]user_token[\'\"]\s+value=[\'\"]([^\'\"]+)', body)
        return match.group(1) if match else ''

    def dvwa_login(self):
        _, body = self.request('/login.php')
        status, body = self.request('/login.php', {'username': 'admin', 'password': 'password', 'Login': 'Login', 'user_token': self.token(body)})
        if status != 200 or 'Logout' not in body:
            raise RuntimeError('DVWA login failed; run setup first')
        self.cookies.set_cookie(http.cookiejar.Cookie(0, 'security', 'low', None, False, urlsplit(self.base).hostname, False, False, '/', True, False, None, True, None, None, {}))

    def attempt(self, candidate, username='admin'):
        _, body = self.request('/vulnerabilities/brute/')
        query = urlencode({'username': username, 'password': candidate, 'user_token': self.token(body), 'Login': 'Login'})
        status, body = self.request('/vulnerabilities/brute/?' + query)
        return {'status': status, 'success': 'Welcome to the password protected area' in body}

    def run(self, candidates):
        if not 1 <= len(candidates) <= 20 or any(len(c) > 256 for c in candidates):
            raise ValueError('Use 1..20 short synthetic candidates')
        attempts = []
        for candidate in candidates:
            result = self.attempt(candidate)
            attempts.append(result)
            if result['success'] or result['status'] == 429:
                break
        return {'attempts': attempts, 'found': any(a['success'] for a in attempts), 'blocked': attempts[-1]['status'] == 429}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:4280')
    parser.add_argument('--dvwa', action='store_true')
    args = parser.parse_args()
    client = Client(args.url)
    if args.dvwa:
        client.dvwa_login()
    print(json.dumps(client.run(['wrong-one', 'wrong-two', 'wrong-three', 'password']), indent=2))
