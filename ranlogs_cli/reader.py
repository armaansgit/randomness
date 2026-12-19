"""Read the dated sections from the published Ranlogs page."""

from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_URL = "https://ranlog.pages.dev/"
MAX_PAGE_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class Post:
    date: str
    body: str

    @property
    def title(self) -> str:
        return next((line.strip() for line in self.body.splitlines() if line.strip()), self.date)


class LogParser(HTMLParser):
    """Extract the contents of details.log-entry from the site HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.posts = []
        self.depth = 0
        self.in_summary = False
        self.skip = 0
        self.pre = False
        self.date_parts = []
        self.parts = []
        self.lists = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "details":
            if self.depth:
                self.depth += 1
            elif "log-entry" in (attrs.get("class") or "").split():
                self.depth = 1
                self.date_parts, self.parts, self.lists, self.links = [], [], [], []
            return
        if not self.depth:
            return
        if tag in ("script", "style"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "summary":
            self.in_summary = True
            return
        if self.in_summary:
            return
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre"):
            self.parts.append("\n\n")
        if tag == "pre":
            self.pre = True
        elif tag == "br":
            self.parts.append("\n")
        elif tag in ("ul", "ol"):
            self.parts.append("\n")
            self.lists.append([tag, 0])
        elif tag == "li":
            self.parts.append("\n")
            if self.lists and self.lists[-1][0] == "ol":
                self.lists[-1][1] += 1
                self.parts.append(f"{self.lists[-1][1]}. ")
            else:
                self.parts.append("• ")
        elif tag == "img":
            alt = attrs.get("alt") or "Image"
            self.parts.append(f"[Image: {alt}]" if alt != "Image" else "[Image]")
        elif tag == "a":
            self.links.append((attrs.get("href") or "", len(self.parts)))

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "details":
            self.depth -= 1
            if not self.depth:
                date = " ".join("".join(self.date_parts).split())
                body = "".join(self.parts)
                body = re.sub(r"[ \t]*\n[ \t]*", "\n", body)
                body = re.sub(r"\n{3,}", "\n\n", body).strip()
                if date and body:
                    self.posts.append(Post(date, body))
            return
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
            return
        if self.skip:
            return
        if tag == "summary":
            self.in_summary = False
            return
        if self.in_summary:
            return
        if tag == "pre":
            self.pre = False
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre"):
            self.parts.append("\n\n")
        elif tag == "li":
            self.parts.append("\n")
        elif tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            self.parts.append("\n\n")
        elif tag == "a" and self.links:
            href, start = self.links.pop()
            label = "".join(self.parts[start:]).strip()
            if href.startswith(("https://", "http://")) and href != label:
                self.parts.append(f" ({href})")

    def handle_data(self, data):
        if not self.depth or self.skip:
            return
        # Keep printable text and line breaks for the terminal display.
        data = "".join(c for c in data if c.isprintable() or c in "\n\t")
        if self.in_summary:
            self.date_parts.append(data)
        else:
            self.parts.append(data if self.pre else re.sub(r"\s+", " ", data))


def parse_posts(page: str) -> list[Post]:
    parser = LogParser()
    parser.feed(page)
    parser.close()
    return list(reversed(parser.posts))


class LoadError(Exception):
    pass


def cache_path(url: str) -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    key = sha256(url.encode("utf-8")).hexdigest()[:16]
    return root / "ranlogs" / f"{key}.html"


def save_cache(path: Path, page: str) -> None:
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(page)
        temporary.replace(path)
    except OSError:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def load_posts(url: str = DEFAULT_URL, file: Path | None = None) -> tuple[list[Post], str]:
    if file is not None:
        try:
            posts = parse_posts(file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as exc:
            raise LoadError(f"Could not read {file}: {exc}") from exc
        if not posts:
            raise LoadError(f"No dated logs found in {file}.")
        return posts, "Local file"

    if urlsplit(url).scheme not in ("http", "https"):
        raise LoadError("The source URL must use http or https.")
    path = cache_path(url)
    try:
        request = Request(url, headers={"User-Agent": "ranlogs-cli/0.1"})
        with urlopen(request, timeout=8) as response:
            data = response.read(MAX_PAGE_BYTES + 1)
            if len(data) > MAX_PAGE_BYTES:
                raise LoadError("The published page is too large to read.")
            page = data.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        posts = parse_posts(page)
        if not posts:
            raise LoadError("No dated logs found on the published page.")
        save_cache(path, page)
        return posts, "Live"
    except (OSError, URLError, ValueError, LookupError, LoadError) as exc:
        try:
            posts = parse_posts(path.read_text(encoding="utf-8"))
            if posts:
                return posts, "Cached, offline"
        except (OSError, UnicodeError):
            pass
        raise LoadError(f"Could not load {url}: {exc}") from exc
