#!/usr/bin/env python3
"""Build the DIO Deals static site for Netlify."""
import json
import re
import shutil
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
FEED_URL = "https://dealbuffalo.com/api/deals"

# Keep the public deal feed appropriate and remove repeated copies.
BLOCKED = re.compile(
    r"\b(firearm|gun|ammunition|ammo|explosive|grenade|taser|pepper\s*spray|"
    r"switchblade|weapon|alcohol|beer|wine|liquor|vape|nicotine|tobacco|"
    r"cannabis|marijuana|\bthc\b|\bcbd\b|opioid|prescription|steroid|"
    r"casino|gambling|sports\s*betting|porn|sex\s*toy|adult\s*toy)\b",
    re.IGNORECASE,
)

def main():
    items = []
    for page in range(1, 11):
        url = f"{FEED_URL}?sort=hot&page={page}&per_page=100&status=active"
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "DIO-Deals/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        page_items = data.get("items", []) if isinstance(data, dict) else data
        if not isinstance(page_items, list):
            raise RuntimeError("Deal feed returned an unexpected format")
        items.extend(page_items)
        pages = int(data.get("pages", 1)) if isinstance(data, dict) else 1
        if page >= pages or not page_items:
            break
        time.sleep(0.25)

    if not items:
        raise RuntimeError("Deal feed returned no offers; refusing to publish an empty feed")

    safe_items = []
    seen = set()
    for deal in items:
        if not isinstance(deal, dict):
            continue
        searchable = " ".join(
            str(deal.get(key, "") or "")
            for key in ("title", "name", "description", "category", "store", "merchant", "tags")
        )
        if BLOCKED.search(searchable):
            continue
        title = re.sub(r"\s+", " ", str(deal.get("title") or deal.get("name") or "").strip()).casefold()
        store = re.sub(r"\s+", " ", str(deal.get("store") or deal.get("merchant") or "Online").strip()).casefold()
        if not title:
            continue
        key = (title, store)
        if key in seen:
            continue
        seen.add(key)
        safe_items.append(deal)

    if not safe_items:
        raise RuntimeError("No suitable offers remained after feed checks; refusing to publish an empty feed")

    OUT.mkdir(exist_ok=True)
    for name in ("index.html", "privacy.html", "disclosure.html", "admin.html",
                 "manifest.webmanifest", "icon.svg"):
        source = ROOT / name
        if not source.is_file():
            raise RuntimeError(f"Required site file is missing: {name}")
        shutil.copy2(source, OUT / name)

    payload = {
        "items": safe_items,
        "total": len(safe_items),
        "updated_at": int(time.time()),
    }
    (OUT / "deals.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (OUT / ".nojekyll").touch()
    print(f"Prepared {len(safe_items)} safe, unique active offers for Netlify.")

if __name__ == "__main__":
    main()
