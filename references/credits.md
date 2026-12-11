# Prior work, reuse and boundaries

Research/access date: 2026-12-11. This is an integration and task-specific adaptation of existing work, not a claim to invent plotting, declarative visualization or provenance.

| Work | What is actually reused or learned | Adaptation in this Skill |
| --- | --- | --- |
| [Matplotlib](https://matplotlib.org/stable/) | Actual runtime plotting dependency; Artist group IDs, native vector artists, styles and font settings | Assign original-record IDs, save editable text, attach cell locators, then inspect saved SVG geometry independently |
| [SciencePlots](https://github.com/garrettj403/SciencePlots) | Actual vendored `science.mplstyle` and `no-latex.mplstyle` from PyPI 2.2.2 | Apply the upstream styles, then override exact dimensions, sans-serif glyph coverage, color/marker mapping and editable SVG text; no LaTeX requirement |
| [Vega-Lite encoding model](https://vega.github.io/vega-lite/docs/encoding.html) | Design reference: explicit mapping of fields to x/y/color/error/other channels | A smaller JSON interface tied to original records and a reverse mark index; no Vega-Lite runtime/code is bundled |
| [RAWGraphs](https://rawgraphs.io/) | Design reference: retain a project and export vectors that remain editable in other software | Preserve source/spec as well as SVG, exact input snapshots and regeneration helpers; no RAWGraphs code is copied |
| [svgutils](https://svgutils.readthedocs.io/en/latest/compose.html) | Design reference: compose/manipulate SVG elements by ID and transforms | Scoped lxml patches with original hash, expected old value, unchanged-element checks and actual before/after previews; no svgutils code is copied |
| [ReproFig](https://github.com/Jay2owe/ReproFig) | Related work identified during research: figures carrying data/provenance/reproduction information | This Skill uses local plain files and per-cell SVG maps, not its encrypted/signed bundles or statistical methods; no code copied and no claim to surpass its untested capabilities |
| [CairoSVG](https://cairosvg.org/documentation/) | Actual runtime converter from saved SVG to PDF/PNG | Inspect output dimensions, pixels, DPI and font embedding; preserve SVG source and render PDF independently with Poppler |

Useful primary documentation: [Artist.set_gid](https://matplotlib.org/stable/api/_as_gen/matplotlib.artist.Artist.set_gid.html), [rcParams and svg.fonttype](https://matplotlib.org/stable/users/explain/customizing.html), [fonts](https://matplotlib.org/stable/users/explain/text/fonts.html), [precomputed box plots](https://matplotlib.org/stable/api/_as_gen/matplotlib.axes.Axes.bxp.html).

## Licenses and distribution

v1.2 additionally consulted the [SBGN symbol descriptions](https://sbgn.github.io/symbols) and [language overview](https://sbgn.github.io/learning) to distinguish activity relations, process notation and compartments. The small general-purpose diagram helper is **not** a conforming SBGN implementation; no SBGN code/artwork is bundled. The [Jesan et al. 2013 PLOS ONE paper](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0064409) (CC BY) supplies actual published motifs and a separate table for local visual/source comparisons; it is not an official challenge case, and its PDF/figures are not shipped in the Skill resources.

SciencePlots 2.2.2 is MIT; its two style files are redistributed with unchanged contents, with the original notice in `styles/SciencePlots-LICENSE.txt`. Their source paths are `scienceplots/styles/science.mplstyle` and `scienceplots/styles/misc/no-latex.mplstyle` in the installed distribution. Bundled filenames have an additional `.txt` suffix for the platform's text-resource packaging rules; Matplotlib reads them by explicit path. Local overrides live in `scripts/figure.py`, not in the vendored contents. The style source package comes from PyPI and its upstream repository, not from a proprietary figure/template.

Other packages are installed by the environment, not vendored: Matplotlib's own license, NumPy BSD, CairoSVG LGPL-3.0-or-later, lxml BSD, fontTools MIT, Pillow HPND, pypdf BSD-3-Clause, openpyxl MIT. Use each dependency's distribution for its complete license notices. Fonts are environment resources; Noto CJK is available under SIL OFL. This package does not ship font binaries or proprietary artwork.

The original glue scripts, documentation and synthetic example in this package are available under the included MIT `LICENSE.txt`; third-party files keep their upstream terms. Source materials supplied at runtime keep their own rights and should not be published merely because an output was generated.

## What the added checks do and do not establish

The intended added capability is a reliable bridge between original table cells, editable SVG IDs, saved numerical geometry and scoped modifications. General plotting libraries already supply excellent rendering and style controls. This Skill adds an Agent-facing evidence workflow and deterministic checks around those libraries; a static geometry pass alone does not prove scientific correctness or an improvement over a baseline Agent. The official platform, not this document, provides three-case comparative scores. Local engineering checks must be labeled synthetic and reported separately.
