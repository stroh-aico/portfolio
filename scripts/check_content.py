"""Validate the approved content and supply data to Astro's collection loader."""

import html
import json
import re
import sys
from pathlib import Path

FIELDS = ("title", "problem", "role", "tools", "result")
NUMBERS = re.compile(
    r"\d+(?:[.,]\d+)*|\b(?:(?<!best )one|two|three|four|five|six|seven|eight|nine|ten|a week)\b",
    re.I,
)
ASSET = re.compile(r"(?:[a-z0-9-]+/)*[a-z0-9-]+\.(?:jpg|mp4)")


def fields(text):
    parts = re.split(r"(?m)^([a-z_]+): *", text)
    return dict(zip(parts[1::2], map(str.strip, parts[2::2])))


def records(text, key):
    text = re.sub(r"(?m)^  ", "", text)
    return [fields(f"{key}: {row}") for row in text.split(f"- {key}: ")[1:]]


def load(root):
    source = (root / "content/approved-content.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^#{2,3} ([a-z0-9-]+)\s*$", source)
    approved = dict(zip(parts[1::2], map(fields, parts[2::2])))
    projects = {
        path.stem: fields(path.read_text(encoding="utf-8").split("---", 2)[1])
        for path in (root / "src/content/projects").glob("*.md")
    }
    software = "quant-ml-bot"
    if software in approved:
        projects[software] = approved[software]
    order = list(approved)
    images = root / "public/images"
    entries = []
    for slug, data in projects.items():
        if data.get("approved") not in {"true", "yes"}:
            continue
        original = approved.get(slug, {})
        if not data.get("summary") or original.get("approved") != "yes" or any(
            data.get(key) != original.get(key) for key in (*FIELDS, "summary", "media", "evidence")
        ):
            raise ValueError(f"{slug}: differs from approved-content.md")
        reported = data.get("self_reported") == "true"
        evidence = records(data["evidence"], "number")
        cited = " ".join(row["number"] for row in evidence if row.get("source"))
        numbers = set(NUMBERS.findall(data["result"].lower()))
        if not reported and numbers.difference(NUMBERS.findall(cited.lower())):
            raise ValueError(
                f"{slug}: Result numbers need named evidence or self-reported marking"
            )
        media = records(data["media"], "file")
        if slug != software and not media:
            raise ValueError(f"{slug}: published project needs approved media")
        for item in media:
            if not item.get("alt"):
                raise ValueError(f"{slug}: media needs alt text")
            file = item["file"]
            paths = [file, item.get("poster", "")] if file.endswith(".mp4") else [file]
            if not all(ASSET.fullmatch(p) and (images / p).is_file() for p in paths):
                raise ValueError(f"{slug}: missing or invalid media asset or poster")
        entry = dict(data, id=slug, order=order.index(slug), approved=True)
        if slug != software:
            photos = [item for item in media if item["file"].endswith(".jpg")]
            file = data.get("card_photo")
            photo = next((item for item in photos if item["file"] == file), None) if file else next(iter(photos), None)
            if photo is None:
                raise ValueError(f"{slug}: card needs an approved photo")
            entry["cardPhoto"] = photo
        entries.append(
            dict(entry, media=media, evidence=evidence, self_reported=reported)
        )
    return entries


def check_pages(dist, entries):
    for entry in entries:
        slug = entry["id"]
        path = f"projects/{slug}/index.html"
        rendered = html.unescape((dist / path).read_text(encoding="utf-8"))
        if any(f">{entry[field]}<" not in rendered for field in FIELDS):
            raise ValueError(f"{slug}: rendered text differs from approved-content.md")
        label = r"<small(?: data-astro-cid-[a-z0-9]+)?>self-reported</small>"
        if entry["self_reported"] and not re.search(label, rendered):
            message = "rendered Result needs the visible self-reported label"
            raise ValueError(f"{slug}: {message}")


if __name__ == "__main__":
    root, *output = map(Path, sys.argv[1:] or [Path(__file__).resolve().parents[1]])
    try:
        entries = load(root)
        if output:
            output[0].write_text(json.dumps(entries), encoding="utf-8")
        elif (root / "dist").is_dir():
            check_pages(root / "dist", entries)
    except (OSError, ValueError, KeyError, IndexError) as error:
        sys.exit(f"check_content: {error}")
