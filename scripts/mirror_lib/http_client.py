"""
Thread-safe HTTP/HTTPS client with Keep-Alive connection pooling, gzip/deflate decompression,
per-host concurrency throttling, HTTP-date `Retry-After` backoff, and OOM size guards.
"""

from __future__ import annotations

import email.utils
import http.client
import os
import random
import socket
import ssl
import subprocess
import threading
import time
import urllib.parse
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "GeminiPromptDocsSync/3.0"
)

DEFAULT_MAX_BYTES = 25 * 1024 * 1024  # 25 MiB hard ceiling per response
CHUNK_SIZE = 65536
TRANSIENT_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
GITHUB_AUTH_HOSTS = frozenset({"api.github.com", "raw.githubusercontent.com"})


class HttpFetchError(Exception):
    """Structured HTTP error classifying transient vs permanent upstream failures."""

    def __init__(
        self,
        message: str,
        *,
        url: str,
        status_code: int | None = None,
        is_transient: bool = False,
        final_url: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.url = url
        self.status_code = status_code
        self.is_transient = is_transient
        self.final_url = final_url or url
        self.headers = headers or {}


class ResponseTooLargeError(HttpFetchError):
    """Raised when response body or decompressed stream exceeds `max_bytes`."""

    def __init__(self, url: str, limit_bytes: int) -> None:
        super().__init__(
            f"Response exceeded max_bytes limit ({limit_bytes} bytes)",
            url=url,
            status_code=None,
            is_transient=False,
        )
        self.limit_bytes = limit_bytes


@dataclass(slots=True)
class HttpResponse:
    status_code: int
    url: str
    final_url: str
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)
    etag: str | None = None
    last_modified: str | None = None
    content_type: str = ""
    redirect_chain: list[tuple[int, str]] = field(default_factory=list)
    reused_connection: bool = False

    @property
    def had_permanent_redirect(self) -> bool:
        return any(code in (301, 308) for code, _ in self.redirect_chain)


def resolve_github_token(*, allow_gh_cli: bool = True) -> str | None:
    """
    Resolve GitHub token ONCE on the main thread.
    Never mutates `os.environ` and never runs inside worker threads.
    """
    env_tok = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if env_tok:
        return env_tok
    if not allow_gh_cli:
        return None
    try:
        proc = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def parse_retry_after(header_value: str | None, *, now: float | None = None) -> float | None:
    """Parse RFC 7231 `Retry-After` header (either delay-seconds or HTTP-date)."""
    if not header_value:
        return None
    raw = header_value.strip()
    if not raw:
        return None
    try:
        seconds = float(raw)
        return max(0.0, seconds)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ref_now = time.time() if now is None else now
        return max(0.0, dt.timestamp() - ref_now)
    except (TypeError, ValueError, OverflowError):
        return None


def _decompress_stream_chunked(
    raw_chunks: list[bytes],
    encoding: str,
    *,
    url: str,
    max_bytes: int,
) -> bytes:
    enc = encoding.lower().strip()
    if enc in ("gzip", "x-gzip"):
        decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out_parts: list[bytes] = []
        total = 0
        for chunk in raw_chunks:
            piece = decomp.decompress(chunk, max_bytes - total + 1)
            total += len(piece)
            if total > max_bytes:
                raise ResponseTooLargeError(url, max_bytes)
            out_parts.append(piece)
        tail = decomp.flush()
        total += len(tail)
        if total > max_bytes:
            raise ResponseTooLargeError(url, max_bytes)
        out_parts.append(tail)
        return b"".join(out_parts)

    if enc == "deflate":
        raw_all = b"".join(raw_chunks)
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decomp = zlib.decompressobj(wbits)
                data = decomp.decompress(raw_all, max_bytes + 1)
                data += decomp.flush()
                if len(data) > max_bytes:
                    raise ResponseTooLargeError(url, max_bytes)
                return data
            except zlib.error:
                continue
        raise HttpFetchError("Invalid deflate stream", url=url, is_transient=True)

    joined = b"".join(raw_chunks)
    if len(joined) > max_bytes:
        raise ResponseTooLargeError(url, max_bytes)
    return joined


