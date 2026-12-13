"""Fetch the official UN SDG icons and write the small copies the site shows.

Source: the United Nations' web icons (2019 set), English from the goals page of un.org/sustainabledevelopment and
Spanish from its Spanish communications materials. The icons are the United Nations' and are not covered by this
repository's CC BY 4.0 licence. The site uses them for information only, as the UN guidelines allow without
permission, whole and unaltered (no cropping, recolouring or shape other than the square), and links the guidelines on
every page that shows them:
https://www.un.org/sustainabledevelopment/wp-content/uploads/2019/01/SDG_Guidelines_AUG_2019_Final.pdf

The script checks each icon's background against the goal colours in site/src/assets/common.js and refuses to write
an icon whose colour differs, then writes site/src/assets/sdg_<lang>_<NN>.webp at 160 px, lossless (exact colours).

    python site/build/sdg_icons.py
"""
from __future__ import annotations

import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

SITE = Path(__file__).resolve().parents[1]
OUT = SITE / "src" / "assets"
SIZE = 160
GOALS = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "13", "15", "16", "17"]  # no index for 12, 14
EN = "https://www.un.org/sustainabledevelopment/wp-content/uploads/2019/08/E-Goal-{g}.png"
ES_ZIP = "https://www.un.org/sustainabledevelopment/es/wp-content/uploads/sites/3/2019/10/S-SDG-Icons-2019-WEB.zip"
UA = {"User-Agent": "Mozilla/5.0 (NTL4SDG site build)"}


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def palette() -> dict[str, tuple[int, int, int]]:
    js = (OUT / "common.js").read_text(encoding="utf-8")
    hexes = dict(re.findall(r"'(\d\d)': \{ n: \d+, color: '#([0-9A-Fa-f]{6})'", js))
    return {g: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for g, h in hexes.items()}


def main() -> None:
    pal, bad = palette(), []
    zes = zipfile.ZipFile(io.BytesIO(get(ES_ZIP)))
    es = {re.search(r"Goal-(\d\d)\.png$", n).group(1): n for n in zes.namelist() if re.search(r"/S-WEB-Goal-\d\d\.png$", n)}
    for lang in ("en", "es"):
        for g in GOALS:
            raw = get(EN.format(g=g)) if lang == "en" else zes.read(es[g])
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            corner = im.getpixel((im.width - 6, im.height - 6))
            if max(abs(a - b) for a, b in zip(corner, pal[g])) > 3:
                bad.append(f"{lang} {g}: background {corner}, palette {pal[g]}")
                continue
            im.resize((SIZE, SIZE), Image.LANCZOS).save(OUT / f"sdg_{lang}_{g}.webp", "WEBP", lossless=True, method=6)
    if bad:
        sys.exit("icon colours differ from the goal palette:\n" + "\n".join(bad))
    print(f"wrote {2 * len(GOALS)} icons to {OUT.relative_to(SITE.parent)}")


if __name__ == "__main__":
    main()
