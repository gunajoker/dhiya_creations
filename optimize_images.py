#!/usr/bin/env python3
"""Resize and compress saree photos for the Dhiya Creations website.

Each saree card on the site is 4:5 (portrait) and at most ~255 px wide, so
640 x 800 is sharp even on phones with 2x screens. This script centre-crops
every photo to 4:5, resizes it, fixes phone rotation, strips metadata, and
saves a small WebP (or JPEG) file.

Setup (once):   pip install Pillow pillow-heif     (pillow-heif is only for iPhone .heic photos)
Usage:
    python optimize_images.py                      # originals/ -> images/
    python optimize_images.py my_photos            # my_photos/ -> images/
    python optimize_images.py originals images --width 800 --quality 75
    python optimize_images.py --format jpg         # JPEG instead of WebP
Each photo is saved twice: images/<name> (card size) and images/large/<name>
(bigger copy shown when a customer taps the photo to zoom).
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow is not installed. Run:  pip install Pillow")

try:  # iPhone photos (.heic) need:  pip install pillow-heif
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

# Photos that were taken sideways and need turning. Key = output file name without
# extension, value = degrees COUNTER-clockwise (90, 180 or 270). Original files are never touched.
ROTATE = {
    "premium-silk-royal-purple": 90,
    "premium-silk-coral": 90,
    "premium-silk-peacock-blue": 90,
    "premium-silk-maroon-gold": 90,
    "premium-silk-crimson-grey": 270,
    "fancy-saree-lilac-floral": 270,
    "fancy-saree-green-rose": 270,
    "fancy-saree-blue-lotus": 270,
    "fancy-saree-turquoise-paisley": 270,
    "fancy-saree-blush-leaf": 270,
    "fancy-saree-olive-green": 270,
    "fancy-saree-blue-olive": 270,
    "fancy-saree-pink-rose": 90,
    "fancy-saree-floral-stripe": 90,
    "fancy-saree-lavender-leaf": 270,
    "fancy-saree-lilac-black": 270,
    "fancy-saree-grey-batik": 270,
    "fancy-saree-blue-batik": 270,
    "fancy-saree-mint-navy": 270,
}

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic"}
RATIO = (4, 5)  # width : height, same as the .pic box in index.html


def human(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024 or unit == "MB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def convert(src, dst, width, quality, fmt):
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)  # respect phone rotation
        turn = ROTATE.get(src.stem.lower().replace(" ", "-"), 0)
        if turn:
            im = im.rotate(turn, expand=True)
        if im.mode in ("RGBA", "LA", "P"):  # flatten transparency on white
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        # centre-crop to 4:5 (slightly above centre, where saree/face usually is), then resize
        # never upscale: cap the size to what the 4:5 crop of this photo can really give
        w0, h0 = im.size
        width = min(width, w0, h0 * RATIO[0] // RATIO[1])
        height = round(width * RATIO[1] / RATIO[0])
        im = ImageOps.fit(im, (width, height), Image.LANCZOS, centering=(0.5, 0.45))
        if fmt == "webp":
            im.save(dst, "WEBP", quality=quality, method=6)
        else:
            im.save(dst, "JPEG", quality=quality, optimize=True, progressive=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", nargs="?", default="originals", help="folder with original photos (default: originals)")
    p.add_argument("output", nargs="?", default="images", help="folder for optimized photos (default: images)")
    p.add_argument("--width", type=int, default=640, help="output width in px; height is width x 1.25 (default 640)")
    p.add_argument("--zoom-width", type=int, default=1200, help="width of the bigger copy used by the zoom viewer, saved in <output>/large/ (default 1200; 0 = skip)")
    p.add_argument("--quality", type=int, default=80, help="1-100, lower = smaller file (default 80)")
    p.add_argument("--format", choices=("webp", "jpg"), default="webp", help="output format (default webp)")
    a = p.parse_args()

    src_dir, out_dir = Path(a.input), Path(a.output)
    if not src_dir.is_dir():
        sys.exit(f"Folder '{src_dir}' not found. Create it and put your photos inside.")
    files = sorted(f for f in src_dir.iterdir() if f.suffix.lower() in EXTS)
    if not files:
        sys.exit(f"No photos found in '{src_dir}'.")
    if any(f.suffix.lower() == ".heic" for f in files) and "pillow_heif" not in sys.modules:
        sys.exit("Found .heic photos. Run:  pip install pillow-heif")
    out_dir.mkdir(parents=True, exist_ok=True)
    big_dir = out_dir / "large"
    if a.zoom_width:
        big_dir.mkdir(exist_ok=True)

    before = after = 0
    for f in files:
        dst = out_dir / (f.stem.lower().replace(" ", "-") + "." + a.format)
        big = big_dir / dst.name
        try:
            convert(f, dst, a.width, a.quality, a.format)
            if a.zoom_width:
                convert(f, big, a.zoom_width, a.quality, a.format)
        except Exception as e:  # keep going if one file is bad
            print(f"  skipped {f.name}: {e}")
            continue
        b, n = f.stat().st_size, dst.stat().st_size
        z = big.stat().st_size if a.zoom_width else 0
        before, after = before + b, after + n + z
        extra = f" + {human(z)} zoom" if z else ""
        print(f"  {f.name:<32} {human(b):>9} -> {human(n):>8}{extra}  {dst.name}")

    if before:
        print(f"\nDone. {human(before)} -> {human(after)} ({100 - after * 100 // before}% smaller). Output: {out_dir}/")


if __name__ == "__main__":
    main()
