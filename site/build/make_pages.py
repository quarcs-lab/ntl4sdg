"""Render the NTL4SDG site into site/dist/ (GitHub Pages) and site/dist_single/ (a one-page copy).

    python site/build/make_pages.py

site/dist/                       what GitHub Pages serves
  index.html                     picks /en/ or /es/ by the browser's language, with plain links as fallback
  en/index.html, es/index.html   the story page, one address per language
  assets/                        site/src/assets/* and site/data/* (the generated data)
  paper/                         the anonymized manuscript and appendix PDFs

site/dist_single/                the English page with its assets beside it and the in-place language toggle,
                                 for the single-file preview copy of the site.

Each page is the template in site/templates/ with its language fixed: <html lang>, the data-lang-fixed flag the
scripts read, hreflang alternates, and every data-en / data-es element pre-filled in that language, so the page
reads correctly before its scripts run. Standard library only.
"""
from __future__ import annotations

import html
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST, SINGLE = SITE / "dist", SITE / "dist_single"
PUBLIC = "https://quarcs-lab.github.io/ntl4sdg/"
LANGS = ("en", "es")
SKIP_DATA = {"geo.json"}         # an intermediate of topo.cjs, never served

META = {
    "en": ("NTL4SDG: nighttime lights and sustainable development in Bolivia",
           "Interactive web supplement to a paper under review: how well nighttime lights track the Sustainable "
           "Development Index across Bolivia's 343 municipalities, 2012 to 2024, with maps, code and AI notebooks."),
    "es": ("NTL4SDG: luces nocturnas y desarrollo sostenible en Bolivia",
           "Suplemento web interactivo de un artículo en revisión: qué tan bien siguen las luces nocturnas al Índice "
           "de Desarrollo Sostenible en los 343 municipios de Bolivia, 2012 a 2024, con mapas, código y cuadernos de IA."),
}

TAG_RX = re.compile(r"<([a-zA-Z][a-zA-Z0-9]*)\b([^>]*?)\sdata-en=\"([^\"]*)\"\s+data-es=\"([^\"]*)\"([^>]*)>")


def fill_lang(doc: str, lang: str) -> str:
    """Replace the inner HTML of every element carrying data-en/data-es with its text in `lang`."""
    out, pos = [], 0
    for m in TAG_RX.finditer(doc):
        if m.start() < pos:
            continue
        name = m.group(1).lower()
        inner_start = m.end()
        if name in ("input", "img", "br", "meta", "link"):
            continue
        # find the matching close tag, counting nested elements of the same name
        depth, i = 1, inner_start
        open_rx = re.compile(rf"<{name}\b|</{name}\s*>", re.I)
        while depth:
            t = open_rx.search(doc, i)
            if t is None:
                raise ValueError(f"unclosed <{name}> at {m.start()}")
            depth += -1 if t.group(0).startswith("</") else 1
            i = t.end()
        close_start = t.start()
        text = html.unescape(m.group(3) if lang == "en" else m.group(4))
        out.append(doc[pos:inner_start])
        out.append(text)
        pos = close_start
    out.append(doc[pos:])
    return "".join(out)


def render(template: str, lang: str, single: bool) -> str:
    title, desc = META[lang]
    doc = template
    attrs = f'lang="{lang}"' if single else (
        f'lang="{lang}" data-lang-fixed="{lang}" data-assets="../assets/" data-alt-en="../en/" data-alt-es="../es/"')
    doc = doc.replace('<html lang="en">', f"<html {attrs}>", 1)
    doc = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", doc, count=1, flags=re.S)
    head = [f'<meta name="description" content="{html.escape(desc)}">']
    if not single:
        head += [f'<link rel="canonical" href="{PUBLIC}{lang}/">']
        head += [f'<link rel="alternate" hreflang="{l}" href="{PUBLIC}{l}/">' for l in LANGS]
        head += [f'<link rel="alternate" hreflang="x-default" href="{PUBLIC}">']
        doc = re.sub(r'<meta name="claude:search"[^>]*>\n?', "", doc, count=1)
    doc = doc.replace("</title>", "</title>\n" + "\n".join(head), 1)
    if not single:
        doc = re.sub(r'(<link rel="stylesheet" href=")(?!https?:)', r"\1../assets/", doc)
        doc = re.sub(r'(<script src=")(?!https?:)', r"\1../assets/", doc)
        doc = doc.replace("const ART = 'https://claude.ai/", "const ART = ''; // 'https://claude.ai/", 1)
    doc = doc.replace("{{ROOT}}", PUBLIC if single else "../")
    doc = fill_lang(doc, lang)
    if not single:     # the language pill reflects the page's own language before the scripts run
        for l in LANGS:
            doc = doc.replace(f'data-lang="{l}" aria-pressed="{"true" if l == "en" else "false"}"',
                              f'data-lang="{l}" aria-pressed="{"true" if l == lang else "false"}"', 1)
    if "{{" in doc:
        raise ValueError("unfilled placeholder in page")
    return doc


ROOT_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NTL4SDG: nighttime lights and sustainable development in Bolivia</title>
<link rel="alternate" hreflang="en" href="{P}en/">
<link rel="alternate" hreflang="es" href="{P}es/">
<script>
(function () {{
  var l = (navigator.languages && navigator.languages[0]) || navigator.language || 'en';
  location.replace((/^es\\b/i.test(l) ? 'es/' : 'en/') + location.hash);
}})();
</script>
<style>body{{font:17px/1.6 system-ui,sans-serif;margin:15vh auto;max-width:34em;padding:0 24px;color:#15171c}}a{{color:#0b5d63}}</style>
</head>
<body>
<h1>NTL4SDG</h1>
<p><a href="en/">English</a> · <a href="es/">Español</a></p>
</body>
</html>
"""


def copy_assets(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for src in sorted((SITE / "src" / "assets").iterdir()):
        shutil.copy2(src, dest / src.name)
    for src in sorted((SITE / "data").iterdir()):
        if src.name not in SKIP_DATA:
            shutil.copy2(src, dest / src.name)


def main() -> None:
    template = (SITE / "templates" / "story.html").read_text(encoding="utf-8")
    for d in (DIST, SINGLE):
        if d.exists():
            shutil.rmtree(d)
    copy_assets(DIST / "assets")
    (DIST / "paper").mkdir(parents=True)
    for pdf in ("manuscript.pdf", "appendix.pdf"):
        shutil.copy2(ROOT / pdf, DIST / "paper" / pdf)
    for lang in LANGS:
        (DIST / lang).mkdir()
        (DIST / lang / "index.html").write_text(render(template, lang, single=False), encoding="utf-8")
    (DIST / "index.html").write_text(ROOT_PAGE.format(P=PUBLIC), encoding="utf-8")
    (DIST / ".nojekyll").write_text("")
    copy_assets(SINGLE)
    (SINGLE / "index.html").write_text(render(template, "en", single=True), encoding="utf-8")
    n = sum(1 for p in DIST.rglob("*") if p.is_file())
    print(f"site/dist: {n} files; site/dist_single: {sum(1 for _ in SINGLE.iterdir())} files")


if __name__ == "__main__":
    main()
