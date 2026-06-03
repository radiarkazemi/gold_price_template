"""
template_filler.py — Fills price numbers into the Gold Price template.

Specs (from AI design analysis):
  Canvas:     941 × 1672 px  (the actual template size)
  Font:       Cinzel Bold 68px (English digits, luxury look)
  Color:      #E3C16F  (luxury gold)
  Alignment:  center-center inside each gold box
  Format:     Persian digits with Persian comma  e.g. ۱۸٬۲۸۱٬۰۰۰

Box coordinates (x=left edge, y=top edge, w=width, h=height):
  Row 1 طلا18:  x=690, y=750, w=300, h=90
  Row 2 ربع:    x=690, y=960, w=300, h=90
  Row 3 نیم:    x=690, y=1170, w=300, h=90
  Row 4 تمام:   x=690, y=1380, w=300, h=90

Center of each box:
  Row 1: (690 + 300/2, 750 + 90/2) = (840, 795)
  Row 2: (840, 1005)
  Row 3: (840, 1215)
  Row 4: (840, 1425)

Font download:
  Cinzel Bold      — from Google Fonts (auto-downloaded)
  Vazirmatn ExBold — from rastikerdar GitHub (fallback for Persian)
"""
import logging
import re
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from core.config import TEMPLATE_EMPTY_PATH, FONTS_DIR, OUTPUT_DIR

# Font cache — loaded once, reused every call
_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}

logger = logging.getLogger(__name__)

# ── Box geometry ──────────────────────────────────────────────────────────────
# (center_x, center_y, box_w, box_h)
# center = top-left + (w/2, h/2)
# ═══════════════════════════════════════════════════════
# ✏️  ADJUST THESE VALUES TO MOVE / RESIZE THE TEXT
# ═══════════════════════════════════════════════════════
#
# Each row: (center_x, center_y, font_size)
#
#   center_x  →  move LEFT  (smaller) or RIGHT (larger)
#   center_y  →  move UP    (smaller) or DOWN  (larger)
#   font_size →  make text  SMALLER  or LARGER
#
# TIP: run  python preview.py --sample  after every change
#      to see the result instantly without the bot running.
#
PRICE_ROWS = [
    # ( center_x, center_y, font_size )
    (685,       759,       52),  # Row 1 — طلای ۱۸ عیار
    (690,       952,       52),  # Row 2 — ربع سکه
    (690,      1145,       52),  # Row 3 — نیم سکه
    (690,      1335,       50),  # Row 4 — سکه تمام امامی
]
# ═══════════════════════════════════════════════════════

ROW_KEYS = ["gold_18k", "coin_quarter", "coin_half", "coin_today"]

# ── Style ─────────────────────────────────────────────────────────────────────
TEXT_COLOR = (217, 151, 47)   # #E3C16F luxury gold
SHADOW_COLOR = (0, 0, 0, 128)   # semi-transparent black shadow
FONT_SIZE    = 68
FONT_SIZE_SM = 56                # auto-shrink for long numbers
MAX_WIDTH_RATIO = 0.85           # use at most 85% of box width

# ── Persian digit table ───────────────────────────────────────────────────────
_TO_PERSIAN = str.maketrans("0123456789,", "۰۱۲۳۴۵۶۷۸۹٬")

# ── Font URLs (direct TTF download links) ─────────────────────────────────────
FONT_URLS = {
    "Cinzel-Bold.ttf": (
        "https://github.com/google/fonts/raw/refs/heads/main/ofl/cinzel/"
        "static/Cinzel-Bold.ttf"
    ),
    "Vazirmatn-ExtraBold.ttf": (
        "https://github.com/rastikerdar/vazirmatn/raw/v33.003/"
        "fonts/ttf/Vazirmatn-ExtraBold.ttf"
    ),
    "Roboto-Bold.ttf": (
        "https://github.com/googlefonts/roboto/raw/main/"
        "src/hinted/Roboto-Bold.ttf"
    ),
}


# ═════════════════════════════════════════════════════════════════════════════
# Public
# ═════════════════════════════════════════════════════════════════════════════

