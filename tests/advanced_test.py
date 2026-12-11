"""Synthetic layer and post-save integrity regressions; not official scores."""
import argparse,copy,json,shutil,sys
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
ROOT=Path(__file__).resolve().parents[1];OUT=Path(args.out).resolve();OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'scripts'))
from common import dump,read_json
from figure import build
from audit import audit
from export_svg import parse_svg,NS
import matplotlib.pyplot as plt
results=[]
def run(name,fn):
    try:fn();results.append({'name':name,'passed':True})
    except Exception as e:results.append({'name':name,'passed':False,'error':repr(e)})
    finally:
        plt.close('all');dump(OUT/'report.json',{'synthetic_only':True,'tests':results,'passed':sum(r['passed'] for r in results),'total':len(results)})
        print(name,results[-1],flush=True)
def check(value,message):
    if not value:raise AssertionError(message)
dump(OUT/'observations.json',[{'x':1,'y':2,'group':'A'},{'x':2,'y':4,'group':'A'},{'x':1,'y':3,'group':'B'},{'x':2,'y':5,'group':'B'}])
dump(OUT/'supplied-lines.json',[{'x':x,'y':x+base,'group':g} for g,base in [('A',1),('B',2)] for x in [1,1.5,2]])
spec={'sources':[{'id':'raw','path':'observations.json'},{'id':'fit','path':'supplied-lines.json'}],
    'width_mm':150,'height_mm':95,'title':'Synthetic external results','subtitle':'No statistical inference is performed by the plotting helper',
    'panels':[{'id':'a','kind':'scatter','source':'raw','x':'x','y':'y','group':'group','x_label':'Time (h)','y_label':'Signal (a.u.)',
        'markers':{'A':'^','B':'s'},'colors':{'A':'red','B':'navy'},'marker_alpha':.65,'legend_title':'Synthetic group',
        'overlays':[{'id':'fit','kind':'line','source':'fit','x':'x','y':'y','group':'group','source_locator':'Synthetic supplied-lines.json fixture','method_note':'Synthetic supplied coordinates; no fitted research result'}]}]}
dump(OUT/'layer-spec.json',spec)
def positive():
    r=build(OUT/'layer-spec.json',OUT/'valid');check(r['passed'],r['errors']);check(r['checked_overlays']==2,'Missing line audits')
    check(read_json(OUT/'valid/export-checks.json')['pdf']['all_fonts_embedded'],'PDF fonts not embedded')
run('named_colors_shapes_opacity_supplied_lines',positive)
def mutation(name,fn,expected):
    dest=OUT/name;shutil.copytree(OUT/'valid',dest,dirs_exist_ok=True);fn(dest)
    r=audit(dest);check(not r['passed'],'Altered figure accepted');check(any(expected in e for e in r['errors']),r['errors'])
def svg_change(dest,callback):
    tree=parse_svg(dest/'figure.svg');callback(tree);tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
def distort_line(tree):
    n=tree.xpath('//*[@id="overlay-a-fit-0"]/s:path',namespaces=NS)[0];t=n.get('d').split();t[2]=str(float(t[2])+8);n.set('d',' '.join(t))
run('detect_supplied_line_geometry_change',lambda:mutation('line-mutant',lambda d:svg_change(d,distort_line),'Overlay line'))
def legend_color(tree):
    n=tree.xpath('//*[@id="legend-symbol-a-0"]//s:use',namespaces=NS)[0];n.set('style',n.get('style').replace('#ff0000','#008000'))
run('detect_legend_symbol_color_change',lambda:mutation('legend-mutant',lambda d:svg_change(d,legend_color),'Legend symbol'))
def point_alpha(tree):
    n=tree.xpath('//*[@id="mark-a-r1"]//s:use',namespaces=NS)[0];n.set('style',n.get('style')+'; opacity: 0.2')
