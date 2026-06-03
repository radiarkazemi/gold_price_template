"""
preview.py — Test the template filler without running the full bot.

Usage:
    # Use real prices from MongoDB:
    python preview.py

    # Use sample prices (no MongoDB needed):
    python preview.py --sample
"""
import sys
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)

from dotenv import load_dotenv
load_dotenv()

from template_filler import fill_template

SAMPLE_PRICES = {
    "gold_18k":     "18281000",
    "coin_quarter": "52400000",
    "coin_half":    "92500000",
    "coin_today":   "182700000",
}


def main():
    use_sample = "--sample" in sys.argv

    if use_sample:
        print("Using sample prices (--sample)\n")
        prices = SAMPLE_PRICES
    else:
        print("Loading prices from MongoDB...\n")
        from core.mongo import MongoDB
        db = MongoDB()
        if not db.connect():
            print("❌ MongoDB not available. Use --sample flag instead:")
            print("   python preview.py --sample")
            sys.exit(1)
        prices = db.get_latest_precious_metals()
        db.disconnect()

        if not prices:
            print("⚠️  MongoDB has no prices yet. Use --sample flag instead:")
            print("   python preview.py --sample")
            sys.exit(1)

        print(f"Loaded {len(prices)} prices from MongoDB")
        for k, v in prices.items():
            print(f"  {k}: {v}")
        print()

    print("Generating template...")
    path = fill_template(prices)

    if path:
        print(f"\n✅ Done: {path}")
        # Auto-open on Windows
        try:
            import os
            if sys.platform == "win32":
                os.startfile(str(path))
        except Exception:
            pass
    else:
        print("\n❌ Failed — check logs above")
        sys.exit(1)


if __name__ == "__main__":
    main()
