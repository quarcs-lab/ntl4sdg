"""Render the NTL4SDG site into site/dist/ (GitHub Pages).

    python site/build/make_pages.py

site/dist/                       what GitHub Pages serves
  index.html                     picks /en/ or /es/ by the browser's language, with plain links as fallback
  sw.js                          the service worker (site/src/sw.js with this build's file versions)
  en/index.html, es/index.html   the story page, one address per language
  en/learn/..., es/learn/...     the four tutorials and their index (site/templates/learn/ in shell.html)
  en/sandbox/, es/sandbox/       Python in the browser
  assets/                        site/src/assets/* (with fonts/ and vendor/, see vendor.py) and site/data/*
  paper/                         the anonymized manuscript and appendix PDFs

Each page is the template in site/templates/ with its language fixed: <html lang>, the data-lang-fixed flag the
scripts read, hreflang alternates, and every data-en / data-es element pre-filled in that language, so the page
reads correctly before its scripts run. The tutorial pages also hold prose in <!--en-->...<!--/en--> and
<!--es-->...<!--/es--> blocks, of which each page keeps its own language. Standard library only.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import unicodedata
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = SITE / "dist"
PUBLIC = "https://quarcs-lab.github.io/ntl4sdg/"
LANGS = ("en", "es")
SKIP_DATA = {"geo.json"}         # an intermediate of topo.cjs, never served
OG_LOCALE = {"en": "en_US", "es": "es_BO"}


def icons_and_card(lang: str, url: str, title: str, desc: str, assets: str) -> list[str]:
    """The tab icon, the home-screen icon, and the card a link shows when it is shared (Open Graph, X/Twitter)."""
    img = f"{PUBLIC}assets/og_{lang}.png"
    alt = META[lang][0]
    return [
        f'<link rel="icon" href="{assets}favicon.svg" type="image/svg+xml">',
        f'<link rel="icon" href="{assets}icon-32.png" sizes="32x32" type="image/png">',
        f'<link rel="apple-touch-icon" href="{assets}icon-180.png">',
        '<meta name="theme-color" content="#111b3d">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="NTL4SDG">',
        f'<meta property="og:locale" content="{OG_LOCALE[lang]}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:title" content="{html.escape(title)}">',
        f'<meta property="og:description" content="{html.escape(desc)}">',
        f'<meta property="og:image" content="{img}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{html.escape(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{html.escape(title)}">',
        f'<meta name="twitter:description" content="{html.escape(desc)}">',
        f'<meta name="twitter:image" content="{img}">',
    ]

META = {
    "en": ("NTL4SDG: nighttime lights and sustainable development in Bolivia",
           "Interactive web supplement to a paper under review: how well nighttime lights track the Sustainable "
           "Development Index across Bolivia's 343 municipalities, 2012 to 2024, with maps, code and AI notebooks."),
    "es": ("NTL4SDG: luces nocturnas y desarrollo sostenible en Bolivia",
           "Suplemento web interactivo de un artículo en revisión: qué tan bien siguen las luces nocturnas al Índice "
           "de Desarrollo Sostenible en los 343 municipios de Bolivia, 2012 a 2024, con mapas, código y cuadernos de IA."),
}

# the pages built from shell.html: address under /<lang>/, template, title and description in each language
PAGES = [
    ("learn/", "index", {
        "en": ("Tutorials · NTL4SDG", "Four interactive tutorials on the methods of a paper on nighttime lights and development in Bolivia."),
        "es": ("Tutoriales · NTL4SDG", "Cuatro tutoriales interactivos sobre los métodos de un artículo sobre luces nocturnas y desarrollo en Bolivia.")}),
    ("learn/ols/", "ols", {
        "en": ("Least squares and robust errors · NTL4SDG", "Fit the paper's line and move the Conley cutoff: estimates recomputed in your browser from the replication data."),
        "es": ("Mínimos cuadrados y errores robustos · NTL4SDG", "Ajuste la recta del artículo y mueva el corte de Conley: estimaciones recalculadas en su navegador.")}),
    ("learn/out-of-sample/", "out-of-sample", {
        "en": ("Judging models out of sample · NTL4SDG", "Light alone, place alone, both, and MGWR, compared on the left-out R2, with the bandwidth in your hands."),
        "es": ("Evaluar modelos fuera de muestra · NTL4SDG", "Solo luz, solo lugar, ambos y MGWR, comparados con el R2 dejado fuera, con el ancho de banda en sus manos.")}),
    ("learn/gwr-mgwr/", "gwr-mgwr", {
        "en": ("Local slopes: GWR and MGWR · NTL4SDG", "Drag the bandwidth of a geographically weighted regression and compare it with the paper's multiscale model."),
        "es": ("Pendientes locales: GWR y MGWR · NTL4SDG", "Arrastre el ancho de banda de una regresión geográficamente ponderada y compárela con el modelo multiescala.")}),
    ("learn/classes/", "classes", {
        "en": ("Map classes: Fisher-Jenks · NTL4SDG", "How the five colours of each map are chosen, and why 2012 and 2024 share their breaks."),
        "es": ("Clases del mapa: Fisher-Jenks · NTL4SDG", "Cómo se eligen los cinco colores de cada mapa, y por qué 2012 y 2024 comparten sus cortes.")}),
    ("sandbox/", "sandbox", {
        "en": ("Sandbox: Python in the browser · NTL4SDG", "Edit and run Python on the replication data in your browser, draw plots and maps, with nothing to install."),
        "es": ("Laboratorio: Python en el navegador · NTL4SDG", "Edite y ejecute Python con los datos de replicación en su navegador, con gráficos y mapas, sin instalar nada.")}),
    ("indicators/", "indicators", {
        "en": ("Atlas indicators · NTL4SDG", "Nighttime light against each of the 81 indicators of the SDG Atlas of Bolivia: maps, fits and MGWR local slopes."),
        "es": ("Indicadores del Atlas · NTL4SDG", "La luz nocturna frente a cada uno de los 81 indicadores del Atlas de los ODS en Bolivia: mapas, ajustes y pendientes locales.")}),
    ("light-stats/", "light-stats", {
        "en": ("Light statistics · NTL4SDG", "Twelve nighttime light statistics of NTL4Bolivia for every municipality of Bolivia, 2012 to 2024."),
        "es": ("Estadísticas de luz · NTL4SDG", "Doce estadísticas de luz nocturna de NTL4Bolivia para cada municipio de Bolivia, 2012 a 2024.")}),
    ("departments/", "departments", {
        "en": ("Departments · NTL4SDG", "Nighttime lights and development in each of Bolivia's nine departments."),
        "es": ("Departamentos · NTL4SDG", "Luces nocturnas y desarrollo en cada uno de los nueve departamentos de Bolivia.")}),
]
DEPTS = ["Beni", "Chuquisaca", "Cochabamba", "La Paz", "Oruro", "Pando", "Potosí", "Santa Cruz", "Tarija"]


def slug(name: str) -> str:
    return unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower().replace(" ", "-")


for _d in DEPTS:
    PAGES.append((f"departments/{slug(_d)}/", "department", {
        "en": (f"{_d} · Departments · NTL4SDG", f"Nighttime lights and development in the municipalities of {_d}, Bolivia."),
        "es": (f"{_d} · Departamentos · NTL4SDG", f"Luces nocturnas y desarrollo en los municipios de {_d}, Bolivia.")}))
PAGE_KEY = {"index": "learn", "ols": "ols", "out-of-sample": "oos", "gwr-mgwr": "gwr", "classes": "classes", "sandbox": "sandbox",
            "indicators": "indicators", "light-stats": "lightstats", "departments": "depts", "department": "dept"}
NAV_KEY = {"ols": "learn", "oos": "learn", "gwr": "learn", "classes": "learn", "dept": "depts"}
LANG_BLOCK = re.compile(r"<!--(en|es)-->(.*?)<!--/\1-->\n?", re.S)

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


def render(template: str, lang: str) -> str:
    title, desc = META[lang]
    doc = template
    attrs = f'lang="{lang}" data-lang-fixed="{lang}" data-assets="../assets/" data-alt-en="../en/" data-alt-es="../es/"'
    doc = doc.replace('<html lang="en">', f"<html {attrs}>", 1)
    doc = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", doc, count=1, flags=re.S)
    head = [f'<meta name="description" content="{html.escape(desc)}">']
    head += [f'<link rel="canonical" href="{PUBLIC}{lang}/">']
    head += [f'<link rel="alternate" hreflang="{l}" href="{PUBLIC}{l}/">' for l in LANGS]
    head += [f'<link rel="alternate" hreflang="x-default" href="{PUBLIC}">']
    doc = re.sub(r'<meta name="claude:search"[^>]*>\n?', "", doc, count=1)
    head += icons_and_card(lang, f"{PUBLIC}{lang}/", title, desc, "../assets/")
    doc = doc.replace("</title>", "</title>\n" + "\n".join(head), 1)
    doc = doc.replace("</head>", "\n".join(preloads("story", "../assets/") + ["</head>"]), 1)
    doc = re.sub(r'(<link rel="stylesheet" href=")(?!https?:)', r"\1../assets/", doc)
    doc = re.sub(r'(<script src=")(?!https?:)', r"\1../assets/", doc)
    doc = doc.replace("{{ROOT}}", "../")
    doc = doc.replace("{{LEARN}}", "")
    doc = fill_lang(doc, lang)
    # the language pill reflects the page's own language before the scripts run
    for l in LANGS:
        doc = doc.replace(f'data-lang="{l}" aria-pressed="{"true" if l == "en" else "false"}"',
                          f'data-lang="{l}" aria-pressed="{"true" if l == lang else "false"}"', 1)
    if "{{" in doc:
        raise ValueError("unfilled placeholder in page")
    return doc


MATH_PAGES = {"ols", "out-of-sample", "gwr-mgwr", "classes"}

# Early hints, checked on a simulated slow phone network. The big data files are not hinted: on a slow link
# they are limited by bandwidth, and hinting them delayed the stylesheet, the fonts and d3 (the headline
# painted later). Hinted are only the small files that used to wait for another file to finish (the capitals,
# the rasters' placement) and the night pictures, which then arrive seconds sooner. The hints go after the
# stylesheets, so those are requested first.
# what N4S.load fetches for a page that has the whole of the data at once (every page but the story)
SITE_DATA = ["muni_core.json", "muni_goals.json", "geo.topo.json", "fits.json", "estimates.json", "cities.json"]
PRELOAD = {
    # the story's first figures wait for these four files (N4S.load); asked for here, they travel with the scripts
    # (at low priority, so the stylesheets and fonts of the first screen go first: measured, first text 0.1 s sooner)
    "story": (["muni_core.json", "geo.topo.json", "fits.json", "estimates.json", "cities.json", "raster_meta.json"],
              ["night_2012.webp", "night_2024.webp"]),
    # the other map pages wait for the site's data (N4S.load) and then their own file: both are asked for here too
    "indicators": (SITE_DATA + ["indicators.json"], []),
    "light-stats": (SITE_DATA + ["lightstats.json"], []),
    "departments": (SITE_DATA + ["departments.json", "raster_meta.json"], ["night_2024.webp"]),
    "department": (SITE_DATA + ["departments.json", "raster_meta.json"], ["night_2024.webp"]),
}
# The fonts are not preloaded: on a slow network they would share it with the scripts, and the text shows at once in
# a fallback face anyway (font-display: swap). Measured on a slow 4G phone: first text 0.05-0.15 s sooner without.
def preloads(name: str, assets: str) -> list:
    data, images = PRELOAD.get(name, ([], []))
    return ([f'<link rel="preload" href="{assets}{f}" as="fetch" crossorigin fetchpriority="low">' for f in data] +
            [f'<link rel="preload" href="{assets}{f}" as="image" type="image/webp">' for f in images])


def render_page(shell: str, body: str, path: str, name: str, lang: str) -> str:
    """One page of shell.html: the body in place, its language kept, paths relative to its depth."""
    title, desc = dict(PAGES_META)[path][lang]
    up = "../" * (path.count("/") + 1)                     # from /<lang>/<path> back to the site root
    home = "../" * path.count("/")                         # back to /<lang>/
    doc = shell.replace("{{BODY}}", body)
    if name not in MATH_PAGES:  # KaTeX, its fonts and its auto-render only where a page has formulas
        doc = "\n".join(line for line in doc.split("\n") if "katex" not in line)
    doc = LANG_BLOCK.sub(lambda m: m.group(2) + "\n" if m.group(1) == lang else "", doc)
    alt = {l: f"{up}{l}/{path}" for l in LANGS}
    doc = doc.replace('<html lang="en">', f'<html lang="{lang}" data-lang-fixed="{lang}" data-assets="{up}assets/" '
                      f'data-alt-en="{alt["en"]}" data-alt-es="{alt["es"]}">', 1)
    doc = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", doc, count=1, flags=re.S)
    head = [f'<meta name="description" content="{html.escape(desc)}">', f'<link rel="canonical" href="{PUBLIC}{lang}/{path}">']
    head += [f'<link rel="alternate" hreflang="{l}" href="{PUBLIC}{l}/{path}">' for l in LANGS]
    head += icons_and_card(lang, f"{PUBLIC}{lang}/{path}", title, desc, f"{up}assets/")
    doc = doc.replace("</title>", "</title>\n" + "\n".join(head), 1)
    doc = doc.replace("</head>", "\n".join(preloads(name, f"{up}assets/") + ["</head>"]), 1)
    scripts = (f'<script src="{{{{ASSETS}}}}sandbox.js"></script>' if name == "sandbox" else
               f'<script src="{{{{ASSETS}}}}extraspages.js"></script>' if name in ("indicators", "light-stats", "departments", "department")
               else "")
    doc = doc.replace("{{SCRIPTS}}", scripts).replace("{{ASSETS}}", f"{up}assets/").replace("{{HOME}}", home)
    doc = doc.replace("{{PAGE}}", PAGE_KEY[name]).replace("{{NAV}}", NAV_KEY.get(PAGE_KEY[name], PAGE_KEY[name]))
    if name == "department":
        doc = doc.replace("{{DEPT}}", html.escape(next(d for d in DEPTS if path.endswith(f"/{slug(d)}/"))))
    doc = fill_lang(doc, lang)
    for l in LANGS:
        doc = doc.replace(f'data-lang="{l}" aria-pressed="{"true" if l == "en" else "false"}"',
                          f'data-lang="{l}" aria-pressed="{"true" if l == lang else "false"}"', 1)
    if "{{" in doc or "<!--en-->" in doc or "<!--es-->" in doc:
        raise ValueError(f"unfilled placeholder or language block in {lang}/{path}")
    return doc


PAGES_META = [(p, meta) for p, _, meta in PAGES]

ROOT_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NTL4SDG: nighttime lights and sustainable development in Bolivia</title>
<link rel="alternate" hreflang="en" href="{P}en/">
<link rel="alternate" hreflang="es" href="{P}es/">
{HEAD}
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


# Every page names the site's files with ?v=<a hash of the file's content>: a new build changes the address of every
# file it changes, so browsers and the service worker can keep any copy they hold (see site/src/sw.js). The
# stylesheets name their fonts the same way. The files the scripts ask for (N4S.asset in common.js) are listed on
# each page's <html data-v>, name to version.
REF_RX = re.compile(r'(?<![\w-])((?:src|href)=")((?:\.\./)*assets/)([^"?#]+)"')
CSS_URL_RX = re.compile(r"url\(([^)'\"?#:]+)\)")
SCRIPT_FETCHED = (".json", ".csv", ".webp", ".png")


def version_assets(assets: Path) -> dict:
    """A short content hash for each file under assets/; the stylesheets' url()s first get those of their fonts."""
    short = lambda b: hashlib.sha256(b).hexdigest()[:8]
    files = sorted(p for p in assets.rglob("*") if p.is_file())
    v = {p.relative_to(assets).as_posix(): short(p.read_bytes()) for p in files if p.suffix != ".css"}
    for css in (p for p in files if p.suffix == ".css"):
        def ver(m: re.Match) -> str:
            name = os.path.normpath(os.path.join(css.parent.relative_to(assets).as_posix(), m.group(1))).replace(os.sep, "/")
            return f"url({m.group(1)}?v={v[name]})" if name in v else m.group(0)   # KaTeX's woff/ttf: never asked for
        text = CSS_URL_RX.sub(ver, css.read_text(encoding="utf-8"))
        css.write_text(text, encoding="utf-8")
        v[css.relative_to(assets).as_posix()] = short(text.encode("utf-8"))
    return v