run('detect_point_opacity_change',lambda:mutation('alpha-mutant',lambda d:svg_change(d,point_alpha),'opacity'))
def remove_mark(dest):
    data=read_json(dest/'source-map.json');data['marks']=data['marks'][1:];dump(dest/'source-map.json',data)
run('detect_missing_mapped_record',lambda:mutation('missing-mark',remove_mark,'Mark coverage'))
def remove_overlay(dest):
    data=read_json(dest/'source-map.json');data['overlays']=[];dump(dest/'source-map.json',data)
run('detect_missing_overlay_mapping',lambda:mutation('missing-overlay',remove_overlay,'Overlay coverage'))
def invalid(name,change,text):
    bad=copy.deepcopy(spec);change(bad);dump(OUT/(name+'-spec.json'),bad)
    try:build(OUT/(name+'-spec.json'),OUT/name)
    except ValueError as e:check(text in str(e),str(e));return
    raise AssertionError('Invalid specification accepted')
run('reject_unprovenanced_statistics',lambda:invalid('no-method',lambda s:s['panels'][0]['overlays'][0].pop('method_note'),'method_note'))
run('reject_invisible_points',lambda:invalid('invisible',lambda s:s['panels'][0].update(marker_alpha=0),'marker_alpha'))
xy=copy.deepcopy(spec);xy['sources'][0]['path']='xy-data.json';xy['panels'][0].pop('overlays')
dump(OUT/'xy-data.json',[{'x':1,'y':2,'group':'A','xe':.2,'lo':.7,'hi':1.4},{'x':2,'y':4,'group':'B','xe':.3,'lo':1.5,'hi':2.2}])
xy['panels'][0].update(x_error='xe',x_error_kind='supplied SE',legend_outside=True)
dump(OUT/'xy-spec.json',xy)
def xy_valid():
    r=build(OUT/'xy-spec.json',OUT/'xy');check(r['passed'],r['errors']);check(not r['layout_warnings'],r['layout_warnings'])
run('two_axis_plot_horizontal_errors_outside_legend',xy_valid)
def mutate_x():
    dest=OUT/'xy-mutant';shutil.copytree(OUT/'xy',dest,dirs_exist_ok=True)
    tree=parse_svg(dest/'figure.svg');n=tree.xpath('//*[@id="mark-a-r1-x-error"]/s:path',namespaces=NS)[0]
    tokens=n.get('d').split();tokens[1]=str(float(tokens[1])+9);n.set('d',' '.join(tokens));tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
    r=audit(dest);check(any('Horizontal error-bar' in e for e in r['errors']),r['errors'])
run('detect_changed_horizontal_error_endpoint',mutate_x)
def xy_invalid(name,change,message):
    s=copy.deepcopy(xy);change(s);dump(OUT/(name+'-spec.json'),s)
    try:build(OUT/(name+'-spec.json'),OUT/name)
    except ValueError as e:check(message in str(e),str(e));return
    raise AssertionError('Invalid horizontal uncertainty accepted')
run('reject_missing_horizontal_error_kind',lambda:xy_invalid('x-kind',lambda s:s['panels'][0].pop('x_error_kind'),'x_error_kind'))
run('reject_clipped_horizontal_uncertainty',lambda:xy_invalid('x-clipping',lambda s:s['panels'][0].update(x_limits=[1,3]),'clip'))
run('reject_log_horizontal_uncertainty_crossing_zero',lambda:xy_invalid('x-log',lambda s:s['panels'][0].update(x_error='hi',x_scale='log'),'nonpositive'))
def asymmetric():
    s=copy.deepcopy(xy);p=s['panels'][0];p.pop('x_error');p.update(x_error_low='lo',x_error_high='hi')
    dump(OUT/'asymmetric-spec.json',s);r=build(OUT/'asymmetric-spec.json',OUT/'asymmetric');check(r['passed'],r['errors'])
run('asymmetric_horizontal_intervals',asymmetric)
print(json.dumps({'passed':sum(r['passed'] for r in results),'total':len(results)}))
sys.exit(0 if all(r['passed'] for r in results) else 1)
