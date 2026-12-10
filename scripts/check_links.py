"""Internal link check: python scripts/check_links.py [dist].

Every internal href/src in the built HTML must name a file in dist, and a #fragment must name
an id (or <a name>) in its target page. Links with a scheme (http, https, mailto, tel, data,
javascript) or a host (//example.com) are skipped; the daily live check covers external ones.
Exits 1 and names each dead link.
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class Page(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.links.append(value)
            elif value and (key == "id" or (key == "name" and tag == "a")):
                self.ids.add(value)


def is_dead(dist: Path, pages: dict[Path, Page], page: Path, link: str) -> bool:
    url = urlsplit(link)
    if url.scheme or url.netloc:
        return False
    path = unquote(url.path)
    target = ((dist if path.startswith("/") else page.parent) / path.lstrip("/")).resolve() if path else page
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
    dead = [(p, link) for p, page in pages.items() for link in page.links if is_dead(dist, pages, p, link)]
    for page, link in dead:
        print(f"dead link {link} in {page.relative_to(dist).as_posix()}")
    print(f"check_links: {len(pages)} page(s), {len(dead)} dead link(s)")
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
