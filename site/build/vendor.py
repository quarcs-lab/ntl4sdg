"""Fetch the libraries and web fonts the site uses, so that the site serves them itself.

    python site/build/vendor.py

A phone on a slow network then connects to one server instead of five (cdnjs, jsdelivr, fonts.googleapis.com,
fonts.gstatic.com and the site), and the site works when one of those is slow or blocked.

Libraries, at the versions the pages used, each checked against the integrity hash the pages carried:
  d3 7.9.0 (ISC), topojson-client 3.1.0 (ISC), KaTeX 0.19.1 (MIT: its stylesheet, script, auto-render and the
  woff2 fonts its stylesheet names; browsers that read woff2 never ask for the woff or ttf copies)
into site/src/assets/vendor/, with their licences.

Fonts (SIL Open Font License 1.1): the Google Fonts stylesheets the pages linked, fetched as a current Chrome receives
them (woff2, split by unicode-range), with every face, subset and unicode-range kept, so the browser picks and
downloads exactly the files it did before. Into site/src/assets/fonts/: fonts.css (Libre Caslon Text, Inter,
JetBrains Mono; every page) and fonts-oswald.css (Oswald; the story page only, as before), the woff2 files and the
licences. The outputs are committed; the Pages build only copies them. Run this again only to change a version.
Standard library only.
"""
from __future__ import annotations

import base64
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
ASSETS = SITE / "src" / "assets"
VENDOR, FONTS = ASSETS / "vendor", ASSETS / "fonts"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# (file under vendor/, URL, the sha384 integrity the pages used)
LIBS = [
    ("d3.min.js", "https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js",
     "sha384-CjloA8y00+1SDAUkjs099PVfnY2KmDC2BZnws9kh8D/lX1s46w6EPhpXdqMfjK6i"),
    ("topojson-client.min.js", "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/dist/topojson-client.min.js",
     "sha384-Ukv1p/xTma6P4/2bY5KzWBw+ydSpXmhCMtyciIQVDJ1RmOxtCYNMF1uXT9T63H67"),
    ("katex/katex.min.css", "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.css",
     "sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG"),
    ("katex/katex.min.js", "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.js",
     "sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE"),
    ("katex/auto-render.min.js", "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/contrib/auto-render.min.js",
     "sha384-bjyGPfbij8/NDKJhSGZNP/khQVgtHUE5exjm4Ydllo42FwIgYsdLO2lXGmRBf5Mz"),
]
KATEX_FONTS = "https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/"
LICENCES = [
    ("LICENSE-d3.txt", "https://cdn.jsdelivr.net/npm/d3@7.9.0/LICENSE"),
    ("LICENSE-topojson-client.txt", "https://cdn.jsdelivr.net/npm/topojson-client@3.1.0/LICENSE"),
    ("katex/LICENSE.txt", "https://cdn.jsdelivr.net/npm/katex@0.19.1/LICENSE"),
]
# the stylesheets the pages linked (story.html: with Oswald; shell.html: without)
CSS = [
    ("fonts.css", "https://fonts.googleapis.com/css2?family=Libre+Caslon+Text:ital,wght@0,400;0,700;1,400"
                  "&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap"),
    ("fonts-oswald.css", "https://fonts.googleapis.com/css2?family=Oswald:wght@600;700&display=swap"),
]
OFL = {"Libre Caslon Text": "librecaslontext", "Inter": "inter", "JetBrains Mono": "jetbrainsmono", "Oswald": "oswald"}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def sri(data: bytes) -> str:
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()


def write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"wrote {path.relative_to(SITE)} ({len(data):,} bytes)")


def libraries() -> None:
    for name, url, want in LIBS:
        data = get(url)
        if sri(data) != want:
            sys.exit(f"{url}: integrity {sri(data)} is not the pinned {want}")
        write(VENDOR / name, data)
        if name.endswith("katex.min.css"):
            for f in sorted(set(re.findall(r"url\((fonts/[^)]+\.woff2)\)", data.decode()))):
                write(VENDOR / "katex" / f, get(KATEX_FONTS + f))
    for name, url in LICENCES:
        write(VENDOR / name, get(url))


def fonts() -> None:
    families: set[str] = set()
    for css_name, url in CSS:
        css = get(url).decode()
        blocks = re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", css, re.S)
        if not blocks:
            sys.exit(f"{url}: no @font-face blocks (a changed format?)")
        names: dict[str, str] = {}
        out = []
        for subset, block in blocks:
            fam = re.search(r"font-family: '([^']+)'", block).group(1)
            style = re.search(r"font-style: (\w+)", block).group(1)
            src = re.search(r"url\((https://fonts\.gstatic\.com/[^)]+\.woff2)\)", block).group(1)
            families.add(fam)
            if src not in names:
                # one file per family, style and subset; variable fonts serve every weight from it, static ones
                # (Libre Caslon Text) one file per weight
                weight = re.search(r"font-weight: (\d+)", block).group(1)
                base = f"{OFL[fam]}-{style}-{subset}"
                taken = set(names.values())
                names[src] = base if base not in taken else f"{base}-{weight}"
                if names[src] in taken:
                    sys.exit(f"two files for {names[src]}")
                write(FONTS / f"{names[src]}.woff2", get(src))
            out.append(f"/* {subset} */\n" + block.replace(src, f"{names[src]}.woff2"))
        header = (f"/* Served by the site, from {url}\n   as a current Chrome receives it "
                  "(python site/build/vendor.py). Fonts: SIL Open Font License 1.1, see OFL-*.txt. */\n")
        write(FONTS / css_name, (header + "\n".join(out) + "\n").encode())
    for fam in sorted(families):
        write(FONTS / f"OFL-{OFL[fam]}.txt", get(f"https://raw.githubusercontent.com/google/fonts/main/ofl/{OFL[fam]}/OFL.txt"))


if __name__ == "__main__":
    libraries()
    fonts()
