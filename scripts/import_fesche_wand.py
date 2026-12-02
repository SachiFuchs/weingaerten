"""Import all 59 Fesche Wand Farbmuster colors into homes/original/catalog.

Downloads each Farbmuster card image from feschewand.de, crops the pure painted
surface (without border or text label, matching the user's reference), computes
the representative hex color from the painted patch, and writes:
- homes/original/catalog/photos/fesche-wand-<slug>.jpg  (512x512 painted swatch)
- homes/original/catalog/materials/fesche-wand-<slug>.json
"""

from __future__ import annotations

import io
import json
import re
import ssl
import unicodedata
import urllib.request
from pathlib import Path

from PIL import Image

SSL_CTX = ssl._create_unverified_context()

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "homes" / "original" / "catalog"
MATERIALS_DIR = CATALOG / "materials"
PHOTOS_DIR = CATALOG / "photos"

PRODUCT_JSON_URL = (
    "https://feschewand.de/collections/wandfarben/products/farbkarte-farb-muster.json"
)
PRODUCT_PAGE_URL = (
    "https://feschewand.de/collections/wandfarben/products/farbkarte-farb-muster"
)


def slugify(text: str) -> str:
    # Take the part before parentheses for clean IDs, e.g. "helle Muschel (beige-weiß)" -> "helle-muschel"
    base = text.split("(")[0].strip().lower()
    replacements = {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
    }
    for src, dst in replacements.items():
        base = base.replace(src, dst)
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return base


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_image(url: str) -> Image.Image:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as resp:
        return Image.open(io.BytesIO(resp.read())).convert("RGB")


def crop_painted_patch(img: Image.Image) -> tuple[Image.Image, str]:
    """Crop a clean square from the upper-middle painted area of a Fesche Wand card.

    Fesche Wand Farbmuster cards are centered on a light background with the
    painted area occupying the upper ~65% of the card and the label below.
    Cropping [38%..62%] horizontally and [24%..48%] vertically stays well inside
    the pure hand-painted surface without any border or text.
    """
    w, h = img.size
    left = int(w * 0.39)
    right = int(w * 0.61)
    top = int(h * 0.34)
    bottom = int(h * 0.56)
    patch = img.crop((left, top, right, bottom))

    # Compute average RGB color of the cropped painted surface
    small = patch.resize((32, 32), Image.Resampling.BILINEAR)
    pixels = list(small.get_flattened_data())
    r = round(sum(p[0] for p in pixels) / len(pixels))
    g = round(sum(p[1] for p in pixels) / len(pixels))
    b = round(sum(p[2] for p in pixels) / len(pixels))
    hex_color = f"#{r:02X}{g:02X}{b:02X}"

    swatch = patch.resize((512, 512), Image.Resampling.LANCZOS)
    return swatch, hex_color


def main() -> None:
    MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    data = fetch_json(PRODUCT_JSON_URL)
    product = data["product"]
    images_by_id = {img["id"]: img["src"] for img in product.get("images", [])}
    variants = product.get("variants", [])

    print(f"Found {len(variants)} variants on feschewand.de")

    created = 0
    for variant in variants:
        title = variant["title"].strip()
        vid = variant["id"]
        sku = (variant.get("sku") or "").strip()
        image_id = variant.get("image_id")
        img_url = images_by_id.get(image_id)
        if not img_url:
            print(f"  SKIP {title}: no image_id")
            continue

        slug = slugify(title)
        mat_id = f"fesche-wand-{slug}"
        photo_name = f"{mat_id}.jpg"
        photo_path = PHOTOS_DIR / mat_id / photo_name
        photo_path.parent.mkdir(parents=True, exist_ok=True)
        mat_path = MATERIALS_DIR / f"{mat_id}.json"

        img = fetch_image(img_url)
        swatch, hex_color = crop_painted_patch(img)
        swatch.save(photo_path, format="JPEG", quality=92)

        mat_data = {
            "id": mat_id,
            "name": f"Fesche Wand – {title}",
            "category": "Farbe",
            "description": f"Mineralische Wandfarbe von Fesche Wand im Farbton {title}",
            "conductivity": None,
            "values_source": "Farbcode und Muster aus Original-Farbmusterkarte von feschewand.de",
            "photos": [photo_name],
            "appearance": {
                "color": hex_color,
                "roughness": 0.85,
                "hatch": "none",
                "texture": {
                    "photo": photo_name,
                    "width": 0.5,
                    "height": 0.5,
                },
            },
            "product": {
                "manufacturer": "company:fesche-farbe",
                "model": title,
                "article_no": sku,
                "url": f"{PRODUCT_PAGE_URL}?variant={vid}",
            },
        }
        if not sku:
            mat_data["product"].pop("article_no", None)

        mat_path.write_text(
            json.dumps(mat_data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        created += 1
        print(f"  [{created:02d}/{len(variants)}] {mat_id} -> {hex_color}")

    print(f"Done: {created} materials imported.")


if __name__ == "__main__":
    main()
