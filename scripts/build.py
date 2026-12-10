#!/usr/bin/env python3
"""Generate WebP thumbnails and manifest.json for the wallpapers GitHub Pages gallery."""

import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WALL_DIR = ROOT / "wallpapers"
THUMB_DIR = ROOT / "thumbs"
MANIFEST = ROOT / "manifest.json"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def dominant_hex(img: Image.Image) -> str:
    tiny = img.convert("RGB").resize((16, 16), Image.Resampling.BILINEAR)
    pixels = list(tiny.getdata())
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
    items = []
    if not WALL_DIR.exists():
        raise SystemExit(f"Missing {WALL_DIR}")

    for path in sorted(WALL_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in EXTS:
            continue
        rel = path.relative_to(WALL_DIR)
        category = rel.parts[0] if len(rel.parts) > 1 else "general"
        thumb_rel = rel.with_suffix(".webp")
        thumb_path = THUMB_DIR / thumb_rel
        thumb_path.parent.mkdir(parents=True, exist_ok=True)

        with Image.open(path) as img:
            w, h = img.size
            color = dominant_hex(img)
            if not thumb_path.exists():
                tw = 540
                th = max(1, int(h * (tw / max(w, 1))))
                thumb = img.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                thumb.save(thumb_path, "WEBP", quality=80, method=4)

        items.append(
            {
                "name": path.stem,
                "category": category,
                "file": f"wallpapers/{rel.as_posix()}",
                "thumb": f"thumbs/{thumb_rel.as_posix()}",
                "width": w,
                "height": h,
                "aspect": aspect_tag(w, h),
                "size": path.stat().st_size,
                "color": color,
            }
        )

    MANIFEST.write_text(json.dumps({"count": len(items), "items": items}, indent=2), encoding="utf-8")
    print(f"Generated manifest.json with {len(items)} wallpapers.")


if __name__ == "__main__":
    main()
