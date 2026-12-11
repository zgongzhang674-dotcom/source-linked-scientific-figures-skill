---
name: source-linked-scientific-figures
description: Create or edit scientific data charts and evidence-grounded diagrams from actual source materials, retaining editable SVG, source-to-mark mappings, versioned edits, and checked PDF/PNG exports. Use for publication figures, chart restyling, annotation audits, or source-preserving figure edits.
---

# Source-linked scientific figures

Make the requested real figure, not just a proposal or script. Start from the supplied data and primary materials; a filename or domain label is not evidence. Reuse the bundled Matplotlib/SciencePlots workflow for supported charts; use native editable SVG for diagrams and targeted edits. Helpers automate mechanical checks, not scientific interpretation.

## Start and preserve the contract

1. Read `/input/case.json`, the actual `task.md`, and any available `environment/resources.yaml`. List and inspect actual input files, including source papers, tables, original editable artwork, templates and notes. The case's explicit requirements take priority over this skill's defaults. Do not guess the contents of missing files or search for hidden tests.
2. Extract `case_id` and **every original `output_contract` field**, including nested structures and required artifact names. Prepare `/app/output/result.json` early with those fields, honest partial status, missing items and uncertainties. Fill it incrementally; do not replace the contract with a generic schema or leave placeholder claims of success.
3. Work in `/app/work`; deliver actual artifacts in `/app/output`. Resolve this skill directory from the loaded `SKILL.md` (normally `/skills/weekly-skill`). Run `python <skill>/scripts/figure.py --help` for the chart interface. Reuse preinstalled tools. See [README](README.md) for dependencies; do not spend the case budget rebuilding an environment unnecessarily.
4. Separate three states: **missing material**, **unresolved scientific interpretation**, and **execution failure**. Each must identify the affected deliverable. Produce the supported parts first. Budget: aim for first editable artifact by 300 s, first exports by 500 s, then scientific and visual review, final contract check before 900 s. Adapt to actual time remaining.

## Read sources before deciding the graphic

Create a concise source ledger: file/version/hash; table sheet/row/field or paper page/figure/caption; exact value or supported statement; intended figure element. Preserve entity spelling, gene/protein distinction, species, compartments, units, experimental groups and intervention direction.

For a PDF, extract text **and render relevant pages**: columns, subscripts, arrows, tables and captions can be lost in extraction. OCR only when needed and label its uncertainty. If the task cites an original figure, inspect that figure and its caption together. Primary biological source material controls the interpretation even when an input's domain tag is wrong. Keep observational associations distinct from causal activation, inhibition, transport and binding; read [scientific-workflow](references/scientific-workflow.md) for diagram/edit tasks.

For a table, inspect headers, data types, sample identifiers, units, missingness and the meaning of uncertainty columns. Do not invent values, impute missing numbers, silently aggregate rows, choose a new statistical test, calculate new p-values, or relabel SD as SEM. A supplied significance label or sample size needs a source locator. If a requested box plot has only precomputed statistics, use those statistics with `bxp`; do not invent raw replicates.

## Build the requested artifact

### Data chart / multipanel chart

Use `scripts/figure.py` with a JSON spec (see [specification](references/specification.md)). This wraps Matplotlib, applies vendored SciencePlots styles, preserves text in SVG, snapshots source files, creates stable IDs for marks, and records source row/field plus transformations. Supports grouped bars, line/scatter with supplied uncertainty on both numerical axes, heatmap cells, precomputed box summaries, and source-supplied line overlays. It does not infer a scientific mapping. The Agent must choose the correct fields and labels from evidence.

If the reference figure contains fitted curves or other statistical layers, retain them using supplied result tables and explicit `source_locator`/`method_note` entries. Keep original observations distinct from fitted coordinates. The helper does not fit models. If reproducing a published method is explicitly part of the task, retain its analysis code, raw-data hash, exact method and resulting table; otherwise report missing statistical results rather than substituting a new analysis. Inspect the original caption for uncertainty on **both** axes; do not silently omit horizontal errors. Choose marker shape, alpha, legend title and outside placement from the actual figure/template, and compare the final rendered figure at its target physical size.

```bash
python <skill>/scripts/figure.py /app/work/figure-spec.json --out /app/output/figure01
python <skill>/scripts/audit.py /app/output/figure01
```

