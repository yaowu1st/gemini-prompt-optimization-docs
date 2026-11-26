from __future__ import annotations

import gzip
import http.server
import os
import sys
import threading
import unittest
import zlib
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.http_client import (
    HttpClient,
    HttpFetchError,
    ResponseTooLargeError,
    parse_retry_after,
    resolve_github_token,
)


class TestHttpClientUnit(unittest.TestCase):
    def test_parse_retry_after_seconds_and_http_date(self) -> None:
        self.assertEqual(parse_retry_after("5"), 5.0)
        self.assertEqual(parse_retry_after(" 2.5 "), 2.5)
        self.assertEqual(parse_retry_after("-3"), 0.0)
        self.assertIsNone(parse_retry_after(None))
        self.assertIsNone(parse_retry_after("not-a-date"))

        # Wed, 21 Oct 2026 07:28:00 GMT -> timestamp 1792567680.0
        target_ts = 1792567680.0
        wait = parse_retry_after("Wed, 21 Oct 2026 07:28:00 GMT", now=target_ts - 12.0)
        self.assertIsNotNone(wait)
        assert wait is not None
        self.assertAlmostEqual(wait, 12.0, places=2)

    def test_resolve_github_token_does_not_mutate_os_environ(self) -> None:
        orig_gh = os.environ.get("GH_TOKEN")
        orig_github = os.environ.get("GITHUB_TOKEN")
        try:
            os.environ["GITHUB_TOKEN"] = "test_token_123"
            tok = resolve_github_token(allow_gh_cli=False)
            self.assertEqual(tok, "test_token_123")
            os.environ.pop("GITHUB_TOKEN", None)
            os.environ.pop("GH_TOKEN", None)
            self.assertIsNone(resolve_github_token(allow_gh_cli=False))
            self.assertNotIn("GH_TOKEN", os.environ)
        finally:
            if orig_gh is not None:
                os.environ["GH_TOKEN"] = orig_gh
            else:
                os.environ.pop("GH_TOKEN", None)
            if orig_github is not None:
                os.environ["GITHUB_TOKEN"] = orig_github
            else:
                os.environ.pop("GITHUB_TOKEN", None)

    def test_gzip_deflate_decompression_and_zip_bomb_guard(self) -> None:
        payload = b"# Official Prompt Guide\n" * 200
        gz_payload = gzip.compress(payload)
        raw_deflate = zlib.compress(payload)[2:-4]  # raw deflate stream

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            self.assertIn("gzip", headers.get("Accept-Encoding", ""))
            if url.endswith("/gz"):
                return 200, {"Content-Encoding": "gzip", "Content-Type": "text/markdown"}, gz_payload
            if url.endswith("/deflate"):
                return 200, {"Content-Encoding": "deflate", "Content-Type": "text/markdown"}, raw_deflate
            return 200, {}, payload

        with HttpClient(allow_gh_cli=False, max_bytes=10000, transport_hook=hook) as client:
            r1 = client.fetch("https://example.com/gz")
            self.assertEqual(r1.body, payload)
            r2 = client.fetch("https://example.com/deflate")
            self.assertEqual(r2.body, payload)

        # Now enforce small max_bytes to trigger OOM / zip-bomb guard on decompressed size
        with HttpClient(allow_gh_cli=False, max_bytes=500, transport_hook=hook) as small_client:
            with self.assertRaises(ResponseTooLargeError):
                small_client.fetch("https://example.com/gz")

    def test_retry_backoff_redirect_chain_and_auth_stripping(self) -> None:
        calls: list[tuple[str, dict[str, str]]] = []
        slept: list[float] = []

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            calls.append((url, dict(headers)))
            if url == "https://api.github.com/repos/test":
                # First call returns 429 with Retry-After, second redirects to external CDN
                if len(calls) == 1:
                    return 429, {"Retry-After": "1.5"}, b"rate limited"
                return 301, {"Location": "https://cdn.example.org/file.md"}, b""
            if url == "https://cdn.example.org/file.md":
                return 200, {"ETag": '"v1"', "Content-Type": "text/markdown"}, b"# Hello World\n" + b"x" * 100
            return 404, {}, b"not found"

        with HttpClient(
            github_token="ghs_secret_token",
            allow_gh_cli=False,
            sleep_fn=slept.append,
            transport_hook=hook,
        ) as client:
            resp = client.fetch("https://api.github.com/repos/test")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.final_url, "https://cdn.example.org/file.md")
            self.assertTrue(resp.had_permanent_redirect)
            self.assertEqual(slept, [1.5])
            # Authorization header MUST be sent to api.github.com, and MUST be stripped on cdn.example.org!
            self.assertIn("Authorization", calls[0][1])
            self.assertNotIn("Authorization", calls[2][1])

            # 404 must be classified as permanent (is_transient=False)
            with self.assertRaises(HttpFetchError) as ctx:
                client.fetch("https://cdn.example.org/missing")
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertFalse(ctx.exception.is_transient)

    def test_real_loopback_keep_alive_connection_reuse_and_304(self) -> None:
        server_sockets: set[int] = set()

        class KeepAliveHandler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args) -> None:
                pass

            def do_GET(self) -> None:
                server_sockets.add(self.connection.fileno())
                if self.headers.get("If-None-Match") == '"etag-1"':
                    self.send_response(304)
                    self.send_header("ETag", '"etag-1"')
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                data = gzip.compress(b"Keep-Alive compressed response body!")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("ETag", '"etag-1"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), KeepAliveHandler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            with HttpClient(allow_gh_cli=False) as client:
                r1 = client.fetch(f"http://127.0.0.1:{port}/doc1")
                self.assertEqual(r1.status_code, 200)
                self.assertEqual(r1.body, b"Keep-Alive compressed response body!")
                self.assertFalse(r1.reused_connection)

                r2 = client.fetch(f"http://127.0.0.1:{port}/doc1", etag='"etag-1"')
                self.assertEqual(r2.status_code, 304)
                self.assertEqual(r2.etag, '"etag-1"')
                self.assertTrue(r2.reused_connection)
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
