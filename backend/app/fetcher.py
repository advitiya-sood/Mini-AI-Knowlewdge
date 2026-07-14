from __future__ import annotations

import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class _TextExtractor(HTMLParser):
    """HTML Parser that extracts readable text while skipping code scripts, styles, navigation, etc."""
    ignored_tags = {"script", "style", "noscript", "svg", "footer", "nav"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._ignored_depth = 0
        self.title: str | None = None
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        # Keep track of depth in ignored tags to handle nested structures correctly
        if tag in self.ignored_tags:
            self._ignored_depth += 1
        if tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in self.ignored_tags and self._ignored_depth:
            self._ignored_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        # Ignore text node if it falls inside a style/script/nav tag
        if self._ignored_depth:
            return
        text = " ".join(data.split())
        if text:
            self.parts.append(text)
            if self._in_title and not self.title:
                self.title = text


class _NoRedirect(HTTPRedirectHandler):
    """HTTP redirect handler designed to reject redirects to prevent SSRF vulnerabilities.
    
    Prevents a malicious caller from redirecting a public request to an internal local address
    (e.g., localhost, AWS metadata server).
    """

    def redirect_request(self, request, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def _is_safe_public_url(url: str) -> None:
    """Verifies that a URL uses http/https, resolves, and points to a global public IP address.
    
    Acts as a defense against Server-Side Request Forgery (SSRF) by blocking private subnets
    (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16) and localhost/loopback addresses.
    """
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http(s) URLs are supported.")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as error:
        raise ValueError("The URL host could not be resolved.") from error
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise ValueError("Private, loopback, and local network URLs are not allowed.")


def fetch_page(url: str) -> tuple[str, str]:
    """Fetches a public web page, extracts its title and plain text, and returns them.
    
    Ensures content is text/html or text/plain, restricts fetch size to 1MB, and runs HTML
    parsing to extract the readable body content.
    """
    _is_safe_public_url(url)
    request = Request(url, headers={"User-Agent": "KnowledgeInboxBot/1.0"})
    try:
        # Open URL with redirects disabled to mitigate SSRF
        with build_opener(_NoRedirect()).open(request, timeout=10) as response:  # nosec B310: host is validated above
            content_type = response.headers.get_content_type()
            if content_type not in {"text/html", "text/plain"}:
                raise ValueError("The URL must return an HTML or plain-text page.")
            # Bound memory usage by reading at most 1,000,000 bytes
            body = response.read(1_000_000).decode(response.headers.get_content_charset() or "utf-8", "replace")
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("Could not fetch the URL. Check that it is publicly reachable.") from error

    parser = _TextExtractor()
    parser.feed(body)
    content = " ".join(parser.parts)
    if len(content) < 40:
        raise ValueError("The URL did not contain enough readable text to save.")
    return parser.title or urlparse(url).netloc, content