def versioned(doc: str, v: dict, sw: str | None) -> str:
    def ref(m: re.Match) -> str:
        if m.group(3) not in v:
            raise ValueError(f"a page names a file that is not in assets/: {m.group(3)}")
        return f'{m.group(1)}{m.group(2)}{m.group(3)}?v={v[m.group(3)]}"'
    doc = REF_RX.sub(ref, doc)
    if sw:   # a page of the site (not the language chooser): the versions its scripts need, and the service worker
        fetched = {k: h for k, h in v.items() if "/" not in k and k.endswith(SCRIPT_FETCHED) and not k.startswith("og_")}
        attrs = f" data-v='{json.dumps(fetched, separators=(',', ':'))}' data-sw=\"{sw}\""
        doc, n = re.subn(r'(<html [^>]*data-assets="[^"]*")', lambda m: m.group(1) + attrs, doc, count=1)
        if not n:
            raise ValueError("a page without data-assets on <html>")
    return doc


def split_muni(assets: Path) -> None:
    """muni.json in two parts. muni_core.json holds what the story needs first: names, places, light and the total
    index with its local slopes. muni_goals.json holds the 15 goals, which the story page fetches once it has
    started (N4S.load, goals: 'later'); other pages fetch both at once. Merged, they are muni.json again."""
    text = (assets / "muni.json").read_text(encoding="utf-8")
    m = json.loads(text)
    core = {k: v for k, v in m.items() if k not in ("y", "local")}
    core["y"], core["local"] = {"total": m["y"]["total"]}, {"total": m["local"]["total"]}
    goals = {k: {g: v for g, v in m[k].items() if g != "total"} for k in ("y", "local")}
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))   # as site_data.py writes
    back = dict(core, y={**core["y"], **goals["y"]}, local={**core["local"], **goals["local"]})
    if dump(back) != text:
        raise ValueError("muni_core.json and muni_goals.json do not merge back into muni.json")
    (assets / "muni_core.json").write_text(dump(core), encoding="utf-8")
    (assets / "muni_goals.json").write_text(dump(goals), encoding="utf-8")
    (assets / "muni.json").unlink()


