# Preserve and reproduce an edited SVG

Inspect/render the actual original. Each patch needs original SHA256, exact old values, reasons and source locators. The editor records changed element paths and preserves all untargeted node content/IDs/geometry/structure. It does not redraw a lookalike or refit data.

Real SVGs often give IDs to groups but not their children. Use an existing parent ID plus a unique relative `selector`: `./s:text`, `./s:tspan`, `.//s:tspan`, `.//s:use`, `./s:path`, or `./s:rect`. Ambiguous selectors fail; inspect the XML rather than guessing generated IDs or selecting the first match. The rectangle selector also supports an identified diagram region's un-IDed background; original IDs need not be changed.

```json
{"source_sha256":"<actual hash>","operations":[
 {"id":"observed-title-group","selector":"./s:text","op":"text","old":"Original title","new":"Requested title","reason":"Apply requested wording","source_locator":"workorder.txt, title request"}
]}
```

Run `python scripts/svg_edit.py original.svg edits.json --out NEW_OUTPUT --dpi 300`. It writes original/edited SVG, actual before/after PDF/PNG, change records, `edit-package.json`, and executable replay. `python NEW_OUTPUT/reproduce.py --out ANOTHER_DIRECTORY` applies the retained patch to original bytes and checks the resulting SVG hash. It reproduces the edit rather than rerunning an old drawing spec that loses it. Use directories outside the input bundle. Set patch `transparent:true` when appropriate to preserve intended transparency explicitly.

## Mapped chart/diagram bundles

Pass `--bundle INPUT_DIRECTORY` when a source map/spec exists. Supported manifests and their source snapshots are retained as original evidence and current companion files. Add `retain_files: ["relative-file",...]` for other essential context such as a workorder or approved analysis record. Missing/nonlocal files fail. A filename in prose alone does not mean evidence was bundled.

Declare companion JSON changes with fingerprints and old-value checks:

```json
{"json_updates":[{"file":"spec.json","sha256":"<original spec hash>","updates":[
 {"pointer":"/panels/0/title","old":"Original title","new":"Requested title","reason":"Same change as the SVG"}
]}]}
```

Pointers address existing fields; array indices are zero-based, `~1`/`~0` escape slash/tilde. Update matching panel specs and changed appearance entries in `source-map.json` too. For colors, patch all affected marks/lines/error stems and the legend. Inspect shared definitions as well as visible `<use>` instances; changing one shared definition must not affect unrelated groups. Keep numerical coordinates intact for style-only work. Changed numerical/relational meaning requires primary evidence. Diagrams use `diagram-spec.json` and `diagram-map.json`.

Known spec fingerprints are refreshed; the existing chart/diagram audit runs against the edited files and fails on inconsistency. Useful partial files may remain after failure, but completion must not be claimed. Original bundle snapshots and JSON preconditions make replay reviewable. Without a supported source map, replay/preservation checks do not establish numerical or scientific validity.

## Bundle actual evidence at generation time

Add `attachments:[{id,path,role,locator}]` to chart/diagram specs for workorders, papers, approved analysis records/code or other context. Files are copied into `evidence/`, hashed in `evidence-manifest.json`, and checked for presence/integrity. Human-readable locators should refer to the delivered copies. Attachments are evidence, not executed code. This does not discover missing context automatically: include needed files explicitly.
