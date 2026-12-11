"""Honest local component comparison, not platform baseline-Agent measurement."""
from pathlib import Path
import csv
import json
import sys
import time

import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--selftest-output',required=True,help='Output directory from tests/selftest.py')
parser.add_argument('--out',required=True,help='Directory for direct upstream exports and comparison report')
args=parser.parse_args()
SKILL=Path(__file__).resolve().parents[1]
TEST=Path(args.selftest_output).resolve()
OUT=Path(args.out).resolve()
OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(SKILL/'scripts'))
from common import dump,read_json,sha
from export_svg import render,parse_svg,NS
from audit import audit
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

source=SKILL/'examples/measurements.csv'
with source.open(newline='') as f:
    records=list(csv.DictReader(f))
start=time.perf_counter()
plt.style.use([str(SKILL/'styles/science.mplstyle.txt'),str(SKILL/'styles/no-latex.mplstyle.txt')])
plt.rcParams.update({'svg.fonttype':'none','pdf.fonttype':42,'font.family':'DejaVu Sans','font.size':9,'savefig.bbox':None,'axes.formatter.use_mathtext':False})
fig,ax=plt.subplots(figsize=(160/25.4,100/25.4),layout='constrained')
groups=['Series A','Series B'];categories=['Control','Treatment']
for gi,g in enumerate(groups):
    rows=[r for r in records if r['group']==g]
    x=[categories.index(r['condition'])+(gi-.5)*.4 for r in rows]
    bars=ax.bar(x,[float(r['value']) for r in rows],width=.36,yerr=[float(r['sd']) for r in rows],capsize=3,
                color=['#0072B2','#D55E00'][gi],label=g)
    for b,r in zip(bars,rows):
        assert b.get_height()==float(r['value'])
ax.set_xticks(range(2),categories)
ax.set(xlabel='Condition',ylabel='Signal (a.u.)',ylim=(0,28.56),title='Synthetic demonstration')
ax.legend(frameon=False)
fig.savefig(OUT/'figure.svg',metadata={'Date':None},bbox_inches=None)
plt.close(fig)
baseline=render(OUT/'figure.svg',OUT,300)
baseline_seconds=time.perf_counter()-start
skill=read_json(TEST/'bar/export-checks.json')
skill_map=read_json(TEST/'bar/source-map.json')
skill_audit=audit(TEST/'bar')
report={
 'type':'synthetic component comparison, not an LLM/official benchmark',
 'source_sha256':sha(source),'conditions':'same CSV; same SciencePlots base; same dimensions 160 x 100 mm; 300 DPI; editable SVG text enabled for both; CairoSVG PDF/PNG export for both',
 'direct_matplotlib_scienceplots':{'correct_supplied_bar_heights':True,'editable_text_nodes':baseline['svg']['editable_text_nodes'],'png_size_dpi_ok':baseline['png']['pixel_size_ok'] and baseline['png']['dpi_ok'],'pdf_dimensions_fonts_ok':baseline['pdf']['dimensions_ok'] and baseline['pdf']['all_fonts_embedded'],'source_code_retained':'tests/compare_upstream.py','automatic_row_column_map':False,'automatic_independent_geometry_audit':False,'source_preserving_patch_helper':False,'local_elapsed_s':round(baseline_seconds,3)},
 'skill':{'correct_supplied_bar_heights':skill_audit['passed'],'editable_text_nodes':skill['svg']['editable_text_nodes'],'png_size_dpi_ok':skill['png']['pixel_size_ok'] and skill['png']['dpi_ok'],'pdf_dimensions_fonts_ok':skill['pdf']['dimensions_ok'] and skill['pdf']['all_fonts_embedded'],'source_code_retained':'reproduce.py and reproduce-support','mapped_marks':len(skill_map['marks']),'reverse_source_cell_keys':len(skill_map['source_to_marks']),'automatic_row_column_map':True,'automatic_independent_geometry_audit':True,'source_preserving_patch_helper':True},
 'interpretation':'Both reuse mature libraries and produce valid editable exports. The added layer supplies provenance and mechanical consistency checks; it does not establish superior scientific reasoning or formal quality/efficiency gains. Direct Matplotlib can be extended to add these capabilities too.',
 'limitations':['No official cases or native baseline Agent available locally','No claimed score','The elapsed time is a local observation, not a controlled speedup estimate','Vega-Lite/RAWGraphs/svgutils/ReproFig were researched as designs, not experimentally ranked']}
dump(OUT/'comparison.json',report)
print(json.dumps(report,ensure_ascii=False,indent=2))
