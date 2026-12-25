"""Bounded HTTPS crawling for the local DocWeft app."""
from collections import deque
from dataclasses import dataclass
import http.client
import ipaddress
import re
import socket
import ssl
from threading import Timer
import time
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit

import certifi
from protego import Protego

from .crawler import MAX_DEPTH, MAX_PAGES, USER_AGENT, Page, extract_page

MAX_HTML_BYTES = 1024 * 1024
MAX_ROBOTS_BYTES = 512 * 1024
MAX_REDIRECTS = 5
CRAWL_SECONDS = 120
SOCKET_TIMEOUT = 8
REDIRECTS = {301, 302, 303, 307, 308}
NAT64_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class CrawlError(ValueError):
    """An actionable message safe to show in the crawl status."""


class CrawlStopped(CrawlError):
    pass


class PagesSkipped(CrawlError):
    pass


def checked_path(path: str) -> str:
    for segment in path.split("/"):
        decoded = unquote(segment)
        if (decoded in (".", "..") or any(c in decoded for c in ("/", "\\", "%"))
                or any(ord(c) < 32 or ord(c) == 127 for c in decoded)):
            raise CrawlError("The URL contains an unsupported path.")
    return unquote(path)


def normalize_root(raw: str) -> str:
    raw = raw.strip()
    if len(raw) > 2048 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in raw) or "\\" in raw:
        raise CrawlError("Enter a valid public HTTPS URL.")
    try:
        parsed = urlsplit(raw)
        host = (parsed.hostname or "").encode("idna").decode("ascii").lower()
        port = parsed.port
    except (ValueError, UnicodeError) as exc:
        raise CrawlError("Enter a valid public HTTPS URL.") from exc
    if (parsed.scheme != "https" or parsed.username is not None or port not in (None, 443)
            or "." not in host or len(host) > 253
            or not all(DNS_LABEL.fullmatch(label) for label in host.split("."))
            or not any(char.isalpha() for char in host.split(".")[-1])):
        raise CrawlError("Enter a public HTTPS domain on the standard port.")
    if host.endswith((".local", ".localhost", ".internal", ".test", ".invalid", ".example", ".onion", ".home.arpa")):
        raise CrawlError("The URL must point to a public website.")
    if parsed.query:
        raise CrawlError("Use a documentation URL without query parameters.")
    path = parsed.path or "/"
    checked_path(path)
    if not path.isascii():
        path = quote(path, safe="/%:@!$&'()*+,;=-._~")
    return urlunsplit(("https", host, path, "", ""))


def public_addresses(host: str) -> list[str]:
    try:
        entries = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise CrawlError("Could not resolve this website.") from exc
    addresses = list(dict.fromkeys(ipaddress.ip_address(entry[4][0]) for entry in entries))
    ipv4_records = {ip for ip in addresses if isinstance(ip, ipaddress.IPv4Address)}
    resolved = []
    for ip in addresses:
        if isinstance(ip, ipaddress.IPv6Address) and ip in NAT64_PREFIX:
            # Ignore a DNS64 alias only when the resolver also returned its IPv4 record.
            # The IPv4 record is validated below and is the actual connection target.
            translated = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
            if translated in ipv4_records:
                continue
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_link_local or (
            isinstance(ip, ipaddress.IPv6Address)
            and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip not in ipaddress.ip_network("2000::/3"))
        ):
            raise CrawlError("This domain resolves to a network address DocWeft cannot crawl.")
        resolved.append(str(ip))
    if not resolved:
        raise CrawlError("Could not resolve this website.")
    return resolved


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, address: str, timeout: float) -> None:
        self.address = address
        self.tls_context = ssl.create_default_context(cafile=certifi.where())
        super().__init__(host, timeout=timeout, context=self.tls_context)

    def connect(self) -> None:
        connection = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self.tls_context.wrap_socket(connection, server_hostname=self.host)
        except BaseException:
            connection.close()
            raise


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def fetch_once(url: str, *, max_bytes: int, deadline: float, robots: bool) -> Response:
    parsed = urlsplit(url)
    host = parsed.hostname
    assert host is not None
    addresses = public_addresses(host)
    last_error: OSError | None = None
    for address in addresses[:4]:
        timeout = remaining_timeout(deadline)
        connection = PinnedHTTPSConnection(host, address, timeout)
        try:
            connection.connect()
        except OSError as exc:
            connection.close()
            last_error = exc
            continue

        transport = connection.sock
        assert transport is not None

        def interrupt_request() -> None:
            try:
                transport.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        timer = Timer(min(15.0, max(0.0, deadline - time.monotonic())), interrupt_request)
        timer.daemon = True
        timer.start()
        try:
            transport.settimeout(remaining_timeout(deadline))
            connection.request("GET", parsed.path, headers={
                "User-Agent": f"{USER_AGENT}/0.1", "Accept-Encoding": "identity",
                "Accept": "text/plain" if robots else "text/html, application/xhtml+xml",
                "Connection": "close",
            })
            transport.settimeout(remaining_timeout(deadline))
            with connection.getresponse() as response:
                headers = {name.lower(): value for name, value in response.getheaders()}
                if response.status != 200:
                    return Response(response.status, headers, b"")
                media_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
                allowed_types = {"", "text/plain"} if robots else {"text/html", "application/xhtml+xml"}
                if media_type not in allowed_types:
                    raise CrawlError("The website did not return robots.txt." if robots
                                     else "This URL did not return an HTML page.")
                if headers.get("content-encoding", "identity").strip().lower() != "identity":
                    raise CrawlError("This website sent an unsupported compressed response.")
                body = bytearray()
                while len(body) <= max_bytes:
                    transport.settimeout(remaining_timeout(deadline))
                    chunk = response.read1(min(16384, max_bytes + 1 - len(body)))
                    if not chunk:
                        return Response(response.status, headers, bytes(body))
                    body.extend(chunk)
                    if len(body) <= max_bytes and response.isclosed():
                        return Response(response.status, headers, bytes(body))
                raise CrawlError("The website returned a page larger than the crawl limit.")
        except (OSError, http.client.HTTPException) as exc:
            raise CrawlError("The website timed out or sent an invalid response.") from exc
        finally:
            timer.cancel()
            connection.close()

    raise CrawlError("Could not establish a verified HTTPS connection to this website.") from last_error


