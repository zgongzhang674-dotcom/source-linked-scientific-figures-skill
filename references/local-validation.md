# Local validation and upstream comparison

Date: 2026-12-11. **Synthetic engineering checks only; not official cases, baseline Agents or benchmark scores.**

Run `python tests/selftest.py --out /tmp/figure-selftest` to generate the toy inputs and real artifacts independently. The suite uses the installed Skill files and checks actual saved SVG/PDF/PNG, edited originals and reproduction. No generated formal answers are shipped.

Latest observed local result: **28/28 checks passed** on Python 3.12.3, Matplotlib 3.11.2, CairoSVG 2.9.1 and Poppler 24.02.0. Tested Python package versions are in `requirements-tested.txt`. Chinese labels used an installed Noto Sans CJK font; SVG requires compatible fonts on the editing machine and PDF font embedding was inspected.

Version 1.1 additionally passed **14/14** checks in `tests/advanced_test.py`: externally supplied line coordinates, named colors, marker/legend consistency, transparency, missing-record/overlay detection, provenance requirements, horizontal symmetric/asymmetric errors, invalid horizontal uncertainty semantics, clipping and log-domain rejection. Legend glyph comparison normalizes marker scale, and visible style overrides are inspected instead of confusing hidden SVG definitions with painted symbols. The core box test also checks explicit x limits. See [real-work comparison](real-work-comparison.md) for the inspected published figures, the actual source-table checks, and the distinction between qualitative comparison and exact numerical reproduction.

| Check | Observed result |
| --- | --- |
| grouped_bar | pass |
| line_sorted_with_intervals | pass |
| log_scatter | pass |
| vector_heatmap | pass |
| supplied_box_summaries | pass |
| cjk_labels_pdf_fonts | pass |
| four_panel_layout | pass |
| explicit_unit_conversion | pass |
| negative_bar_zero_baseline | pass |
| reject_missing_column | pass |
| reject_unknown_error_semantics | pass |
| reject_clipped_uncertainty | pass |
| reject_unexplained_conversion | pass |
| reject_nonpositive_log_range | pass |
| reject_unexplained_selection | pass |
| reject_nonfinite | pass |
| reject_duplicate_category | pass |
| reject_negative_uncertainty | pass |
| detect_saved_bar_movement | pass |
| detect_distorted_svg_path | pass |
| detect_changed_uncertainty_endpoint | pass |
| detect_changed_legend | pass |
| detect_color_series_mismatch | pass |
| detect_source_data_change | pass |
| detect_forged_map_value | pass |
| source_preserving_edit | pass |
| reject_stale_edit | pass |
| standalone_reproduction | pass |

An Agent inspected actual PDF-rendered previews of the English example, Chinese labels, four-panel chart and preserved-source edit. Chinese glyphs were readable, axis/legend assignments agreed with the supplied toy tables, panels had no apparent clipping or overlap, and the edited diagram retained its relation/shape structure. This is not a claim of human approval or of validated scientific meaning on official cases.

Two real issues were fixed before this result: Matplotlib's colorbar rasterization was disabled for a fully vector heatmap; the audit was strengthened from rectangle bounds to all four corners and edge order so a skewed corner cannot pass just by retaining the outer bounds. Source, color, legend, error-endpoint, geometry and map mutations are detected. A stale edit is rejected before source mutation. The same-environment standalone replay produced byte-identical SVG and identical mark mappings.

## Comparison with directly using established tools

A separate local script drew the same four supplied bar values using Matplotlib + SciencePlots (`science`, `no-latex`), with the same 160 x 100 mm dimensions, 300 DPI and editable SVG text enabled. Both routes used CairoSVG for PDF/PNG. Both produced the correct bar values, editable text, requested dimensions/DPI and embedded PDF fonts. The direct library script retained its source code. These mature tools already solve rendering well.

| Capability in the measured workflows | Direct plotting script | This Skill |
| --- | --- | --- |
| Supplied values, editable text, actual SVG/PDF/PNG | pass | pass |
| Programmatic row/column to mark map | not added by the direct script | 4 marks, 20 reverse cell keys |
| Reopen saved SVG and audit geometry against cells | not added by the direct script | included and tested |
| Preconditioned edit with original bytes and change record | not added by the direct script | included and tested |

This comparison identifies what the integration layer supplies; it does not imply Matplotlib cannot implement the same features. No timing speedup, quality score or LLM reasoning gain is claimed. Vega-Lite, RAWGraphs, svgutils and ReproFig informed the design but were not experimentally ranked. Scientific interpretation, statistical validity, arbitrary annotation collisions, Office editing, CMYK/ICC compliance and exact journal rules remain case-specific work for the Agent and actual environment. Three-case performance and relative gains can only be determined by the official platform.
