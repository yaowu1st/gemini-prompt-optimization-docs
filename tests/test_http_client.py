from __future__ import annotations

import gzip
import http.server
import os
import sys
import threading
import unittest
import zlib
from collections.abc import Iterator
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mirror_lib.http_client import (
    HttpClient,
    HttpFetchError,
    ResponseTooLargeError,
    _decompress_stream_chunked,
    parse_rate_limit_reset,
    parse_retry_after,
    resolve_github_token,
)


class TestHttpClientUnit(unittest.TestCase):
    def test_parse_retry_after_and_rate_limit_reset(self) -> None:
        self.assertEqual(parse_retry_after("5"), 5.0)
        self.assertEqual(parse_retry_after(" 2.5 "), 2.5)
        self.assertEqual(parse_retry_after("-3"), 0.0)
        self.assertIsNone(parse_retry_after(None))
        self.assertIsNone(parse_retry_after("not-a-date"))

        target_ts = 1792567680.0
        wait = parse_retry_after("Wed, 21 Oct 2026 07:28:00 GMT", now=target_ts - 12.0)
        self.assertIsNotNone(wait)
        assert wait is not None
        self.assertAlmostEqual(wait, 12.0, places=2)

        # X-RateLimit-Reset epoch parsing
        self.assertEqual(
            parse_rate_limit_reset({"x-ratelimit-reset": "1792567700"}, now=1792567685.5),
            14.5,
        )
        self.assertEqual(
            parse_rate_limit_reset({"X-RateLimit-Reset": "1792567600"}, now=1792567685.5),
            0.0,
        )
        self.assertIsNone(parse_rate_limit_reset({"x-ratelimit-reset": "invalid"}))
        self.assertIsNone(parse_rate_limit_reset(None))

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

    def test_true_streaming_deflate_and_gzip_abort_mid_stream(self) -> None:
        payload = b"# Official Prompt Guide\n" * 300
        gz_payload = gzip.compress(payload)
        zlib_deflate = zlib.compress(payload)  # RFC 1950 zlib-wrapped
        raw_deflate = zlib_deflate[2:-4]  # RFC 1951 raw deflate

        # 1. Verify multi-chunk streaming (even starting with a 1-byte chunk!) for both deflate variants
        one_byte_then_slices = [raw_deflate[:1], raw_deflate[1:25], raw_deflate[25:]]
        self.assertEqual(
            _decompress_stream_chunked(one_byte_then_slices, "deflate", url="https://e.com/raw", max_bytes=20000),
            payload,
        )
        zlib_slices = [zlib_deflate[:1], zlib_deflate[1:30], zlib_deflate[30:]]
        self.assertEqual(
            _decompress_stream_chunked(zlib_slices, "deflate", url="https://e.com/zlib", max_bytes=20000),
            payload,
        )

        # 2. Prove deflate & gzip abort on chunk #1 WITHOUT concatenating all chunks in memory
        big_zeros_deflate = zlib.compress(b"A" * 50000)
        c1, c2 = big_zeros_deflate[: len(big_zeros_deflate) // 2], big_zeros_deflate[len(big_zeros_deflate) // 2 :]

        def bomb_generator() -> Iterator[bytes]:
            yield c1
            raise AssertionError("Decompressor eagerly joined all chunks instead of streaming chunk-by-chunk!")
            yield c2  # pragma: no cover

        with self.assertRaises(ResponseTooLargeError):
            _decompress_stream_chunked(bomb_generator(), "deflate", url="https://e.com/bomb", max_bytes=512)

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            self.assertIn("gzip", headers.get("Accept-Encoding", ""))
            if url.endswith("/gz"):
                return 200, {"Content-Encoding": "gzip", "Content-Type": "text/markdown"}, gz_payload
            if url.endswith("/deflate-raw"):
                return 200, {"Content-Encoding": "deflate", "Content-Type": "text/markdown"}, raw_deflate
            if url.endswith("/deflate-zlib"):
                return 200, {"Content-Encoding": "deflate", "Content-Type": "text/markdown"}, zlib_deflate
            return 200, {}, payload

        with HttpClient(allow_gh_cli=False, max_bytes=20000, transport_hook=hook) as client:
            self.assertEqual(client.fetch("https://example.com/gz").body, payload)
            self.assertEqual(client.fetch("https://example.com/deflate-raw").body, payload)
            self.assertEqual(client.fetch("https://example.com/deflate-zlib").body, payload)

        with HttpClient(allow_gh_cli=False, max_bytes=500, transport_hook=hook) as small_client:
            with self.assertRaises(ResponseTooLargeError):
                small_client.fetch("https://example.com/gz")
            with self.assertRaises(ResponseTooLargeError):
                small_client.fetch("https://example.com/deflate-raw")

    def test_github_403_x_ratelimit_reset_and_excessive_wait_fast_fail(self) -> None:
        clock = {"now": 1700000000.0}
        slept: list[float] = []
        attempts = {"n": 0}

        def advance_sleep(sec: float) -> None:
            slept.append(round(sec, 2))
            clock["now"] += sec

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            if url.endswith("/recoverable"):
                attempts["n"] += 1
                if attempts["n"] == 1:
                    return (
                        403,
                        {
                            "X-RateLimit-Remaining": "0",
                            "X-RateLimit-Reset": str(int(clock["now"] + 7)),
                        },
                        b'{"message":"API rate limit exceeded"}',
                    )
                return 200, {"Content-Type": "application/json"}, b'{"ok":true}'

            # Reset 3600s away (> max_rate_limit_wait=30s) -> must fast-fail without sleeping
            return (
                403,
                {
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(clock["now"] + 3600)),
                },
                b'{"message":"API rate limit exceeded"}',
            )

        with HttpClient(
            allow_gh_cli=False,
            max_rate_limit_wait=30.0,
            sleep_fn=advance_sleep,
            time_fn=lambda: clock["now"],
            transport_hook=hook,
        ) as client:
            resp = client.fetch("https://api.github.com/repos/x/recoverable")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(slept, [7.0])

            slept.clear()
            with self.assertRaises(HttpFetchError) as ctx:
                client.fetch("https://api.github.com/repos/x/exhausted")
            self.assertTrue(ctx.exception.is_transient)
            self.assertIn("exceeds max_rate_limit_wait", str(ctx.exception))
            self.assertEqual(slept, [])

    def test_retry_backoff_redirect_chain_and_auth_stripping(self) -> None:
        calls: list[tuple[str, dict[str, str]]] = []
        slept: list[float] = []

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            calls.append((url, dict(headers)))
            if url == "https://api.github.com/repos/test":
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
            self.assertIn("Authorization", calls[0][1])
            self.assertNotIn("Authorization", calls[2][1])

            with self.assertRaises(HttpFetchError) as ctx:
                client.fetch("https://cdn.example.org/missing")
            self.assertEqual(ctx.exception.status_code, 404)
            self.assertFalse(ctx.exception.is_transient)

    def test_per_domain_circuit_breaker_and_cooldown_recovery(self) -> None:
        clock = {"now": 1000.0}
        upstream_hits = {"count": 0}
        healthy = {"up": False}

        def hook(method: str, url: str, headers: dict[str, str], timeout: float):
            upstream_hits["count"] += 1
            if healthy["up"]:
                return 200, {"Content-Type": "text/plain"}, b"recovered!"
            return 503, {}, b"service unavailable"

        with HttpClient(
            allow_gh_cli=False,
            max_retries=3,
            circuit_breaker_threshold=3,
            circuit_breaker_cooldown=20.0,
            sleep_fn=lambda s: None,
            time_fn=lambda: clock["now"],
            transport_hook=hook,
        ) as client:
            # First fetch does 3 hops of 503 -> hits threshold=3 and opens circuit!
            with self.assertRaises(HttpFetchError):
                client.fetch("https://flaky.example.com/a")
            self.assertEqual(upstream_hits["count"], 3)

            # Second fetch while circuit is open MUST fast-fail with 0 new upstream hits!
            with self.assertRaises(HttpFetchError) as open_ctx:
                client.fetch("https://flaky.example.com/b")
            self.assertIn("Circuit breaker open", str(open_ctx.exception))
            self.assertEqual(upstream_hits["count"], 3)

            # Advance virtual clock past cooldown -> upstream recovers
            clock["now"] += 25.0
            healthy["up"] = True
            ok_resp = client.fetch("https://flaky.example.com/b")
            self.assertEqual(ok_resp.body, b"recovered!")
            self.assertEqual(upstream_hits["count"], 4)

            telem = client.get_telemetry_summary()
            self.assertEqual(len(telem), 1)
            self.assertEqual(telem[0]["domain"], "flaky.example.com")
            self.assertEqual(telem[0]["circuit_breaker_trips"], 1)

    def test_real_loopback_keep_alive_pool_cap_post_close_rejection_and_telemetry(self) -> None:
        class KeepAliveHandler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args) -> None:
                pass

            def do_GET(self) -> None:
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

        servers = [http.server.ThreadingHTTPServer(("127.0.0.1", 0), KeepAliveHandler) for _ in range(3)]
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in servers]
        for t in threads:
            t.start()

        try:
            # Cap pool at 2 connections per thread; hitting 3 distinct ports must cleanly evict & close oldest
            client = HttpClient(allow_gh_cli=False, max_pool_size=2)
            try:
                p0, p1, p2 = (s.server_address[1] for s in servers)
                r1 = client.fetch(f"http://127.0.0.1:{p0}/doc1")
                self.assertEqual(r1.status_code, 200)
                self.assertFalse(r1.reused_connection)

                r2 = client.fetch(f"http://127.0.0.1:{p0}/doc1", etag='"etag-1"')
                self.assertEqual(r2.status_code, 304)
                self.assertTrue(r2.reused_connection)

                # Fill & exceed max_pool_size=2 -> p0 evicted cleanly
                client.fetch(f"http://127.0.0.1:{p1}/doc2")
                client.fetch(f"http://127.0.0.1:{p2}/doc3")
                pool = getattr(client._local, "pool")
                self.assertLessEqual(len(pool), 2)

                telem = client.get_telemetry_summary()
                self.assertEqual(telem[0]["domain"], "127.0.0.1")
                self.assertEqual(telem[0]["requests"], 4)
                self.assertEqual(telem[0]["reused_connections"], 1)
                self.assertEqual(telem[0]["status_304"], 1)
            finally:
                client.close()

            # Post-close fetch MUST be rejected deterministically without creating orphan sockets
            self.assertTrue(client.closed)
            with self.assertRaises(HttpFetchError) as closed_ctx:
                client.fetch(f"http://127.0.0.1:{servers[0].server_address[1]}/after-close")
            self.assertFalse(closed_ctx.exception.is_transient)
            self.assertIn("closed", str(closed_ctx.exception).lower())
        finally:
            for s in servers:
                s.shutdown()
                s.server_close()
            for t in threads:
                t.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