def remaining_timeout(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise CrawlStopped("The crawl reached its time limit.")
    return min(remaining, SOCKET_TIMEOUT)


class Site:
    def __init__(self, root: str) -> None:
        self.root = normalize_root(root)
        parsed = urlsplit(self.root)
        self.host = parsed.netloc
        path = checked_path(parsed.path)
        last = path.rstrip("/").rsplit("/", 1)[-1]
        # A filename uses its enclosing folder. An extensionless root is a section.
        self.section = path.rsplit("/", 1)[0] if "." in last and not path.endswith("/") else path.rstrip("/")
        self.deadline = time.monotonic() + CRAWL_SECONDS
        self.last_request: float | None = None
        self.delay = 1.0

    def scoped(self, href: str, base: str, *, robots: bool = False) -> str | None:
        try:
            url = normalize_root(urljoin(base, href))
            parsed = urlsplit(url)
            path = checked_path(parsed.path)
        except ValueError:
            return None
        if parsed.netloc != self.host:
            return None
        if not robots and path != self.section and not path.startswith(self.section + "/"):
            return None
        return url

    def fetch(self, url: str, *, rules: Protego | None = None) -> tuple[str, Response]:
        robots = rules is None
        redirects = set()
        while True:
            if url in redirects or len(redirects) > MAX_REDIRECTS:
                raise CrawlError("This website returned too many redirects.")
            redirects.add(url)
            if rules is not None and not rules.can_fetch(url, USER_AGENT):
                raise CrawlError("robots.txt does not allow crawling this page.")
            if self.last_request is not None:
                wait = max(0.0, self.delay - (time.monotonic() - self.last_request))
                if wait >= self.deadline - time.monotonic():
                    raise CrawlStopped("The crawl reached its time limit.")
                time.sleep(wait)
            self.last_request = time.monotonic()
            response = fetch_once(url, max_bytes=MAX_ROBOTS_BYTES if robots else MAX_HTML_BYTES,
                                  deadline=self.deadline, robots=robots)
            if response.status not in REDIRECTS:
                return url, response
            target = self.scoped(response.headers.get("location", ""), url, robots=robots)
            if not target:
                raise CrawlError("The website redirected outside the allowed host or section. Use the final HTTPS URL.")
            url = target

    def rules(self) -> Protego:
        _, response = self.fetch(f"https://{self.host}/robots.txt")
        if response.status in (404, 410):
            return Protego.parse("")
        if response.status != 200:
            raise CrawlError(f"Could not verify robots.txt (HTTP {response.status}).")
        rules = Protego.parse(response.body.decode("utf-8-sig", errors="replace"))
        rate = rules.request_rate(USER_AGENT)
        seconds_per_request = rate.seconds / rate.requests if rate and rate.requests > 0 else 0
        self.delay = max(1.0, rules.crawl_delay(USER_AGENT) or 0, seconds_per_request)
        return rules


def crawl_public_pages(root: str):
    site = Site(root)
    rules = site.rules()
    frontier = deque([(site.root, 0)])
    discovered = {site.root}
    saved = set()
    skipped = 0
    while frontier:
        requested_url, depth = frontier.popleft()
        if requested_url in saved:
            continue
        if not rules.can_fetch(requested_url, USER_AGENT):
            if depth == 0:
                raise CrawlError("robots.txt does not allow crawling the starting URL.")
            skipped += 1
            continue
        try:
            url, response = site.fetch(requested_url, rules=rules)
            if response.status in (429, 503):
                raise CrawlStopped(f"The website asked the crawler to slow down (HTTP {response.status}).")
            if response.status != 200:
                raise CrawlError(f"The website returned HTTP {response.status}.")
            if url in saved:
                continue
            page, links = extract_page(url, response.body, lambda href: site.scoped(href, url))
        except CrawlStopped:
            raise
        except CrawlError:
            if depth == 0:
                raise
            skipped += 1
            continue
        except ValueError as exc:
            if depth == 0:
                raise CrawlError("No readable HTML content was found at this URL.") from exc
            skipped += 1
            continue
        saved.add(url)
        yield page
        if depth < MAX_DEPTH:
            for link in links:
                if link not in discovered and len(discovered) < MAX_PAGES:
                    discovered.add(link)
                    frontier.append((link, depth + 1))
    if skipped:
        raise PagesSkipped(f"{skipped} linked pages were skipped because they were unavailable or disallowed.")