TransportHook = Callable[[str, str, dict[str, str], float], tuple[int, dict[str, str], bytes]]


class HttpClient:
    """
    Thread-safe Keep-Alive HTTP client with per-host semaphores, gzip/deflate support,
    deterministic lifecycle cleanup (`close()`), and pluggable `transport_hook` for unit tests.
    """

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        github_token: str | None = None,
        allow_gh_cli: bool = True,
        max_per_host: int = 4,
        max_bytes: int = DEFAULT_MAX_BYTES,
        default_timeout: float = 25.0,
        max_retries: int = 3,
        max_redirects: int = 8,
        sleep_fn: Callable[[float], None] = time.sleep,
        transport_hook: TransportHook | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.github_token = github_token if github_token is not None else resolve_github_token(allow_gh_cli=allow_gh_cli)
        self.max_per_host = max_per_host
        self.max_bytes = max_bytes
        self.default_timeout = default_timeout
        self.max_retries = max_retries
        self.max_redirects = max_redirects
        self._sleep = sleep_fn
        self._transport_hook = transport_hook

        self._lock = threading.Lock()
        self._host_semaphores: dict[str, threading.Semaphore] = {}
        self._local = threading.local()
        self._all_thread_pools: list[dict[tuple[str, str, int, float], http.client.HTTPConnection]] = []
        self._ssl_ctx = ssl.create_default_context()
        self._closed = False

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        """Explicitly close all pooled sockets across all worker threads (prevents ResourceWarning)."""
        with self._lock:
            self._closed = True
            pools = list(self._all_thread_pools)
            self._all_thread_pools.clear()
        for pool in pools:
            for conn in list(pool.values()):
                try:
                    conn.close()
                except Exception:
                    pass
            pool.clear()

    def _get_semaphore(self, host: str) -> threading.Semaphore:
        h = host.lower()
        with self._lock:
            sem = self._host_semaphores.get(h)
            if sem is None:
                limit = 2 if h == "api.github.com" else self.max_per_host
                sem = threading.Semaphore(limit)
                self._host_semaphores[h] = sem
            return sem

    def _get_thread_pool(self) -> dict[tuple[str, str, int, float], http.client.HTTPConnection]:
        pool = getattr(self._local, "pool", None)
        if pool is None:
            pool = {}
            self._local.pool = pool
            with self._lock:
                self._all_thread_pools.append(pool)
        return pool

    def _acquire_connection(
        self,
        scheme: str,
        host: str,
        port: int,
        timeout: float,
    ) -> tuple[http.client.HTTPConnection, bool]:
        pool = self._get_thread_pool()
        key = (scheme, host, port, timeout)
        existing = pool.get(key)
        if existing is not None and getattr(existing, "sock", None) is not None:
            return existing, True
        if existing is not None:
            try:
                existing.close()
            except Exception:
                pass
            pool.pop(key, None)

        if scheme == "https":
            conn: http.client.HTTPConnection = http.client.HTTPSConnection(
                host, port, timeout=timeout, context=self._ssl_ctx
            )
        elif scheme == "http":
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        else:
            raise HttpFetchError(f"Unsupported URL scheme: {scheme}", url=f"{scheme}://{host}", is_transient=False)
        pool[key] = conn
        return conn, False

    def _discard_connection(self, scheme: str, host: str, port: int, timeout: float) -> None:
        pool = self._get_thread_pool()
        conn = pool.pop((scheme, host, port, timeout), None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    def _single_hop(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        timeout: float,
    ) -> tuple[int, dict[str, str], bytes, bool]:
        """Execute a single HTTP hop (no redirect following), with transparent stale-Keep-Alive retry."""
        if self._transport_hook is not None:
            status, resp_headers, raw_body = self._transport_hook(method, url, headers, timeout)
            norm_headers = {k.lower(): v for k, v in resp_headers.items()}
            if method.upper() == "HEAD" or status in (204, 304):
                return status, norm_headers, b"", False
            if len(raw_body) > self.max_bytes:
                raise ResponseTooLargeError(url, self.max_bytes)
            enc = norm_headers.get("content-encoding", "")
            body = _decompress_stream_chunked([raw_body], enc, url=url, max_bytes=self.max_bytes) if enc else raw_body
            return status, norm_headers, body, False

        parsed = urllib.parse.urlsplit(url)
        scheme = parsed.scheme.lower()
        host = parsed.hostname or ""
        if not host:
            raise HttpFetchError(f"Invalid URL missing host: {url}", url=url, is_transient=False)
        port = parsed.port or (443 if scheme == "https" else 80)
        target_path = parsed.path or "/"
        if parsed.query:
            target_path = f"{target_path}?{parsed.query}"

        sem = self._get_semaphore(host)
        with sem:
            for stale_retry in (0, 1):
                conn, reused = self._acquire_connection(scheme, host, port, timeout)
                try:
                    conn.request(method.upper(), target_path, headers=headers)
                    resp = conn.getresponse()
                    status = resp.status
                    norm_headers = {k.lower(): v for k, v in resp.getheaders()}

                    cl_header = norm_headers.get("content-length")
                    if method.upper() != "HEAD" and cl_header and cl_header.isdigit():
                        if int(cl_header) > self.max_bytes:
                            resp.close()
                            self._discard_connection(scheme, host, port, timeout)
                            raise ResponseTooLargeError(url, self.max_bytes)

                    if method.upper() == "HEAD" or status in (204, 304):
                        resp.read()
                        if resp.will_close or norm_headers.get("connection", "").lower() == "close":
                            self._discard_connection(scheme, host, port, timeout)
                        return status, norm_headers, b"", reused

                    raw_chunks: list[bytes] = []
                    wire_total = 0
                    while True:
                        chunk = resp.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        wire_total += len(chunk)
                        if wire_total > self.max_bytes:
                            resp.close()
                            self._discard_connection(scheme, host, port, timeout)
                            raise ResponseTooLargeError(url, self.max_bytes)
                        raw_chunks.append(chunk)

                    if resp.will_close or norm_headers.get("connection", "").lower() == "close":
                        self._discard_connection(scheme, host, port, timeout)

                    enc = norm_headers.get("content-encoding", "")
                    if enc and enc.lower() not in ("identity", "none"):
                        body = _decompress_stream_chunked(raw_chunks, enc, url=url, max_bytes=self.max_bytes)
                    else:
                        body = b"".join(raw_chunks)

                    return status, norm_headers, body, reused
                except ResponseTooLargeError:
                    raise
                except (
                    http.client.NotConnected,
                    http.client.BadStatusLine,
                    http.client.RemoteDisconnected,
                    http.client.IncompleteRead,
                    ConnectionResetError,
                    BrokenPipeError,
                    ssl.SSLEOFError,
                ) as exc:
                    self._discard_connection(scheme, host, port, timeout)
                    if reused and stale_retry == 0:
                        # Stale Keep-Alive socket closed by server: reconnect transparently
                        continue
                    raise HttpFetchError(f"Connection error: {exc}", url=url, is_transient=True) from exc
                except (TimeoutError, socket.timeout, socket.gaierror, ssl.SSLError, OSError) as exc:
                    self._discard_connection(scheme, host, port, timeout)
                    raise HttpFetchError(f"Network/TLS error: {exc}", url=url, is_transient=True) from exc

        raise HttpFetchError("Unreachable connection state", url=url, is_transient=True)

    def fetch(
        self,
        url: str,
        *,
        method: str = "GET",
        etag: str | None = None,
        last_modified: str | None = None,
        timeout: float | None = None,
        retries: int | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> HttpResponse:
        """
        Fetch `url` with Keep-Alive reuse, automatic gzip/deflate decompression,
        redirect tracking, conditional `304` handling, and `Retry-After` backoff.
        """
        req_timeout = self.default_timeout if timeout is None else timeout
        max_attempts = (self.max_retries if retries is None else retries)
        max_attempts = max(1, max_attempts)

        current_url = url
        current_method = method.upper()
        redirect_chain: list[tuple[int, str]] = []
        any_reused = False

        for _hop in range(self.max_redirects + 1):
            parsed = urllib.parse.urlsplit(current_url)
            host = (parsed.hostname or "").lower()

            headers: dict[str, str] = {
                "User-Agent": self.user_agent,
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
                "Accept-Language": "en-US,en;q=0.9",
                "Connection": "keep-alive",
            }
            if extra_headers:
                headers.update(extra_headers)
            if etag:
                headers["If-None-Match"] = etag
            if last_modified:
                headers["If-Modified-Since"] = last_modified
            if self.github_token and host in GITHUB_AUTH_HOSTS and "Authorization" not in headers:
                headers["Authorization"] = f"Bearer {self.github_token}"

            status = 0
            resp_headers: dict[str, str] = {}
            body = b""
            reused = False

            for attempt in range(max_attempts):
                try:
                    status, resp_headers, body, reused = self._single_hop(
                        current_method, current_url, headers, req_timeout
                    )
                    any_reused = any_reused or reused
                    if status in TRANSIENT_STATUS_CODES:
                        is_github_rate_limit = status == 403 and resp_headers.get("x-ratelimit-remaining") == "0"
                        if attempt < max_attempts - 1:
                            ra = parse_retry_after(resp_headers.get("retry-after"))
                            wait = ra if ra is not None else (1.2 * (2**attempt) + random.uniform(0.05, 0.45))
                            self._sleep(min(wait, 20.0))
                            continue
                        raise HttpFetchError(
                            f"HTTP {status}",
                            url=url,
                            status_code=status,
                            is_transient=True or is_github_rate_limit,
                            final_url=current_url,
                            headers=resp_headers,
                        )
                    # Also handle GitHub 403 secondary/primary rate limit as transient
                    if status == 403 and (
                        resp_headers.get("x-ratelimit-remaining") == "0" or "retry-after" in resp_headers
                    ):
                        if attempt < max_attempts - 1:
                            ra = parse_retry_after(resp_headers.get("retry-after"))
                            wait = ra if ra is not None else (2.0 * (2**attempt) + random.uniform(0.1, 0.5))
                            self._sleep(min(wait, 20.0))
                            continue
                        raise HttpFetchError(
                            "HTTP 403 (Rate Limit Exceeded)",
                            url=url,
                            status_code=403,
                            is_transient=True,
                            final_url=current_url,
                            headers=resp_headers,
                        )
                    break
                except ResponseTooLargeError:
                    raise
                except HttpFetchError as exc:
                    if exc.is_transient and attempt < max_attempts - 1:
                        wait = 1.2 * (2**attempt) + random.uniform(0.05, 0.45)
                        self._sleep(min(wait, 15.0))
                        continue
                    exc.final_url = current_url
                    raise

            if status in REDIRECT_STATUS_CODES:
                loc = resp_headers.get("location", "").strip()
                if not loc:
                    raise HttpFetchError(
                        f"HTTP {status} redirect missing Location header",
                        url=url,
                        status_code=status,
                        is_transient=False,
                        final_url=current_url,
                    )
                next_url = urllib.parse.urljoin(current_url, loc)
                redirect_chain.append((status, next_url))
                if status == 303 and current_method not in ("GET", "HEAD"):
                    current_method = "GET"
                current_url = next_url
                continue

            if status == 304:
                return HttpResponse(
                    status_code=304,
                    url=url,
                    final_url=current_url,
                    body=b"",
                    headers=resp_headers,
                    etag=resp_headers.get("etag") or etag,
                    last_modified=resp_headers.get("last-modified") or last_modified,
                    content_type=resp_headers.get("content-type", ""),
                    redirect_chain=redirect_chain,
                    reused_connection=any_reused,
                )

            if status >= 400:
                raise HttpFetchError(
                    f"HTTP {status}",
                    url=url,
                    status_code=status,
                    is_transient=(status in TRANSIENT_STATUS_CODES),
                    final_url=current_url,
                    headers=resp_headers,
                )

            return HttpResponse(
                status_code=status,
                url=url,
                final_url=current_url,
                body=body,
                headers=resp_headers,
                etag=resp_headers.get("etag"),
                last_modified=resp_headers.get("last-modified"),
                content_type=resp_headers.get("content-type", ""),
                redirect_chain=redirect_chain,
                reused_connection=any_reused,
            )

        raise HttpFetchError(
            f"Exceeded max redirects ({self.max_redirects})",
            url=url,
            status_code=None,
            is_transient=False,
            final_url=current_url,
        )
