# NTL4SDG: nighttime lights and sustainable development in Bolivia

The replication package and interactive web supplement of the paper
*Nighttime lights and municipal development in Bolivia: A spatial econometric approach* (manuscript under review).

- **Website:** https://quarcs-lab.github.io/ntl4sdg/ (English and Spanish)
- **Paper:** the anonymized [manuscript](manuscript.pdf) and [online appendix](appendix.pdf)
- **AI notebooks:** [`notebooks/`](notebooks/), one per exhibit, each runnable in Google Colab
- **Tutorials:** four interactive lessons on the paper's methods (least squares with Conley errors, out-of-sample
  comparison, GWR and MGWR, Fisher-Jenks map classes) at https://quarcs-lab.github.io/ntl4sdg/en/learn/
- **Sandbox:** Python (Pyodide) in the browser on the replication data, at https://quarcs-lab.github.io/ntl4sdg/en/sandbox/
- **Beyond the paper:** light against all 81 indicators and 15 goal indices of the Atlas, with the paper's models
  ([indicators](https://quarcs-lab.github.io/ntl4sdg/en/indicators/)); twelve light statistics of NTL4Bolivia for
  2012 to 2024 ([light statistics](https://quarcs-lab.github.io/ntl4sdg/en/light-stats/)); and a page for each of the
  nine departments ([departments](https://quarcs-lab.github.io/ntl4sdg/en/departments/))

The authors are withheld while the paper is under review. They will be added after the review is complete.

## What is here

| Path | What it is |
|---|---|
| `data/clean/` | The replication package: one row per municipality, every model's fits and the local estimates, with a codebook ([`data/clean/README.md`](data/clean/README.md)). |
| `code/` | The pipeline that rebuilds every table, figure and number of the paper from the raw inputs ([`code/README.md`](code/README.md)). |
| `data/raw/` | The raw inputs. They are fetched, not stored here: see below. Their hashes are in `data/raw/MANIFEST.sha256`. |
| `tables/`, `figures/` | The paper's tables, figures and number macros (`tables/estimates.tex`), as the pipeline writes them. |
| `manuscript.tex`, `appendix.tex`, `references_blind.bib` | The anonymized sources of the paper, and the compiled PDFs. |
| `scripts/tests/` | The test suite (`pytest`), with a synthetic fixture world. |
| `scripts/replication/` | A runner that re-estimates the paper from `data/clean/` alone. |
| `notebooks/` | Four AI notebooks: Figure 3, Figure 4, Figures 5 and 6, Figures 7 and 8. |
| `site/` | The website: templates, scripts, the data it shows, and the scripts that build that data. |
| `SOURCE_COMMIT`, `EXPORT_MANIFEST.sha256` | The commit of the authors' working repository this package was exported from, and a hash of every exported file. |

Comments in the code refer to entries of a decision log (`D-00NN`) kept in the authors' working repository; it will be
published with the author names.

## Reproduce the paper

Python 3.12 or later.

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python code/tools/fetch_gdo.py         # download the raw inputs at their pinned commits, check their hashes
.venv/bin/python code/run_all.py --strict        # rebuild tables/, figures/ and data/clean/ (about 20 minutes)
git status                                       # clean: every output is reproduced byte for byte
.venv/bin/python -m pytest                       # the test suite
```

The raw inputs come from two public repositories, each pinned to one commit by `code/tools/fetch_gdo.py`:
the GeoDevelopment Observatory of Bolivia (`quarcs-lab/gdo4bolivia`: the Sustainable Development Index and its 15 goal
indices, the light series and the boundaries) and NTL4Bolivia (`quarcs-lab/ntl4bolivia`: the two night-light rasters).

To re-estimate every table and number macro from the replication package in `data/clean/` (its map check also uses the
fetched boundaries and rasters):

```bash
.venv/bin/python scripts/replication/run_replication.py
```

## Data sources

- **Development:** Atlas de los ODS en Bolivia 2026 (SDSN Bolivia), the Sustainable Development Index and its goal indices
  for 343 municipalities in 2012 and 2024.
- **Light:** NTL4Bolivia v2.2 (2026, Zenodo, doi:10.5281/zenodo.24919719), the VIIRS-like annual series, 2012 to 2024.
- **Boundaries:** the 343-unit municipal map of SDSN Bolivia, through the GeoDevelopment Observatory of Bolivia.

## The website

The site is plain HTML, CSS and JavaScript (d3), built into `site/dist/` by a standard-library Python script and
published by GitHub Actions on every push to `main`.

```bash
python site/build/site_data.py   # the site's data, from data/clean, tables/estimates.tex and data/raw
python site/build/extras.py      # indicators, light statistics and departments (--all refits every model)
node site/build/topo.cjs         # boundaries as TopoJSON (cd site/build && npm ci, once)
node site/build/make_cards.mjs   # tab icons and link-preview cards, with a local Chrome (outputs committed)
python site/build/vendor.py      # d3, topojson, KaTeX and the fonts, served by the site itself (outputs committed)
python site/build/make_pages.py  # site/dist/: /en/, /es/, assets and the PDFs
python -m http.server -d site/dist 8000
```

The tutorials re-estimate the paper's models in the browser with `site/src/assets/learn.js`, and every map draws its
Fisher-Jenks classes with `site/src/assets/classify.js`. Three checks tie the browser code to the replication code; run
them after changing either:

```bash
python site/build/tools/check_learn.py     # learn.js against code/estimators.py, code/spatial.py and mgwr (needs node)
python site/build/tools/check_sandbox.py   # every sandbox example, run with CPython, against data/clean/*_fits.csv
python site/build/tools/check_classify.py  # classify.js against Fisher's exact programme on every series (needs node)
```

The site is built for phones and tablets as well as desktops, on slow networks. It fetches nothing from other servers
(the sandbox's Python excepted). Sections below the first screen draw as the reader nears them, the story fetches the
goals and the light series after its first figures, the night images ship as lossless WebP, and KaTeX loads only on
the four tutorials that show formulas. Since sections above a place may not have been drawn yet, a script that
scrolls to a place calls `N4S.jump(el)` (in `common.js`), which holds the place while they grow; links to `#id` are
held the same way. Every page names the site's files by a hash of their content (`file?v=…`), so a browser keeps a
file until a build changes it. A service worker (`site/src/sw.js`, written to `dist/sw.js` with the build's file
list) keeps those files on the device after a visit. Pages always come from the network when there is one; the
device's copy serves only offline. To retire the worker, drop its registration (`worker()` in `common.js`) and
replace `site/src/sw.js` with one that calls `self.registration.unregister()` when it activates. To see the site as a
mid-range phone on a slow 4G network sees it, and to compare two builds (local Chrome, no packages):

```bash
node site/build/tools/phone_check.mjs <other-dist> site/dist          # first text, story ready, blocking, scroll, bytes
node site/build/tools/phone_check.mjs <other-dist> site/dist --profile   # also the functions that cost most while scrolling
node site/build/tools/phone_check.mjs <other-dist> site/dist --shots /tmp/shots   # the pixels that differ
```

`extras.py` fits the paper's three models (light alone, place alone and MGWR, with the settings of Section 4.5) to
every indicator of the Atlas. The 288 fits take about 15 minutes on 20 cores; `site/data/indicators.json` keeps each
fit with a hash of its data, so a later run refits only what changed. Before it writes `indicators.json`, the script
checks its fits of the 15 goal indices and stops unless they equal `data/clean/goal_fits.csv`.

## Licence

[CC BY 4.0](LICENSE) for the code, the derived data, the site and the text. The source data remain under the licences of
their producers.

The site serves its own copies of d3 and topojson-client (ISC), KaTeX (MIT) and the fonts Libre Caslon Text, Inter,
Oswald and JetBrains Mono (SIL Open Font License 1.1), under their own licences, which sit beside them in
`site/src/assets/vendor/` and `site/src/assets/fonts/`.

The goal icons (`site/src/assets/sdg_*.webp`) are the United Nations' and are not covered by CC BY 4.0. The site shows
them for information only, whole and unaltered, as the
[UN guidelines](https://www.un.org/sustainabledevelopment/wp-content/uploads/2019/01/SDG_Guidelines_AUG_2019_Final.pdf)
allow without permission, and links the guidelines on every page. `python site/build/sdg_icons.py` fetches them from
un.org and checks their colours against the site's goal palette.

---

## En español

NTL4SDG es el paquete de replicación y el suplemento web interactivo del artículo *Nighttime lights and municipal
development in Bolivia: A spatial econometric approach* (manuscrito en revisión).

- **Sitio web:** https://quarcs-lab.github.io/ntl4sdg/es/
- **Artículo:** el [manuscrito](manuscript.pdf) y el [apéndice](appendix.pdf) anonimizados
- **Cuadernos de IA:** [`notebooks/`](notebooks/), uno por resultado, ejecutables en Google Colab
- **Tutoriales y laboratorio:** cuatro lecciones interactivas sobre los métodos y Python en el navegador, en
  https://quarcs-lab.github.io/ntl4sdg/es/learn/
- **Más allá del artículo:** la luz frente a los 81 indicadores y 15 índices de objetivo del Atlas
  (https://quarcs-lab.github.io/ntl4sdg/es/indicators/), doce estadísticas de luz de 2012 a 2024
  (https://quarcs-lab.github.io/ntl4sdg/es/light-stats/) y una página por departamento
  (https://quarcs-lab.github.io/ntl4sdg/es/departments/)

Los autores no se muestran mientras el artículo está en revisión.
Para reproducir el artículo, siga los pasos de *Reproduce the paper*: crear el entorno, descargar los datos de origen con
`code/tools/fetch_gdo.py` y ejecutar `code/run_all.py --strict`.
Licencia: CC BY 4.0, salvo los íconos de los objetivos, que son de las Naciones Unidas y se usan con fines informativos según sus [directrices](https://www.un.org/sustainabledevelopment/wp-content/uploads/2019/01/SDG_Guidelines_AUG_2019_Final.pdf).
