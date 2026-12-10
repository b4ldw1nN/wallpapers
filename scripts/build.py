#!/usr/bin/env python3
"""Generate WebP thumbnails and manifest.json (with Wallhaven tags) for the gallery."""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WALL_DIR = ROOT / "wallpapers"
THUMB_DIR = ROOT / "thumbs"
MANIFEST = ROOT / "manifest.json"
SECRETS_FILE = Path.home() / ".config/hypr/secrets.lua"
WH_CACHE_FILE = Path.home() / ".cache/wallhaven-meta.json"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
WH_RE = re.compile(r"^wallhaven[-_]([a-z0-9]+)(?:[^.]*)?$", re.IGNORECASE)


def load_api_key() -> str:
    env_key = os.environ.get("WALLHAVEN_API_KEY", "").strip()
    if env_key:
        return env_key
    if SECRETS_FILE.is_file():
        text = SECRETS_FILE.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'hl\.env\(\s*"WALL[^"]*"\s*,\s*"([^"]+)"\s*\)', text)
        if m:
            return m.group(1).strip()
    return ""


def fetch_wallhaven_tags(wh_id: str, api_key: str) -> dict | None:
    url = f"https://wallhaven.cc/api/v1/w/{wh_id}"
    if api_key:
        url += f"?apikey={api_key}"
    req = urllib.request.Request(url, headers={"User-Agent": "wallpapers-build/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8")).get("data")
                if not data:
                    return None
                return {
                    "purity": data.get("purity", "sfw"),
                    "category": data.get("category", "general"),
                    "tags": [t["name"] for t in data.get("tags", []) if "name" in t],
                    "colors": data.get("colors", []),
                }
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 5 * (attempt + 1)
                print(f"  rate-limited (429), sleeping {wait}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            if e.code == 404:
                return None
            return None
        except Exception:
            return None
    return None


def dominant_hex(img: Image.Image) -> str:
    tiny = img.convert("RGB").resize((16, 16), Image.Resampling.BILINEAR)
    pixels = list(tiny.get_flattened_data() if hasattr(tiny, "get_flattened_data") else tiny.getdata())
    r = sum(p[0] for p in pixels) // len(pixels)
    g = sum(p[1] for p in pixels) // len(pixels)
    b = sum(p[2] for p in pixels) // len(pixels)
    return f"#{r:02x}{g:02x}{b:02x}"


def aspect_tag(w: int, h: int) -> str:
    ratio = w / max(h, 1)
    if ratio < 0.9:
        return "portrait"
    if ratio >= 2.0:
        return "ultrawide"
    return "landscape"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build thumbnails and manifest.json")
    parser.add_argument("--no-fetch", action="store_true", help="Skip Wallhaven API tag lookups")
    args = parser.parse_args()

    if not WALL_DIR.exists():
        raise SystemExit(f"Missing {WALL_DIR}")

    existing_by_file: dict[str, dict] = {}
    if MANIFEST.is_file():
        try:
            for item in json.loads(MANIFEST.read_text(encoding="utf-8")).get("items", []):
                existing_by_file[item["file"]] = item
        except Exception:
            pass

    wh_cache: dict[str, dict] = {}
    if WH_CACHE_FILE.is_file():
        try:
            wh_cache = json.loads(WH_CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    api_key = load_api_key()
    fetched = 0
    items = []

    try:
        for path in sorted(WALL_DIR.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in EXTS:
                continue
            rel = path.relative_to(WALL_DIR)
            file_key = f"wallpapers/{rel.as_posix()}"
            category = rel.parts[0] if len(rel.parts) > 1 else "general"
            thumb_rel = rel.with_suffix(".webp")
            thumb_path = THUMB_DIR / thumb_rel
            thumb_path.parent.mkdir(parents=True, exist_ok=True)

            prev = existing_by_file.get(file_key, {})
            w = prev.get("width")
            h = prev.get("height")
            color = prev.get("color")

            if not (w and h and color and thumb_path.exists()):
                with Image.open(path) as img:
                    w, h = img.size
                    color = dominant_hex(img)
                    if not thumb_path.exists():
                        tw = 540
                        th = max(1, int(h * (tw / max(w, 1))))
                        thumb = img.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                        thumb.save(thumb_path, "WEBP", quality=80, method=4)

            tags = prev.get("tags")
            colors = prev.get("colors")
            if tags is None:
                m = WH_RE.match(path.stem)
                if m:
                    wh_id = m.group(1).lower()
                    cached = wh_cache.get(wh_id, {})
                    if "tags" in cached:
                        tags = cached["tags"]
                        colors = cached.get("colors", [])
                    elif not args.no_fetch:
                        meta = fetch_wallhaven_tags(wh_id, api_key)
                        if meta:
                            tags = meta["tags"]
                            colors = meta["colors"]
                            wh_cache[wh_id] = meta
                            fetched += 1
                            if fetched % 20 == 0:
                                print(f"  fetched tags for {fetched} wallpapers...")
                        time.sleep(1.4)

            items.append(
                {
                    "name": path.stem,
                    "category": category,
                    "file": file_key,
                    "thumb": f"thumbs/{thumb_rel.as_posix()}",
                    "width": w,
                    "height": h,
                    "aspect": aspect_tag(w, h),
                    "size": path.stat().st_size,
                    "color": color,
                    "tags": tags or [],
                    "colors": colors or [],
                }
            )
    finally:
        if fetched > 0:
            WH_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            WH_CACHE_FILE.write_text(json.dumps(wh_cache, indent=2), encoding="utf-8")

    MANIFEST.write_text(json.dumps({"count": len(items), "items": items}, indent=2), encoding="utf-8")
    print(f"Generated manifest.json with {len(items)} wallpapers (fetched {fetched} tag sets).")


if __name__ == "__main__":
    main()
