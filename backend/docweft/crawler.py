"""HTML extraction and the bundled sample crawl."""
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from markdownify import markdownify

SOURCE_ID = "sample-docs"
ORIGIN = "https://sample.docweft.example"
ROOT_URL = f"{ORIGIN}/docs/index.html"
USER_AGENT = "DocWeft"
MAX_PAGES = 25
MAX_DEPTH = 2
MAX_BYTES = 256 * 1024
FIXTURES = Path(__file__).with_name("sample_docs")


@dataclass(frozen=True)
class Page:
    url: str
    title: str
    markdown: str


def scoped_url(href: str, base: str) -> str | None:
    try:
        url = urlsplit(urljoin(base, href))
    except ValueError:
        return None
    if (url.scheme, url.netloc) != ("https", "sample.docweft.example") or url.query:
        return None
    path = unquote(url.path)
    if not re.fullmatch(r"/docs/[a-z0-9-]+\.html", path):
        return None
    return ORIGIN + path


def extract_page(url: str, html: bytes, scope: Callable[[str], str | None]) -> tuple[Page, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup.find("article") or soup.body or soup
    for tag in main.select("script, style, header, footer, nav, aside, template, form, noscript, iframe"):
        tag.decompose()

    links = []
    for link in main.select("a[href]"):
        parsed = scope(str(link["href"]))
        if parsed:
            links.append(parsed)
            link["href"] = parsed
        else:
            link.unwrap()

    heading = main.find("h1") or soup.title
    title = heading.get_text(" ", strip=True) if heading else urlsplit(url).path.rsplit("/", 1)[-1]
    markdown = markdownify(str(main), heading_style="ATX").strip()
    if not markdown:
        raise ValueError("No extractable text.")
    return Page(url, (title or "Untitled page")[:240], markdown), links


def crawl_pages() -> Iterator[Page]:
    robots = RobotFileParser()
    robots.parse((FIXTURES / "robots.txt").read_text().splitlines())
    frontier = deque([(ROOT_URL, 0)])
    visited = {ROOT_URL}
    while frontier:
        url, depth = frontier.popleft()
        if not robots.can_fetch(USER_AGENT, url):
            continue
        filename = url.rsplit("/", 1)[-1]
        with (FIXTURES / filename).open("rb") as document:
            html = document.read(MAX_BYTES + 1)
        if len(html) > MAX_BYTES:
            raise ValueError(f"Sample page exceeds the size limit: {filename}")
        page, links = extract_page(url, html, lambda href: scoped_url(href, url))
        yield page
        if depth < MAX_DEPTH:
            for link in links:
                if link not in visited and len(visited) < MAX_PAGES:
                    visited.add(link)
                    frontier.append((link, depth + 1))
