"""
currency_filler.py — Fills انس, دلار, یورو, درهم into the currency template.

Template: currency_template_empty.png (941×1672)

Box positions (measured from pixel analysis):
  Row 1 انس:    cx=649, cy=755,  w=498, h=124
  Row 2 دلار:   cx=655, cy=942,  w=510, h=124
  Row 3 یورو:   cx=654, cy=1130, w=509, h=123
  Row 4 درهم:   cx=643, cy=1318, w=487, h=122
"""
import logging
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from core.config import FONTS_DIR, OUTPUT_DIR, FONT_URLS

logger = logging.getLogger(__name__)

CURRENCY_TEMPLATE = Path(__file__).parent / "data" / "templates" / "backgrounds" / "currency_template_empty.png"

# ── Box geometry (center_x, center_y, font_size) ──────────────────────────────
# ✏️  ADJUST THESE VALUES TO MOVE / RESIZE THE TEXT
# center_x → LEFT (smaller) or RIGHT (larger)
# center_y → UP   (smaller) or DOWN  (larger)
# font_size → SMALLER or LARGER
CURRENCY_ROWS = [
    # ( center_x, center_y, font_size )
    (670,       755,       63),   # Row 1 — انس جهانی
    (680,       940,       58),   # Row 2 — دلار
    (680,      1130,       58),   # Row 3 — یورو
    (680,      1318,       63),   # Row 4 — درهم
]

ROW_KEYS = ["ounce", "dollar", "euro", "dirham"]

TEXT_COLOR   = (217, 151, 47)    # #D9972F luxury gold
SHADOW_COLOR = (0, 0, 0, 128)


def fill_currency_template(prices: dict) -> Optional[Path]:
    """
    Fill the currency template with انس, دلار, یورو, درهم prices.

    Args:
        prices: {"ounce": "4327.76", "dollar": "174900",
                 "euro": "202000",   "dirham": "47470"}

    Returns: Path to saved PNG or None on failure.
    """
    if not CURRENCY_TEMPLATE.exists():
        logger.error(f"❌ Currency template not found: {CURRENCY_TEMPLATE}")
        return None

    try:
        img = Image.open(CURRENCY_TEMPLATE).convert("RGBA")
    except Exception as exc:
        logger.error(f"❌ Cannot open currency template: {exc}")
        return None

    text_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw       = ImageDraw.Draw(text_layer)

    for row_key, (cx, cy, font_size) in zip(ROW_KEYS, CURRENCY_ROWS):
        value = prices.get(row_key)
        if not value:
            logger.warning(f"⚠️  No value for {row_key}")
            continue

        formatted = _fmt(row_key, value)
        font      = _load_font(font_size)

        # Shadow
        draw.text((cx + 2, cy + 2), formatted,
                  fill=SHADOW_COLOR, font=font, anchor="mm")
        # Text
        draw.text((cx, cy), formatted,
                  fill=TEXT_COLOR, font=font, anchor="mm")

        logger.info(f"  {row_key}: {formatted}")

    blurred = text_layer.filter(ImageFilter.GaussianBlur(radius=1))
    img     = Image.alpha_composite(img, blurred)
    img     = Image.alpha_composite(img, text_layer)

    output = Image.new("RGB", img.size, (0, 0, 0))
    output.paste(img, mask=img.split()[3])

    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"currency_{ts}.png"
    output.save(str(path), quality=95)
    logger.info(f"✅ Currency template saved → {path}")
    return path


def _fmt(key: str, value: str) -> str:
    """Format value based on price type."""
    try:
        n = float(str(value).replace(",", ""))
        if key == "ounce":
            # Gold ounce — rounded to nearest integer e.g. 4,328
            return f"{round(n):,}"
        else:
            # Currencies — integer with commas e.g. 174,900
            return f"{int(n):,}"
    except Exception:
        return str(value)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    priority = ["Cinzel-Bold.ttf", "Vazirmatn-ExtraBold.ttf", "Roboto-Bold.ttf"]
    for name in priority:
        path = FONTS_DIR / name
        if not path.exists():
            _download_font(path, name)
    for name in priority:
        path = FONTS_DIR / name
        if path.exists():
            try:
                font = ImageFont.truetype(str(path), size)
                font.getbbox("1")
                return font
            except Exception:
                continue
    for sys_font in ["arialbd.ttf", "arial.ttf", "verdana.ttf"]:
        try:
            return ImageFont.truetype(sys_font, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _download_font(path: Path, name: str) -> None:
    url = FONT_URLS.get(name)
    if not url:
        return
    try:
        r = requests.get(url, timeout=30, allow_redirects=True)
        r.raise_for_status()
        if len(r.content) < 1000:
            return
        path.write_bytes(r.content)
        logger.info(f"Font saved → {path}")
    except Exception as exc:
        logger.warning(f"Font download failed ({name}): {exc}")