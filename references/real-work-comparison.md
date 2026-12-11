# Real scientific figure comparison informing version 1.1

These are independent development checks, not formal challenge cases, official deductions, or a measured baseline-Agent gain. No pre-generated research figures or formal answers are shipped.

## Concrete references inspected

- [Horst, Hill and Gorman (2022), The R Journal](https://journal.r-project.org/articles/RJ-2022-020/): actual PDF page 6, Figure 4, pooled and species-specific penguin bill measurements with fitted trends. The HTML figure numbering differs; use the inspected PDF locator.
- [palmerpenguins plotting examples](https://allisonhorst.github.io/palmerpenguins/articles/examples.html): actual mass/flipper scatterplot and its public ggplot2 recipe, including marker/color grouping, alpha, descriptive legend and the two omitted missing records.
- [Gorman, Williams and Fraser (2014), PLOS ONE](https://doi.org/10.1371/journal.pone.0090081): actual PDF page 8, Figure 3 and caption, which display both horizontal and vertical standard errors; page 10, Table 4, which supplies model-averaged coefficients and unconditional standard errors. A plotted coefficient is not the mean isotope signature shown in Figure 3.

## Observed gaps and changes

The initial local scatterplots preserved source measurements but omitted the reference's fitted trend layer, used fixed marker assignment/opaque points, and offered only vertical errors. Version 1.1 adds source-supplied line overlays, marker/alpha configuration, legend titles/outside placement, and independently checked horizontal uncertainties. An actual figure comparison, including the primary biological paper, motivated the second pass rather than relying on successful code execution alone.

The independent penguin check used the real CC0 CSV at [immutable commit 8957207b](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins.csv), SHA256 `f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93`. It retained 342 complete observations and explicitly excluded original data records 4 and 272. The two-panel view contains 684 marks from the same 342 observations, not 684 independent samples. Four fitted line layers came from an external reproduction of the public `lm(y ~ x)` recipe; least-squares and the covariance formula agreed to 1e-10. These are recomputed recipe results, not author-provided fitted coefficients, and the Skill itself does not fit models.

A separate two-axis uncertainty check transcribed three Chinstrap coefficient rows from the actual Table 4 image. It plotted the source's rounded estimates and both supplied standard errors without estimating new statistics. Comparison with Figure 3 is qualitative for uncertainty encoding and layout: the underlying statistical quantities differ. It is not a numerical reconstruction of Figure 3 or a verification of the paper's biological conclusions.

## Remaining boundaries

The upstream ggplot2 workflow already publishes reproducible code. The integration's contribution is source-cell/line linkage, saved-artifact checks, and preconditioned editing, not an assertion that upstream tools lack reproducibility. No aesthetic score, speedup, biological validity gain, color-vision certification, or CMYK/ICC/journal compliance is established by these examples. Exact typography, captions, statistical meaning and final physical-size review remain specific to the user's workorder. Missing scientific evidence must remain explicitly unresolved.