Set exact required dimensions, units, DPI, panel arrangement, scale and labels in the spec. Defaults are examples, not journal certification. Keep bars at a zero baseline; make log scales explicit and reject nonpositive log data. Do not crop meaningful data or error bars without recording a task-authorized range. Use stable category-to-color mappings and redundant marker/line patterns. For an unsupported chart, adapt the plotting script while retaining source snapshots, stable IDs, editable text and mapping records; do not force data into a supported but scientifically wrong chart.

### Edit an existing figure

Inspect the existing source and render it before editing. Preserve original bytes as a separate artifact and record their SHA256. Keep existing nodes, definitions, IDs, data, layer order and layout wherever unrelated to the requested change. Use `scripts/svg_edit.py` for exact-ID, old-value-checked SVG text/style/attribute patches. It supports a unique un-IDed child of an identified group and creates replay of the actual edit. For mapped charts/diagrams use `--bundle` and explicit companion JSON updates, then rerun the audit; read [edit and reproduction](references/edit-reproduction.md). Do not replace an original with a lookalike, turn all text into paths, or flatten editable diagrams into one image. Geometric/data edits require updated evidence and scientific checks.

For PPTX/DOCX edit the original package using available native tools, preserve unaffected content and render an actual PDF/PNG preview. Do not call an SVG inside a slide an editable Office chart if individual elements cannot be edited. When only a raster exists, retain it; clearly label any traced reconstruction and unverified measurements. See [scientific-workflow](references/scientific-workflow.md).

### Mechanism or process diagram

Read the primary evidence and draw only supported entities and relations. A diagram should explain the scientific mechanism or workflow, not merely display quotations. Use `scripts/diagram.py` for explicit evidence-linked nodes/relations/layout; read [diagram specification](references/diagram-specification.md). It produces layered editable SVG, actual PDF/PNG, copied sources, structural checks and standalone reproduction. It does not infer mechanisms or certify SBGN compliance. Use native SVG for unsupported notation and render with `scripts/export_svg.py`. For source editing use the original as the base. See [scientific-workflow](references/scientific-workflow.md) for evidence and layout checks.

## Validate the real files

Include actual needed workorders, papers and approved analysis evidence with `attachments` (see [evidence packaging](references/edit-reproduction.md)); check that delivered source locators resolve to real files. After an edit, replay the edited figure into a fresh directory, not only the pre-edit generator.

Perform all six checks on the **final saved artifacts**:

- Scientific entities: correct names, qualifiers, species and source-backed meaning.
- Spatial/relational semantics: panel correspondence, containment, arrow direction/type, scale and time order.
- Data encoding: independently reopen source cells; check mark values, extrema, unit conversions, errors, legend colors and annotations. `audit.py` checks source hashes/cells, expected record coverage, saved SVG geometry for bars/points/horizontal and vertical error stems/heatmap cells/box summaries, supplied line coordinates, and legend symbol consistency; it is not a scientific truth oracle.
- Labels: units and axis multipliers, ticks, series order, uncertainty definition, sample size and significance provenance. Check glyph coverage and missing-font warnings. Do not declare uncertainty a confidence interval unless the source says so.
- Editability: parse final SVG, retain text and IDs; open or inspect native Office objects. A vector extension alone does not establish editability.
- Exports: inspect actual dimensions/pixels/DPI/color mode/fonts and view actual rendered PNG/PDF. Check cropping, overlaps, arrowheads, small text and Chinese characters at target size. Read export reports; fix errors and render again. Font checks do not replace visual inspection. CMYK/ICC or font-embedding requirements need actual conversion/inspection; report unmet requirements explicitly.

Save the source, its data/spec, reproduction script/command, source mappings, source hashes, original/edited copies, change records, export parameters and validation reports. `result.json` must retain `case_id` and every original contract field, link actual paths, and include status, sources, uncertainty and changes. Do not claim human confirmation unless it occurred. Reopen JSON and verify every referenced artifact exists. Include useful partial files even when final JSON or some exports fail.

## Reuse and limits

This skill builds on Matplotlib, SciencePlots and CairoSVG; its explicit mapping design is informed by Vega-Lite, and preservation workflow by RAWGraphs/svgutils. See [credits](references/credits.md) for sources, licenses and precise reuse. The extra contribution is the connection between original source cells, stable SVG IDs, independent saved-geometry checks, and preconditioned edits. No local example establishes official score or gain. The platform supplies the three formal cases, comparisons and measurements; never fabricate them.
