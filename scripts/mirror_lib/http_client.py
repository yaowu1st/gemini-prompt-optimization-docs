"""
Thread-safe HTTP/HTTPS client with bounded Keep-Alive LRU connection pooling, true chunk-by-chunk
gzip/deflate streaming decompression, per-host concurrency throttling, `Retry-After` &
`X-RateLimit-Reset` backoff, per-domain adaptive circuit breaker, and per-host telemetry.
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
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timezone
from typing import Any, Callable

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "GeminiPromptDocsSync/4.0"
)

DEFAULT_MAX_BYTES = 25 * 1024 * 1024  # 25 MiB hard ceiling per response
DEFAULT_MAX_POOL_SIZE = 16  # Max pooled Keep-Alive sockets per worker thread
CHUNK_SIZE = 65536
TRANSIENT_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})
CIRCUIT_TRIP_STATUS_CODES = frozenset({429, 502, 503, 504})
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
    """Raised when wire payload or decompressed stream exceeds `max_bytes`."""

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
    """Parse RFC 9110 `Retry-After` header (either delay-seconds or HTTP-date)."""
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


def parse_rate_limit_reset(headers: dict[str, str] | None, *, now: float | None = None) -> float | None:
    """Parse `X-RateLimit-Reset` Unix epoch timestamp into exact remaining wait seconds."""
    if not headers:
        return None
    raw_val = (headers.get("x-ratelimit-reset") or headers.get("X-RateLimit-Reset") or "").strip()
    if not raw_val:
        return None
    try:
        reset_epoch = float(raw_val)
    except ValueError:
        return None
    ref_now = time.time() if now is None else now
    return max(0.0, reset_epoch - ref_now)


class _IncrementalDecompressor:
    """
    True chunk-by-chunk streaming decompressor for `gzip` and `deflate` (both RFC 1950
    zlib-wrapped and RFC 1951 raw deflate) enforcing `max_bytes` on every chunk without
    ever concatenating the compressed input stream in memory.
    """

    def __init__(self, encoding: str, *, url: str, max_bytes: int) -> None:
        self.enc = encoding.lower().strip()
        self.url = url
        self.max_bytes = max_bytes
        self.total = 0
        self.out_parts: list[bytes] = []
        self._decomp: Any = None
        self._deflate_probe_buf = bytearray()

        if self.enc in ("gzip", "x-gzip"):
            self._decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif self.enc in ("", "identity", "none"):
            self._decomp = None
        elif self.enc != "deflate":
            raise HttpFetchError(f"Unsupported Content-Encoding: {encoding}", url=url, is_transient=False)

    def _append_checked(self, data: bytes) -> None:
        if not data:
            return
        self.total += len(data)
        if self.total > self.max_bytes:
            raise ResponseTooLargeError(self.url, self.max_bytes)
        self.out_parts.append(data)

    def _init_deflate_with_prefix(self, prefix: bytes) -> None:
        # Try RFC 1950 zlib header first; if invalid header, fall back to raw RFC 1951 (-MAX_WBITS)
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                candidate = zlib.decompressobj(wbits)
                piece = candidate.decompress(prefix, self.max_bytes - self.total + 1)
                self._decomp = candidate
                self._append_checked(piece)
                if candidate.unconsumed_tail:
                    raise ResponseTooLargeError(self.url, self.max_bytes)
                return
            except zlib.error:
                continue
        raise HttpFetchError("Invalid deflate stream", url=self.url, is_transient=True)

    def feed(self, chunk: bytes) -> None:
        if not chunk:
            return
        if self.enc in ("", "identity", "none"):
            self._append_checked(chunk)
            return

        if self.enc == "deflate" and self._decomp is None:
            self._deflate_probe_buf.extend(chunk)
            if len(self._deflate_probe_buf) < 2:
                return
            prefix = bytes(self._deflate_probe_buf)
            self._deflate_probe_buf.clear()
            self._init_deflate_with_prefix(prefix)
            return

        try:
            piece = self._decomp.decompress(chunk, self.max_bytes - self.total + 1)
        except zlib.error as exc:
            raise HttpFetchError(f"Corrupted {self.enc} stream: {exc}", url=self.url, is_transient=True) from exc

        self._append_checked(piece)
        if self._decomp.unconsumed_tail:
            raise ResponseTooLargeError(self.url, self.max_bytes)

    def finish(self) -> bytes:
        if self.enc == "deflate" and self._decomp is None and self._deflate_probe_buf:
            prefix = bytes(self._deflate_probe_buf)
            self._deflate_probe_buf.clear()
            self._init_deflate_with_prefix(prefix)

        if self._decomp is not None:
            try:
                tail = self._decomp.flush()
            except zlib.error as exc:
                raise HttpFetchError(f"Incomplete/corrupted {self.enc} trailer: {exc}", url=self.url, is_transient=True) from exc
            self._append_checked(tail)

        return b"".join(self.out_parts)


def _decompress_stream_chunked(
    raw_chunks: Iterable[bytes],
    encoding: str,
    *,
    url: str,
    max_bytes: int,
) -> bytes:
    """Stream-decompress an iterable of byte chunks while enforcing `max_bytes` at every step."""
    dec = _IncrementalDecompressor(encoding, url=url, max_bytes=max_bytes)
    for chunk in raw_chunks:
        dec.feed(chunk)
    return dec.finish()


TransportHook = Callable[[str, str, dict[str, str], float], tuple[int, dict[str, str], bytes]]


class HttpClient:
    """
    Thread-safe Keep-Alive HTTP client with bounded LRU connection pools, per-host semaphores,
    true streaming gzip/deflate decompression, `X-RateLimit-Reset` + `Retry-After` handling,
    per-domain adaptive circuit breaker, per-host telemetry, and deterministic `close()`.
    """

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        github_token: str | None = None,
        allow_gh_cli: bool = True,
        max_per_host: int = 4,
        max_pool_size: int = DEFAULT_MAX_POOL_SIZE,
        max_bytes: int = DEFAULT_MAX_BYTES,
        default_timeout: float = 25.0,
        max_retries: int = 3,
        max_redirects: int = 8,
        max_rate_limit_wait: float = 60.0,
        circuit_breaker_threshold: int = 5,
        circuit_breaker_cooldown: float = 30.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        time_fn: Callable[[], float] = time.time,
        transport_hook: TransportHook | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.github_token = github_token if github_token is not None else resolve_github_token(allow_gh_cli=allow_gh_cli)
        self.max_per_host = max(1, max_per_host)
        self.max_pool_size = max(1, max_pool_size)
        self.max_bytes = max_bytes
        self.default_timeout = default_timeout
        self.max_retries = max_retries
        self.max_redirects = max_redirects
        self.max_rate_limit_wait = max_rate_limit_wait
        self.circuit_breaker_threshold = max(2, circuit_breaker_threshold)
        self.circuit_breaker_cooldown = max(0.0, circuit_breaker_cooldown)
        self._sleep = sleep_fn
        self._time = time_fn
        self._transport_hook = transport_hook

        self._lock = threading.Lock()
        self._host_semaphores: dict[str, threading.Semaphore] = {}
        self._host_health: dict[str, dict[str, float | int]] = {}
        self._telemetry: dict[str, dict[str, Any]] = {}
        self._local = threading.local()
        self._all_thread_pools: list[OrderedDict[tuple[str, str, int, float], http.client.HTTPConnection]] = []
        self._ssl_ctx = ssl.create_default_context()
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        """Explicitly close all pooled sockets across all worker threads and reject future fetches."""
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

    def _ensure_open(self, url: str) -> None:
        if self._closed:
            raise HttpFetchError("HttpClient is closed", url=url, is_transient=False)

    def _get_semaphore(self, host: str) -> threading.Semaphore:
        h = host.lower()
        with self._lock:
            sem = self._host_semaphores.get(h)
            if sem is None:
                limit = min(2, self.max_per_host) if h == "api.github.com" else self.max_per_host
                sem = threading.Semaphore(limit)
                self._host_semaphores[h] = sem
            return sem

    def _get_thread_pool(self, url: str) -> OrderedDict[tuple[str, str, int, float], http.client.HTTPConnection]:
        with self._lock:
            if self._closed:
                raise HttpFetchError("HttpClient is closed", url=url, is_transient=False)
            pool = getattr(self._local, "pool", None)
            if pool is None:
                pool = OrderedDict()
                self._local.pool = pool
                self._all_thread_pools.append(pool)
            return pool

    def _acquire_connection(
        self,
        scheme: str,
        host: str,
        port: int,
        timeout: float,
        url: str,
    ) -> tuple[http.client.HTTPConnection, bool]:
        pool = self._get_thread_pool(url)

        # Prune any sockets closed passively by peers or prior errors
        dead_keys = [k for k, c in pool.items() if getattr(c, "sock", None) is None]
        for dk in dead_keys:
            dead_conn = pool.pop(dk, None)
            if dead_conn is not None:
                try:
                    dead_conn.close()
                except Exception:
                    pass

        key = (scheme, host, port, timeout)
        existing = pool.get(key)
        if existing is not None and getattr(existing, "sock", None) is not None:
            pool.move_to_end(key)
            return existing, True

        if scheme == "https":
            conn: http.client.HTTPConnection = http.client.HTTPSConnection(
                host, port, timeout=timeout, context=self._ssl_ctx
            )
        elif scheme == "http":
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        else:
            raise HttpFetchError(f"Unsupported URL scheme: {scheme}", url=url, is_transient=False)

        # Evict oldest connection if thread pool cap is reached
        while len(pool) >= self.max_pool_size:
            _, evicted = pool.popitem(last=False)
            try:
                evicted.close()
            except Exception:
                pass

        with self._lock:
            if self._closed:
                try:
                    conn.close()
                except Exception:
                    pass
                raise HttpFetchError("HttpClient is closed", url=url, is_transient=False)
            pool[key] = conn
        return conn, False

    def _discard_connection(self, scheme: str, host: str, port: int, timeout: float) -> None:
        pool = getattr(self._local, "pool", None)
        if pool is None:
            return
        conn = pool.pop((scheme, host, port, timeout), None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    def _ensure_host_telemetry(self, host: str) -> dict[str, Any]:
        h = host.lower() or "unknown"
        rec = self._telemetry.get(h)
        if rec is None:
            rec = {
                "domain": h,
                "requests": 0,
                "reused_connections": 0,
                "status_2xx": 0,
                "status_304": 0,
                "status_3xx": 0,
                "status_4xx": 0,
                "status_5xx": 0,
                "rate_limited": 0,
                "network_errors": 0,
                "circuit_breaker_trips": 0,
                "bytes_downloaded": 0,
                "total_latency_ms": 0.0,
            }
            self._telemetry[h] = rec
        return rec

    def _record_hop_telemetry(
        self,
        host: str,
        *,
        status: int | None,
        reused: bool,
        bytes_len: int,
        latency_ms: float,
        rate_limited: bool = False,
        network_error: bool = False,
    ) -> None:
        with self._lock:
            rec = self._ensure_host_telemetry(host)
            rec["requests"] += 1
            if reused:
                rec["reused_connections"] += 1
            rec["bytes_downloaded"] += bytes_len
            rec["total_latency_ms"] += max(0.0, latency_ms)
            if rate_limited:
                rec["rate_limited"] += 1
            if network_error or status is None:
                rec["network_errors"] += 1
            elif status == 304:
                rec["status_304"] += 1
            elif 200 <= status < 300:
                rec["status_2xx"] += 1
            elif 300 <= status < 400:
                rec["status_3xx"] += 1
            elif 400 <= status < 500:
                rec["status_4xx"] += 1
            elif status >= 500:
                rec["status_5xx"] += 1

    def _check_circuit_before_hop(self, host: str, url: str) -> float:
        """Return adaptive pre-request delay if degraded, or raise if circuit breaker is open."""
        h = host.lower()
        if not h:
            return 0.0
        now = self._time()
        with self._lock:
            state = self._host_health.get(h)
            if not state:
                return 0.0
            open_until = float(state.get("open_until", 0.0))
            if now < open_until:
                rec = self._ensure_host_telemetry(h)
                rec["circuit_breaker_trips"] += 1
                remaining = round(open_until - now, 2)
                raise HttpFetchError(
                    f"Circuit breaker open for {h} ({remaining}s cooldown remaining)",
                    url=url,
                    status_code=503,
                    is_transient=True,
                    final_url=url,
                )
            consec = int(state.get("consecutive_failures", 0))
            if consec >= 2 and consec < self.circuit_breaker_threshold:
                # Adaptive pacing before circuit trips so concurrent workers ease pressure
                return min(0.25 * (2 ** (consec - 2)), 2.0)
        return 0.0

    def _record_host_outcome(self, host: str, *, degraded: bool) -> None:
        h = host.lower()
        if not h:
            return
        now = self._time()
        with self._lock:
            state = self._host_health.setdefault(h, {"consecutive_failures": 0, "open_until": 0.0})
            if not degraded:
                state["consecutive_failures"] = 0
                state["open_until"] = 0.0
            else:
                consec = int(state["consecutive_failures"]) + 1
                state["consecutive_failures"] = consec
                if consec >= self.circuit_breaker_threshold and self.circuit_breaker_cooldown > 0:
                    state["open_until"] = max(float(state["open_until"]), now + self.circuit_breaker_cooldown)

    def get_telemetry_summary(self) -> list[dict[str, Any]]:
        """Return deterministically sorted per-domain HTTP, Keep-Alive, 304, and latency metrics."""
        with self._lock:
            snapshot = [dict(v) for v in self._telemetry.values()]
        snapshot.sort(key=lambda r: r["domain"])
        result: list[dict[str, Any]] = []
        for r in snapshot:
            reqs = r["requests"]
            denom = max(1, reqs)
            errors = r["status_4xx"] + r["status_5xx"] + r["network_errors"]
            result.append(
                {
                    "domain": r["domain"],
                    "requests": reqs,
                    "reused_connections": r["reused_connections"],
                    "reuse_rate_pct": round(100.0 * r["reused_connections"] / denom, 1),
                    "status_2xx": r["status_2xx"],
                    "status_304": r["status_304"],
                    "hit_304_rate_pct": round(100.0 * r["status_304"] / denom, 1),
                    "bytes_downloaded": r["bytes_downloaded"],
                    "avg_latency_ms": round(r["total_latency_ms"] / denom, 1),
                    "total_latency_ms": round(r["total_latency_ms"], 1),
                    "errors": errors,
                    "rate_limited": r["rate_limited"],
                    "circuit_breaker_trips": r["circuit_breaker_trips"],
                }
            )
        return result

    def _single_hop(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        timeout: float,
    ) -> tuple[int, dict[str, str], bytes, bool]:
        """Execute a single HTTP hop with streaming decompression and stale-Keep-Alive recovery."""
        self._ensure_open(url)
        parsed = urllib.parse.urlsplit(url)
        scheme = parsed.scheme.lower()
        host = (parsed.hostname or "").lower()
        if not host:
            raise HttpFetchError(f"Invalid URL missing host: {url}", url=url, is_transient=False)

        adaptive_delay = self._check_circuit_before_hop(host, url)
        if adaptive_delay > 0:
            self._sleep(adaptive_delay)

        t0 = time.monotonic()

        if self._transport_hook is not None:
            try:
                status, resp_headers, raw_body = self._transport_hook(method, url, headers, timeout)
            except HttpFetchError as exc:
                lat_ms = (time.monotonic() - t0) * 1000.0
                self._record_hop_telemetry(host, status=exc.status_code, reused=False, bytes_len=0, latency_ms=lat_ms, network_error=True)
                if exc.is_transient:
                    self._record_host_outcome(host, degraded=True)
                raise
            norm_headers = {k.lower(): v for k, v in resp_headers.items()}
            is_rl = status == 429 or (status == 403 and (norm_headers.get("x-ratelimit-remaining") == "0" or "retry-after" in norm_headers))
            if method.upper() == "HEAD" or status in (204, 304):
                lat_ms = (time.monotonic() - t0) * 1000.0
                self._record_hop_telemetry(host, status=status, reused=False, bytes_len=0, latency_ms=lat_ms, rate_limited=is_rl)
                self._record_host_outcome(host, degraded=(status in CIRCUIT_TRIP_STATUS_CODES or is_rl))
                return status, norm_headers, b"", False
            if len(raw_body) > self.max_bytes:
                raise ResponseTooLargeError(url, self.max_bytes)
            enc = norm_headers.get("content-encoding", "")
            if enc and enc.lower() not in ("identity", "none"):
                slices = [raw_body[i : i + CHUNK_SIZE] for i in range(0, len(raw_body), CHUNK_SIZE)] or [b""]
                body = _decompress_stream_chunked(slices, enc, url=url, max_bytes=self.max_bytes)
            else:
                body = raw_body
            lat_ms = (time.monotonic() - t0) * 1000.0
            self._record_hop_telemetry(host, status=status, reused=False, bytes_len=len(body), latency_ms=lat_ms, rate_limited=is_rl)
            self._record_host_outcome(host, degraded=(status in CIRCUIT_TRIP_STATUS_CODES or is_rl))
            return status, norm_headers, body, False

        port = parsed.port or (443 if scheme == "https" else 80)
        target_path = parsed.path or "/"
        if parsed.query:
            target_path = f"{target_path}?{parsed.query}"

        sem = self._get_semaphore(host)
        with sem:
            for stale_retry in (0, 1):
                conn, reused = self._acquire_connection(scheme, host, port, timeout, url)
                try:
                    conn.request(method.upper(), target_path, headers=headers)
                    resp = conn.getresponse()
                    status = resp.status
                    norm_headers = {k.lower(): v for k, v in resp.getheaders()}
                    is_rl = status == 429 or (
                        status == 403
                        and (norm_headers.get("x-ratelimit-remaining") == "0" or "retry-after" in norm_headers)
                    )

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
                        lat_ms = (time.monotonic() - t0) * 1000.0
                        self._record_hop_telemetry(host, status=status, reused=reused, bytes_len=0, latency_ms=lat_ms, rate_limited=is_rl)
                        self._record_host_outcome(host, degraded=(status in CIRCUIT_TRIP_STATUS_CODES or is_rl))
                        return status, norm_headers, b"", reused

                    enc = norm_headers.get("content-encoding", "")
                    decompressor = _IncrementalDecompressor(enc, url=url, max_bytes=self.max_bytes)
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
                        try:
                            decompressor.feed(chunk)
                        except ResponseTooLargeError:
                            resp.close()
                            self._discard_connection(scheme, host, port, timeout)
                            raise

                    if resp.will_close or norm_headers.get("connection", "").lower() == "close":
                        self._discard_connection(scheme, host, port, timeout)

                    body = decompressor.finish()
                    lat_ms = (time.monotonic() - t0) * 1000.0
                    self._record_hop_telemetry(host, status=status, reused=reused, bytes_len=len(body), latency_ms=lat_ms, rate_limited=is_rl)
                    self._record_host_outcome(host, degraded=(status in CIRCUIT_TRIP_STATUS_CODES or is_rl))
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
                        # Stale Keep-Alive socket closed passively by upstream: reconnect transparently
                        continue
                    lat_ms = (time.monotonic() - t0) * 1000.0
                    self._record_hop_telemetry(host, status=None, reused=reused, bytes_len=0, latency_ms=lat_ms, network_error=True)
                    self._record_host_outcome(host, degraded=True)
                    raise HttpFetchError(f"Connection error: {exc}", url=url, is_transient=True) from exc
                except (TimeoutError, socket.timeout, socket.gaierror, ssl.SSLError, OSError) as exc:
                    self._discard_connection(scheme, host, port, timeout)
                    lat_ms = (time.monotonic() - t0) * 1000.0
                    self._record_hop_telemetry(host, status=None, reused=reused, bytes_len=0, latency_ms=lat_ms, network_error=True)
                    self._record_host_outcome(host, degraded=True)
                    raise HttpFetchError(f"Network/TLS error: {exc}", url=url, is_transient=True) from exc

        raise HttpFetchError("Unreachable connection state", url=url, is_transient=True)

    def _compute_rate_or_retry_wait(
        self,
        status: int,
        resp_headers: dict[str, str],
        attempt: int,
        url: str,
        current_url: str,
    ) -> float:
        now = self._time()
        ra = parse_retry_after(resp_headers.get("retry-after"), now=now)
        if ra is not None:
            if ra > self.max_rate_limit_wait:
                raise HttpFetchError(
                    f"HTTP {status} Retry-After ({ra:.1f}s) exceeds max_rate_limit_wait ({self.max_rate_limit_wait}s)",
                    url=url,
                    status_code=status,
                    is_transient=True,
                    final_url=current_url,
                    headers=resp_headers,
                )
            return ra

        if status == 429 or resp_headers.get("x-ratelimit-remaining") == "0":
            rl_wait = parse_rate_limit_reset(resp_headers, now=now)
            if rl_wait is not None:
                if rl_wait > self.max_rate_limit_wait:
                    raise HttpFetchError(
                        f"HTTP {status} X-RateLimit-Reset ({rl_wait:.1f}s) exceeds max_rate_limit_wait ({self.max_rate_limit_wait}s)",
                        url=url,
                        status_code=status,
                        is_transient=True,
                        final_url=current_url,
                        headers=resp_headers,
                    )
                return rl_wait

        base = 2.0 if status == 403 else 1.2
        return min(base * (2**attempt) + random.uniform(0.05, 0.45), 20.0)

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
        Fetch `url` with Keep-Alive reuse, streaming gzip/deflate decompression,
        redirect tracking, conditional `304` handling, `Retry-After` / `X-RateLimit-Reset`
        backoff, and per-domain circuit-breaker protection.
        """
        self._ensure_open(url)
        req_timeout = self.default_timeout if timeout is None else timeout
        max_attempts = max(1, self.max_retries if retries is None else retries)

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

                    is_github_403_rl = status == 403 and (
                        resp_headers.get("x-ratelimit-remaining") == "0" or "retry-after" in resp_headers
                    )
                    if status in TRANSIENT_STATUS_CODES or is_github_403_rl:
                        if attempt < max_attempts - 1:
                            wait = self._compute_rate_or_retry_wait(
                                status, resp_headers, attempt, url, current_url
                            )
                            self._sleep(wait)
                            continue
                        label = "HTTP 403 (Rate Limit Exceeded)" if is_github_403_rl else f"HTTP {status}"
                        raise HttpFetchError(
                            label,
                            url=url,
                            status_code=status,
                            is_transient=True,
                            final_url=current_url,
                            headers=resp_headers,
                        )
                    break
                except ResponseTooLargeError:
                    raise
                except HttpFetchError as exc:
                    # Do not retry if client was closed or circuit breaker tripped or rate-limit window exceeds cap
                    if (
                        exc.is_transient
                        and attempt < max_attempts - 1
                        and "Circuit breaker open" not in str(exc)
                        and "exceeds max_rate_limit_wait" not in str(exc)
                    ):
                        wait = min(1.2 * (2**attempt) + random.uniform(0.05, 0.45), 15.0)
                        self._sleep(wait)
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