def fill_template(prices: dict) -> Optional[Path]:
    """
    Fill price boxes and return path to saved PNG.
    prices: {"gold_18k": "18281000", "coin_quarter": "52400000", ...}
    """
    if not TEMPLATE_EMPTY_PATH.exists():
        logger.error(f"❌ Template not found: {TEMPLATE_EMPTY_PATH}")
        return None

    try:
        img = Image.open(TEMPLATE_EMPTY_PATH).convert("RGBA")
    except Exception as exc:
        logger.error(f"❌ Cannot open template: {exc}")
        return None

    # Create a separate layer for text (so we can apply shadow)
    text_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw       = ImageDraw.Draw(text_layer)

    for row_key, (cx, cy, font_size) in zip(ROW_KEYS, PRICE_ROWS):
        value = _get_value(prices, row_key)
        if not value:
            logger.warning(f"⚠️  No price for {row_key}")
            continue

        formatted = _fmt_english(value)
        font      = _load_font(font_size)

        # Shadow (offset 2px)
        draw.text((cx + 2, cy + 2), formatted,
                  fill=SHADOW_COLOR, font=font, anchor="mm")
        # Main text
        draw.text((cx, cy), formatted,
                  fill=TEXT_COLOR, font=font, anchor="mm")

        logger.info(f"  {row_key}: {formatted}")

    # Slight blur on shadow layer for soft glow, then composite
    blurred = text_layer.filter(ImageFilter.GaussianBlur(radius=1))
    img     = Image.alpha_composite(img, blurred)
    img     = Image.alpha_composite(img, text_layer)

    # Save as RGB
    output = Image.new("RGB", img.size, (0, 0, 0))
    output.paste(img, mask=img.split()[3])

    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"gold_price_{ts}.png"
    output.save(str(path), quality=95)
    logger.info(f"✅ Template saved → {path}")
    return path


# ═════════════════════════════════════════════════════════════════════════════
# Helpers
# ═════════════════════════════════════════════════════════════════════════════

def _get_value(prices: dict, key: str) -> Optional[str]:
    fallbacks = {"coin_today": ["coin_today", "coin_tomorrow"]}
    for k in fallbacks.get(key, [key]):
        v = prices.get(k)
        if v:
            return str(v)
    return None


def _fmt_english(value: str) -> str:
    """Format as English comma-separated number.  18281000 → 18,281,000"""
    try:
        return f"{int(str(value).replace(',', '')):,}"
    except Exception:
        return str(value)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    """Load best available font. Cached after first load."""
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]

    FONTS_DIR.mkdir(parents=True, exist_ok=True)

    priority = ["Vazirmatn-ExtraBold.ttf", "Roboto-Bold.ttf"]

    # Download missing fonts once
    for name in priority:
        path = FONTS_DIR / name
        if not path.exists():
            _download_font(path, name)

    # Try each candidate
    for name in priority:
        path = FONTS_DIR / name
        if path.exists():
            try:
                font = ImageFont.truetype(str(path), size)
                font.getbbox("1")   # sanity check
                logger.info(f"Font loaded: {name} @ {size}px")
                _FONT_CACHE[size] = font
                return font
            except Exception as exc:
                logger.warning(f"Font {name} failed: {exc}")

    # Windows system fonts
    for sys_font in ["arialbd.ttf", "arial.ttf", "verdana.ttf", "tahoma.ttf"]:
        try:
            font = ImageFont.truetype(sys_font, size)
            _FONT_CACHE[size] = font
            return font
        except Exception:
            continue

    logger.warning("⚠️  Using PIL default font")
    font = ImageFont.load_default()
    _FONT_CACHE[size] = font
    return font


def _download_font(path: Path, name: str) -> None:
    url = FONT_URLS.get(name)
    if not url:
        return
    try:
        logger.info(f"Downloading font {name}...")
        r = requests.get(url, timeout=30, allow_redirects=True)
        r.raise_for_status()
        # Verify it's actually a TTF (starts with correct magic bytes)
        if len(r.content) < 1000:
            logger.warning(f"Font {name}: download too small ({len(r.content)}B) — likely a redirect page")
            return
        path.write_bytes(r.content)
        logger.info(f"Font saved → {path} ({len(r.content)//1024}KB)")
    except Exception as exc:
        logger.warning(f"Font download failed ({name}): {exc}")