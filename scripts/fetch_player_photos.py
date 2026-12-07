"""Fetch freely licensed player portraits from Wikimedia Commons for the website.

Only a player whose Wikipedia page describes a cricketer and whose name matches is
used, and only a Commons file under a CC BY, CC BY-SA, CC0 or public-domain licence.
Everyone else is left out and the site shows an initials avatar instead.

    uv run python scripts/fetch_player_photos.py --out ../auction-war-room-pages

Writes <out>/players/<slug>.<ext> (240px thumbnails) and <out>/photos.json with the
credit line for each file. Re-running skips players already fetched or already missed.
"""

import argparse
import csv
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2023, 2024, 2025, 2026)
WIKI = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
AGENT = "auction-war-room-site/1.0 (open-source IPL auction project)"
OK_LICENCE = re.compile(r"^(CC[ -]BY(?![- ]N[CD])|CC0|Public domain|PD)", re.IGNORECASE)
PAUSE = 1.0  # Wikimedia asks automated clients to go one request at a time, politely
DOWNLOAD_PAUSE = 1.5  # upload.wikimedia.org throttles harder than the API


def get(url: str, params: dict | None = None) -> bytes:
    """GET with the polite back-off Wikimedia asks for when it answers 429."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == 5:
                raise
            wait = int(exc.headers.get("Retry-After", 0) or 0) or 5 * 2**attempt
            print(f"  rate limited, waiting {wait}s", file=sys.stderr)
            time.sleep(wait)


def api(url: str, **params) -> dict:
    time.sleep(PAUSE)
    return json.loads(get(url, {"format": "json", **params}))


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z ]", "", re.sub(r"\(.*?\)", "", text.lower())).strip()


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(name)).strip("-")


def names() -> list[str]:
    seen = {}
    for year in YEARS:
        with (ROOT / "data" / str(year) / "sales.csv").open(
            encoding="utf-8", newline=""
        ) as fh:
            for row in csv.DictReader(fh):
                if row["status"] == "SOLD":
                    seen[row["player_name"]] = None
    return sorted(seen)


def same_person(name: str, title: str) -> bool:
    a, b = norm(name).split(), norm(title).split()
    if not a or not b:
        return False
    return a == b or (a[-1] == b[-1] and a[0][0] == b[0][0])


def lookup(names: list[str]) -> dict[str, str]:
    """Page-image file for each name whose Wikipedia page is that cricketer.

    Names are resolved 50 to a request. A name that lands on a disambiguation page or
    another person is retried once as "<name> (cricketer)".
    """
    found: dict[str, str] = {}
    pending = list(names)
    for suffix in ("", " (cricketer)"):
        titles = {n: f"{n}{suffix}" for n in pending}
        for i in range(0, len(pending), 50):
            chunk = pending[i : i + 50]
            data = api(
                WIKI,
                action="query",
                titles="|".join(titles[n] for n in chunk),
                redirects=1,
                prop="pageimages|description",
                piprop="name",
            ).get("query", {})
            # Map each asked-for title to the page it finally resolved to.
            hop = {
                t["from"]: t["to"]
                for key in ("normalized", "redirects")
                for t in data.get(key, [])
            }
            by_title = {pg["title"]: pg for pg in data.get("pages", {}).values()}
            for n in chunk:
                title = titles[n]
                for _ in range(3):
                    title = hop.get(title, title)
                page = by_title.get(title)
                if (
                    page
                    and "cricketer" in page.get("description", "").lower()
                    and same_person(n, page["title"])
                    and page.get("pageimage")
                ):
                    found[n] = page["pageimage"]
        pending = [n for n in pending if n not in found]
    return found


def commons_info(files: list[str]) -> dict[str, dict]:
    """Licence, credit and a 240px thumbnail for each file that lives on Commons."""
    out = {}
    for i in range(0, len(files), 40):
        chunk = files[i : i + 40]
        data = api(
            COMMONS,
            action="query",
            titles="|".join(f"File:{f}" for f in chunk),
            prop="imageinfo",
            iiprop="url|extmetadata|mime",
            iiurlwidth=240,
        )
        for page in data.get("query", {}).get("pages", {}).values():
            info = (page.get("imageinfo") or [None])[0]
            if not info or not info.get("mime", "").startswith("image/"):
                continue
            meta = info["extmetadata"]
            licence = meta.get("LicenseShortName", {}).get("value", "")
            if not OK_LICENCE.match(licence):
                continue
            artist = re.sub(
                r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")
            ).strip()
            half = len(artist) // 2
            if artist and len(artist) % 2 == 0 and artist[:half] == artist[half:]:
                artist = artist[:half]  # some credit fields repeat their text
            out[page["title"].removeprefix("File:").replace(" ", "_")] = {
                "thumb": info["thumburl"],
                "page": info["descriptionurl"],
                "licence": licence,
                "artist": html.unescape(artist) or "Unknown author",
            }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="the website folder")
    args = parser.parse_args(argv)
    folder = args.out / "players"
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out / "photos.json"

    def save() -> None:
        manifest["photos"] = dict(sorted(manifest["photos"].items()))
        manifest["missed"] = sorted(set(manifest["missed"]))
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"photos": {}, "missed": []}
    )

    todo = [
        n
        for n in names()
        if n not in manifest["photos"] and n not in manifest["missed"]
    ]
    print(f"{len(todo)} players to look up", file=sys.stderr)
    wanted = lookup(todo)
    manifest["missed"] += [n for n in todo if n not in wanted]
    save()
    info = commons_info(sorted(set(wanted.values())))
    for name, file in wanted.items():
        found = info.get(file)
        if not found:
            manifest["missed"].append(name)
            continue
        ext = Path(urllib.parse.urlparse(found["thumb"]).path).suffix.lower() or ".jpg"
        target = folder / f"{slug(name)}{ext}"
        time.sleep(DOWNLOAD_PAUSE)
        try:
            target.write_bytes(get(found["thumb"]))
        except OSError as exc:  # network or HTTP error: leave it for the next run
            print(f"  could not download {name}: {exc}", file=sys.stderr)
            continue
        manifest["photos"][name] = {
            "file": f"players/{target.name}",
            "artist": found["artist"],
            "licence": found["licence"],
            "page": found["page"],
        }
        save()

    save()
    print(
        f"{len(manifest['photos'])} photos, {len(manifest['missed'])} without",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
