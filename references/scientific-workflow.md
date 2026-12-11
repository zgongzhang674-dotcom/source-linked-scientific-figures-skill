# Evidence-grounded diagrams and source-preserving editing

## Paper/material to figure

Read the workorder first: scientific question, intended comparison, mandatory entities, relations, numerical data, original figure, deliverable formats and dimensions. Read actual paper pages and captions, including qualifying sentences. A quoted sentence alone is not a mechanism diagram. Write a compact evidence table with `element_id`, `type`, `claim_or_value`, `source_path`, `sha256`, `locator`, `certainty` and `notes`. For an edge add `from`, `to`, `relation` and `direction_evidence`. Do not confuse the row number of extracted text with a PDF page locator.

For biological mechanisms identify compartments, entity type (gene/protein/complex/metabolite), localization, conditions, direct versus indirect actions, transport and experimental perturbation. An increase after knockdown does not automatically imply direct binding. If direction is uncertain, choose an explicitly labeled association or leave the relation unresolved. Never turn a correlation into an activation arrow. Keep species-specific capitalization, isoforms, subscripts and modification states from the source.

Layout should follow the supported logic: compartments behind entities; relation paths routed between the corresponding entities; labels and legend above paths; activation arrowheads and inhibitory T-bars distinct; transport crosses the specified boundary. Use a consistent reading direction unless feedback loops require otherwise. Indirect/uncertain links must have an explained visual distinction. Save a legend and a short caption explaining context and visual conventions.

Native SVG is an editable source. Set physical width/height plus viewBox. Use groups such as `compartments`, `relations`, `entities`, `labels`, `legend`; assign unique meaningful IDs. Keep labels as `<text>`/`<tspan>` and arrows as separate paths with markers. Record each meaningful node and edge in the evidence table. Self-loops, parallel edges and crossings need explicit routing; avoid arrowheads hidden inside nodes. Mathematical labels may require formatted tspans, but plain entity names should remain editable text.

Render the exact final SVG to PDF/PNG with `export_svg.py` or an available standards-capable renderer. Inspect the previews at actual publication scale, then audit each edge against its evidence. Do not report that successful rendering validates the mechanism.

## Editing workflow

1. Save exact original bytes/hash and a real original preview. Inspect structure, IDs, existing styles, embedded images, fonts, scale/units and data links. Identify changes requested by the workorder; retain unaffected content.
2. Prefer the original editable file to a raster/PDF derivative. For SVG, use XML with namespaces; preserve definitions and local fragment references. Target exact IDs and expected old values. Do not use global regex text replacement. The bundled editor records a canonical tree diff including elements without IDs.
3. For scientific content edits require a source locator and explain the changed meaning. For style edits compare all original data/geometry, labels and relation endpoints. If a style command unintentionally changes a panel position, inspect and fix it.
4. Re-render and compare before/after. Check text clipping, symbol substitutions, arrow direction, layers, exported physical dimensions and fonts. Retain `original.svg`, `figure.svg`, the patch and change report. If prior source-map metadata exists, retain it and update affected entries; do not let the rendered figure disagree with an old map.

For editable Office inputs, prefer python-pptx/openpyxl or available application APIs on the original package. Inspect OOXML relationships and tables/charts before editing; a picture-only slide is not an editable mechanism. Export with the actual Office/LibreOffice renderer and inspect the PDF/PNG. Preserve theme/template/master and unaffected shapes. If a renderer is unavailable, report `preview_unavailable` and still save the editable artifact; do not fabricate a screenshot.

For an input raster/PDF with no original vectors, distinguish faithful preserved-source annotation from reconstructed graphics. Annotating a raster does not make its internal objects editable. Manual reconstruction must carry `reconstructed=true`, approximation/uncertainty and the unchanged original; do not estimate exact numerical values from pixels when a source data table is available.

## Contract completion

The runtime's original `output_contract` decides keys and nesting. Populate it from actual files and measured checks; do not copy this documentation as a result. Add sources/change/uncertainty information only in compatible fields or supplemental linked files. Preserve the case ID. Use honest partial status for unsupported requirements; identify what's missing and why. A review by the Agent is not human approval.
