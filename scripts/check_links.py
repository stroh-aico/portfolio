"""Internal link check: python scripts/check_links.py [dist].

Every internal href/src in the built HTML must name a file in dist. Links with a scheme
(http, https, mailto, tel, data, javascript) or a host (//example.com) are skipped;
the daily live check covers external ones. Exits 1 and names each dead link.
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlsplit

ATTRS = {"href", "src"}


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.found += [v for k, v in attrs if k in ATTRS and v]


def exists(dist: Path, page: Path, link: str) -> bool:
    url = urlsplit(urldefrag(link)[0])
    if url.scheme or url.netloc or not url.path:
        return True
    path = unquote(url.path)
    base = dist if path.startswith("/") else page.parent
    target = (base / path.lstrip("/")).resolve()
    if not target.is_relative_to(dist):
        return False
    return target.is_file() or (target / "index.html").is_file()


def main(argv: list[str]) -> int:
    dist = Path(argv[0] if argv else "dist").resolve()
    pages = sorted(dist.rglob("*.html"))
    if not pages:
        print(f"check_links: no HTML under {dist}", file=sys.stderr)
        return 1
    dead = []
    for page in pages:
        parser = Links()
        parser.feed(page.read_text(encoding="utf-8"))
        dead += [(page, link) for link in parser.found if not exists(dist, page, link)]
    for page, link in dead:
        print(f"dead link {link} in {page.relative_to(dist).as_posix()}")
    print(f"check_links: {len(pages)} page(s), {len(dead)} dead link(s)")
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
