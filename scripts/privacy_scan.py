"""Report privacy violations without modifying the published files."""

import mimetypes
import re
import subprocess
import sys
from html import unescape
from pathlib import Path
from urllib.parse import unquote

EMAILS = {"camdenstroh12@gmail.com", "cstroh01@villanova.edu"}
PATTERNS = {
    "unapproved email": r"[\w.!#$%&'*+/=?^\x60{|}~-]+@[\w-]+(?:\.[\w-]+)+",
    "phone number": r"(?<!\w)(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-]?)\d{3}[ .-]?\d{4}(?!\w)",
    "street address": r"\b\d{1,6}\s+(?:[\w.'-]+\s+){1,5}(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way|place|pl|terrace|ter|circle|cir)\b",
    "form": r"<form(?=[\s/>])",
}
SVG_METADATA = r"<!--|<\?(?!xml\s)|<!DOCTYPE|<(?:[\w.-]+:)?metadata(?=[\s/>])"
JPEG_MARKER = re.compile(rb"\xff+([^\xff\x00\xd0-\xd7])")


def clean_jpeg(data):
    if not data.startswith(b"\xff\xd8"):
        return False
    offset = 2
    while marker := JPEG_MARKER.search(data, offset):
        code = marker.group(1)[0]
        if code == 0xD9:
            return marker.end() == len(data)
        size = int.from_bytes(data[marker.end() : marker.end() + 2], "big")
        offset = marker.end() + size
        if size < 2 or offset > len(data):
            return False
        if code == 0xE0:  # Allow the fixed JFIF header without a thumbnail.
            header = data[marker.end() + 2 : offset]
            if size != 16 or not (
                header.startswith(b"JFIF\0") and header.endswith(b"\0\0")
            ):
                return False
        elif 0xE1 <= code <= 0xEF or code == 0xFE:
            return False
    return False


def violations(path):
    extension = path.suffix.lower()
    if extension in {".jpg", ".jpeg"}:
        if not clean_jpeg(path.read_bytes()):
            yield "image metadata or invalid JPEG"
        return
    if extension == ".pdf":
        try:
            content = subprocess.check_output(
                ["pdftotext", "-enc", "UTF-8", str(path), "-"],
                stderr=subprocess.DEVNULL,
            ).decode()
        except (OSError, subprocess.CalledProcessError, UnicodeError):
            content = ""
        if not any(char.isalnum() for char in content):
            yield "PDF text unavailable (requires pdftotext and a text-based PDF)"
            return
    elif extension in {".html", ".htm", ".svg", ".css", ".js", ".json", ".txt", ".xml"}:
        content = path.read_text(encoding="utf-8")
        if extension == ".svg" and re.search(SVG_METADATA, content, re.I):
            yield "image metadata"
    else:
        if (mimetypes.guess_type(path.name)[0] or "").startswith("image/"):
            yield "image metadata cannot be checked for this format"
        return
    content = unquote(unescape(content))
    for reason, pattern in PATTERNS.items():
        matches = re.findall(pattern, content, re.I)
        if reason == "unapproved email":
            matches = [email for email in matches if email.lower() not in EMAILS]
        if matches:
            yield reason


def main(roots):
    failed = False
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                try:
                    for reason in violations(path):
                        print(f"{path}: {reason}", file=sys.stderr)
                        failed = True
                except (OSError, UnicodeError):
                    print(f"{path}: cannot read file", file=sys.stderr)
                    failed = True
    return int(failed)


if __name__ == "__main__":
    roots = list(map(Path, sys.argv[1:]))
    if not roots or not all(root.is_dir() for root in roots):
        sys.exit(
            "usage: privacy_scan.py DIRECTORY [DIRECTORY ...] (directories must exist)"
        )
    sys.exit(main(roots))
