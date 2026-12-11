# Chart specification and edit interface

The spec is a JSON file, not a general-purpose programming language. Paths resolve relative to the spec. The provided `examples/example.json` and `measurements.csv` demonstrate a complete invocation with synthetic values. For official work build a spec from the actual case materials.

## Chart spec

Top level:

| Field | Meaning |
| --- | --- |
| `case_id` | Actual original identifier (example uses a synthetic identifier) |
| `sources` | List of `{id,path,description?,sheet?,encoding?,delimiter?,key?,upstream_evidence?}` |
| `panels` | Ordered panel objects described below |
| `width_mm`, `height_mm`, `dpi` | Exact physical size and raster resolution; defaults 180,110,300 |
| `columns` | Grid columns; default up to 2 |
| `title`, `caption` | Source-appropriate figure text; caption may document errors/n/statistics |
| `font_family`, `font_size` | Requested font and size; default tested sans-serif selection and 9 pt |
| `transparent` | Boolean; default white background |

Source formats: CSV/TSV with one header row; XLSX with one explicit worksheet when multiple exist; JSON list of row objects, optionally beneath a `key`. Every data row must have the same columns. XLSX formula values must have a valid cached result; missing values are refused, not evaluated or guessed. PDF-derived tables should be transcribed or extracted into a table with `upstream_evidence` identifying source PDF hash, page/table and manual confirmation status. Record every extraction uncertainty. Do not replace original evidence with the derived table alone.

Panel required fields: `id` (letter followed by letters/digits/dot/dash/underscore), `kind`, `source`, `x`, `y`, `x_label`, `y_label`. Labels include units from the source; a dimensionless quantity can say so explicitly. Stable mark ID is `mark-<panel-id>-r<original-record-number>`.

Common optional fields: `title`, `group`, `group_order`, `category_order`, `colors` (group-name to color dictionary), `records` (1-based data record numbers, requires `selection_reason`), `x_rotation`, `show_values`, `value_format`, `legend_location`, `x_limits`, `y_limits`, `x_scale`/`y_scale` (`linear` or `log`). `y_multiplier` must be positive and requires `transformation_reason` when not 1; this is explicit unit conversion, not inference. Arbitrary transforms should be performed transparently upstream with recorded source bindings. Cropping data or color ranges requires a task-supported `clipping_reason` and still needs scientific review.

- `bar`: `x` categorical, `y` numerical; group values are dodged in stable order. One row per category/group. Bars include zero, and logarithmic bars are refused.
- `line` / `scatter`: `x` and `y` numerical; `group` separates series. Lines sort each series by numeric x while retaining original row IDs; duplicate x in a series is refused. A scatter can contain repeated x.
- Uncertainty for those three kinds: `error` is a nonnegative symmetric magnitude; alternatively `error_low` and `error_high` are absolute lower/upper endpoints. Always supply `error_kind` (e.g. the source's SD, SEM or 95% CI). Both interval endpoints must bracket y. `n` identifies a source sample-size column; the Agent must make the caption consistent with it.
- `heatmap`: `x`,`y` are column/row categories; add `value` (numeric field), optional `row_order`,`vmin`,`vmax`,`cmap`,`color_label`. Cells are individual editable vector rectangles. No missing cell is imputed; inspect the intended table completeness. Color mapping is checked against supplied values.
- `box`: `x` categorical, `y` is a reference value column, plus `box` mapping with exactly `q1`, `med`, `q3`, `whislo`, `whishi` to source columns. Renders supplied statistics with Matplotlib `bxp`. It does not derive quartiles, infer sample sizes, or fabricate outliers. If the task needs raw points/outliers, add them from real source data with provenance using an adapted plotting script.

Example box map:

```json
{"box":{"q1":"q25","med":"median","q3":"q75","whislo":"lower_whisker","whishi":"upper_whisker"}}
```

The chart generator emits editable sources and checks, not the case's final `result.json`. The Agent must retain and complete the original case-specific contract and add actual source/semantic review. Missing fonts, scientific ambiguity, complex annotation overlays and target-journal constraints cannot be decided from numeric geometry alone.

## SVG edits

First read and render the original. Compute its SHA256 (`python -c`/`sha256sum`) and inspect existing IDs, current properties and leaf text. Build a patch from observed values:

```json
{
  "source_sha256": "<actual SHA256 of original.svg>",
  "operations": [
    {"id":"axis-unit","op":"text","old":"Signal","new":"Signal (a.u.)","reason":"Apply supplied unit","source_locator":"task.md, unit instruction"},
    {"id":"curve-a","op":"style","property":"stroke","old":"#777777","new":"#0072b2","reason":"Apply requested palette","source_locator":"style workorder, series A"}
  ]
}
```

`attribute` edits use `attribute` in place of `property`. A null old value explicitly means the property must be absent. IDs/hrefs and active attributes are refused. Compound text uses leaf tspan targets to preserve structure. If the change moves a geometric mark or alters data, update its evidence and rerun numeric/scientific checks; a successful patch is not proof of semantic preservation. Edits with stale hashes or old values fail before altering the source. Original source is never overwritten intentionally; always use a distinct output directory.

## Audit interpretation

`source-manifest.json` records original and snapshotted files/hashes. `source-map.json` has forward per-mark mappings and a reverse `source:record:column -> [mark IDs]` index. `audit.py` reopens raw snapshots, checks hashes, compares values, derives coordinate positions from axis transforms and reads final SVG geometry, series colors, legend order and line connections. No plotting code is executed during the audit. Supplied box medians/quartiles/whisker caps are also compared. Unsupported arbitrary transforms are flagged.

`export-checks.json` measures saved PNG size/DPI/mode and PDF dimensions/fonts/text; it records a real PDF preview when Poppler is available. `validation.json` includes geometry checks, missing glyphs and basic canvas overflow. These do not catch every annotation collision or validate scientific reasoning; inspect final files and record the Agent's actual review separately.
