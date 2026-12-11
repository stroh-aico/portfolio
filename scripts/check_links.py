"""Internal link check: python scripts/check_links.py [dist].

Each internal href/src must name a file in dist, and a #fragment an id (or <a name>) in its
target page. Links with a scheme or a host are skipped (the daily live check covers them).
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.links, self.ids = [], set()
        self.base_href: str | None = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if tag == "base" and key == "href":
                if self.base_href is None:
                    self.base_href = value if value is not None else ""
            elif key in ("href", "src") and value:
                self.links.append(value)
            elif value and (key == "id" or (key == "name" and tag == "a")):
                self.ids.add(value)


def base_url(dist: Path, path: Path, page: Page) -> str:
    document_url = "/" + quote(path.relative_to(dist).as_posix())
    return urljoin(document_url, page.base_href) if page.base_href is not None else document_url


def is_dead(dist: Path, pages: dict[Path, Page], base: str, link: str) -> bool:
    origin = urlsplit(base)
    url = urlsplit(link)
    if origin.scheme or origin.netloc or url.scheme or url.netloc:
        return False
    url = urlsplit(urljoin(base, link))
    path = unquote(url.path).lstrip("/")
    target = (dist / path).resolve()
    target = target / "index.html" if target.is_dir() else target
    if not (target.is_relative_to(dist) and target.is_file()):
        return True
    fragment = unquote(url.fragment)
    return bool(fragment and fragment != "top" and target in pages and fragment not in pages[target].ids)


def main(argv: list[str]) -> int:
    dist = Path(argv[0] if argv else "dist").resolve()
    pages = {p: Page(p.read_text(encoding="utf-8")) for p in sorted(dist.rglob("*.html"))}
    if not pages:
        print(f"check_links: no HTML under {dist}", file=sys.stderr)
        return 1
    dead = []
    for path, page in pages.items():
        base = base_url(dist, path, page)
        for link in page.links:
            if is_dead(dist, pages, base, link):
                dead.append((path, link))
    for path, link in dead:
        print(f"dead link {link} in {path.relative_to(dist).as_posix()}")
    print(f"check_links: {len(pages)} page(s), {len(dead)} dead link(s)")
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