def copy_assets(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for src in sorted((SITE / "src" / "assets").iterdir()):
        if src.is_dir():
            shutil.copytree(src, dest / src.name)
        else:
            shutil.copy2(src, dest / src.name)
    for src in sorted((SITE / "data").iterdir()):
        if src.name not in SKIP_DATA:
            shutil.copy2(src, dest / src.name)


def main() -> None:
    template = (SITE / "templates" / "story.html").read_text(encoding="utf-8")
    if DIST.exists():
        shutil.rmtree(DIST)
    copy_assets(DIST / "assets")
    split_muni(DIST / "assets")
    (DIST / "paper").mkdir(parents=True)
    for pdf in ("manuscript.pdf", "appendix.pdf"):
        shutil.copy2(ROOT / pdf, DIST / "paper" / pdf)
    shell = (SITE / "templates" / "shell.html").read_text(encoding="utf-8")
    for lang in LANGS:
        (DIST / lang).mkdir()
        (DIST / lang / "index.html").write_text(render(template, lang), encoding="utf-8")
        for path, name, _ in PAGES:
            body = (SITE / "templates" / "learn" / f"{name}.html").read_text(encoding="utf-8")
            (DIST / lang / path).mkdir(parents=True, exist_ok=True)
            (DIST / lang / path / "index.html").write_text(render_page(shell, body, path, name, lang), encoding="utf-8")
    root_head = "\n".join(icons_and_card("en", PUBLIC, *META["en"], "assets/"))
    (DIST / "index.html").write_text(ROOT_PAGE.format(P=PUBLIC, HEAD=root_head), encoding="utf-8")
    (DIST / ".nojekyll").write_text("")
    v = version_assets(DIST / "assets")
    for page in DIST.rglob("*.html"):
        sw = None if page.parent == DIST else os.path.relpath(DIST / "sw.js", page.parent).replace(os.sep, "/")
        page.write_text(versioned(page.read_text(encoding="utf-8"), v, sw), encoding="utf-8")
    files = json.dumps(v, separators=(",", ":"), sort_keys=True)
    worker = (SITE / "src" / "sw.js").read_text(encoding="utf-8")
    worker = worker.replace("{{BUILD}}", hashlib.sha256(files.encode()).hexdigest()[:12]).replace("{{FILES}}", files)
    (DIST / "sw.js").write_text(worker, encoding="utf-8")
    n = sum(1 for p in DIST.rglob("*") if p.is_file())
    print(f"site/dist: {n} files")


if __name__ == "__main__":
    main()
