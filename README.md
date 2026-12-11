# Source-linked scientific figures

A callable Skill for generating and editing scientific figures from actual source material. Entry point: `SKILL.md`. Version: 1.2.0. Shipped examples are **synthetic interface demonstration data**, not formal challenge cases or claimed research results.

## Install and run

Use Python 3.10+ and available scientific tools. If dependencies are absent:

```bash
python -m pip install -r requirements.txt
```

CairoSVG needs system Cairo (Debian/Ubuntu: `libcairo2`). For independent PDF previews and font inspection use Poppler (`poppler-utils`). For Chinese labels install an appropriate font, e.g. Noto CJK (`fonts-noto-cjk`, SIL OFL). These are environment dependencies, not private author files. No API key, remote rendering service or network is needed at figure-generation time once dependencies are available. `openpyxl` is needed only for XLSX, not CSV/TSV/JSON. Supplied SciencePlots styles avoid a runtime dependency on that package or LaTeX.

Minimal example from any working directory:

```bash
python /path/to/skill/scripts/figure.py /path/to/skill/examples/example.json --out /tmp/example-figure
python /path/to/skill/scripts/audit.py /tmp/example-figure
```

Expected **example** outputs: `figure.svg` (editable labels and per-mark IDs), `figure.pdf`, `figure.png`, `spec.json`, `source-map.json`, `sources/`, `validation.json`, `export-checks.json`, and `reproduce.py` with bundled helpers/styles for offline reruns. These output files are generated during use, not shipped as answers. `audit.py` returns nonzero on detected numeric/geometry/hash errors. Font/layout/export limitations appear in reports and must be resolved or disclosed.

To reproduce a delivered figure, use `python /path/to/output/reproduce.py --out /tmp/reproduced` in an environment with these dependencies. Both source tables and the spec are local to the output directory. Export nondeterminism from third-party font/renderer versions is recorded; semantic equality is more useful than raw PDF byte equality. No pickle or serialized executable input is used.

For an existing SVG:

```bash
python scripts/svg_edit.py original.svg edits.json --out /tmp/edited --dpi 300
```

For a manually authored evidence-grounded diagram:

```bash
python scripts/export_svg.py diagram.svg --out /tmp/diagram --dpi 300
```

For explicit evidence-linked entities, relations, compartments and layout, run `python scripts/diagram.py examples/diagram.json --out /tmp/diagram-example`. Read [diagram specification](references/diagram-specification.md); the helper includes editable sub/superscripts, source snapshots, actual exports and standalone replay. It does not infer mechanisms or implement all SBGN notation. For edits of real SVG children and companion maps, see [edit/replay workflow](references/edit-reproduction.md). Evidence attachments and edited-figure replay retain declared materials; the Agent must still identify needed context and disclose missing upstream evidence.

Read `references/specification.md` for configuration and patch examples, and `references/scientific-workflow.md` for paper-grounded diagrams, complex edits and non-chart cases. Exports use RGB/RGBA, not certified CMYK. When a task requires a journal-specific ICC profile, embedding all SVG fonts, EPS, TIFF or native editable Office, adapt the workflow to the actual requested format and report actual checks. Do not rename an extension as a conversion.

## Method and failure handling

The source table is read programmatically. Stable mark IDs link to original row/column locators and snapshots. Units are explicit in labels; any numerical unit multiplier requires an explanation. Values and SVG geometry are checked independently after saving. Editable text survives by setting `svg.fonttype=none`; SVG portability depends on compatible installed fonts. Font coverage is inspected and font paths/hashes are recorded. A real rendered PNG and PDF accompany the source. Errors never turn into invented rows or statistical values.

The editor uses an original hash and expected old values to detect stale edits, preserves original bytes and records exact changed elements. It is designed for scoped text/style/attribute edits; compound scientific restructuring needs an Agent-authored patch plus an explicit evidence review.

Scripts deliberately refuse missing columns, nonfinite values, negative uncertainty magnitudes, duplicate categorical marks, invalid supplied box summaries, unsafe truncation/log inputs and unsupported chart types. They save a failure record and return nonzero. Source-document ambiguity remains the Agent's responsibility. Supported table geometry checks do not prove biological claims, validity of statistical methods, accessibility under every vision condition, or absence of every possible overlap.

## Local checks

Run `python tests/selftest.py --out /tmp/figure-selftest` to generate synthetic test inputs and inspect actual artifacts. The source-controlled suite covers supported chart types, Chinese labels, original-source edits, stale preconditions, corrupted geometry and metadata, and standalone reproduction. See [local validation](references/local-validation.md) for the observed results and the comparison with direct Matplotlib + SciencePlots. These checks do not estimate official Agent scores.

Run `python tests/advanced_test.py --out /tmp/figure-layer-tests` for supplied line layers, named colors, marker/legend consistency, transparency, horizontal uncertainties, omitted-record detection and invalid-input handling. Version 1.1 adds these checks and plotting options without performing statistical estimation. See [real-work comparison](references/real-work-comparison.md) for the scientific figures that motivated the changes and the limits of that comparison.

Run `python tests/workflow_test.py --out /tmp/figure-workflow-tests` for the v1.2 diagram, real-child edit, attachment, saved-label and edited-figure replay checks. The observed 28 core + 14 layer + 26 workflow checks are synthetic engineering validation, not an official score or a baseline Agent experiment. Real paper and independent invocation evidence is described in [v1.2 validation](references/v12-validation.md).

To reproduce the component comparison after running the self-test: `python tests/compare_upstream.py --selftest-output /tmp/figure-selftest --out /tmp/upstream-comparison`. It uses the same vendored upstream style files; no extra package or service is required.

## Challenge packaging

The Skill folder contains only UTF-8 text resources. Do not place generated images, personal inputs, credentials, formal outputs or environments here. Formal runs read `/input/case.json` and its materials; write real results to `/app/output`, preserving all original output-contract fields. This package contains no official cases, whiteboards or benchmark scores.

Open-source reuse, attribution and licenses are documented in `references/credits.md`; vendored SciencePlots files retain their upstream MIT license. The local validation record is an engineering smoke/regression check only, not a baseline-versus-Skill study.
