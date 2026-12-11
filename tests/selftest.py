"""Synthetic engineering tests, not official cases or an Agent benchmark."""
import copy
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import argparse
import tempfile
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',help='Directory for synthetic test artifacts; default a temporary directory')
args=parser.parse_args()
SKILL=Path(__file__).resolve().parents[1]
RUN=Path(args.out).resolve() if args.out else Path(tempfile.mkdtemp(prefix='source-linked-figures-test-'))
RUN.mkdir(parents=True,exist_ok=True)
print('Synthetic test artifacts:',RUN,flush=True)
sys.path.insert(0,str(SKILL/'scripts'))
from common import dump,read_json,sha
from figure import build
from audit import audit
from svg_edit import edit
from export_svg import parse_svg,NS
import matplotlib.pyplot as plt

results=[]

def check(name,fn):
    start=time.perf_counter()
    try:
        details=fn()
        results.append({'name':name,'passed':True,'seconds':round(time.perf_counter()-start,3),'details':details})
    except Exception as exc:
        results.append({'name':name,'passed':False,'seconds':round(time.perf_counter()-start,3),'error':repr(exc)})
    finally:
        plt.close('all')
        dump(RUN/'report.json',{'synthetic_only':True,'tests':results,'passed':sum(r['passed'] for r in results),'total':len(results)})
        print(name,results[-1]['passed'],results[-1].get('error',''),flush=True)

def assert_that(condition,message):
    if not condition:
        raise AssertionError(message)

def generate(name,spec):
    path=RUN/(name+'-spec.json')
    dump(path,spec)
    report=build(path,RUN/name)
    assert_that(report['passed'],report['errors'])
    exports=read_json(RUN/name/'export-checks.json')
    assert_that(exports['png']['pixel_size_ok'] and exports['png']['dpi_ok'],'Invalid raster geometry/DPI')
    assert_that(exports['pdf']['dimensions_ok'] and exports['pdf']['all_fonts_embedded'],'Invalid PDF dimensions/font embedding')
    assert_that(exports['svg']['editable_text_nodes']>0 and exports['svg']['raster_images']==0,'Source flattened')
    assert_that(not report['font']['missing_codepoints'],'Missing glyphs')
    return {'marks':report['checked_marks'],'export_bytes':exports['files']['figure.svg']['bytes'],'layout_warnings':report['layout_warnings']}

example=read_json(SKILL/'examples/example.json')
example['sources'][0]['path']=str(SKILL/'examples/measurements.csv')
check('grouped_bar',lambda:generate('bar',example))

dump(RUN/'numeric.json',[{'x':x,'y':x*(i+1)+2,'lo':x*(i+1)+1.5,'hi':x*(i+1)+2.8,'series':g} for i,g in enumerate(['A','B']) for x in [1,3,2]])
numeric={'case_id':'synthetic-numeric','sources':[{'id':'table','path':'numeric.json'}],'width_mm':170,'height_mm':105,'panels':[{'id':'a','kind':'line','source':'table','x':'x','y':'y','group':'series','error_low':'lo','error_high':'hi','error_kind':'supplied interval','x_label':'Time (h)','y_label':'Signal (a.u.)'}]}
check('line_sorted_with_intervals',lambda:generate('line',numeric))
scatter=copy.deepcopy(numeric)
scatter['panels'][0].update(kind='scatter',x_scale='log',y_scale='log')
check('log_scatter',lambda:generate('scatter',scatter))

dump(RUN/'matrix.json',[{'x':x,'y':y,'value':i*3+j-2} for i,x in enumerate(['A','B','C']) for j,y in enumerate(['Low','High'])])
heat={'sources':[{'id':'m','path':'matrix.json'}],'width_mm':120,'height_mm':90,'panels':[{'id':'h','kind':'heatmap','source':'m','x':'x','y':'y','value':'value','x_label':'Column','y_label':'Row','color_label':'Signal (a.u.)','show_values':True}]}
check('vector_heatmap',lambda:generate('heatmap',heat))

dump(RUN/'box.json',[{'category':c,'median':m,'q1':m-1,'q3':m+1,'lo':m-2,'hi':m+3} for c,m in [('A',3),('B',7)]])
box={'sources':[{'id':'b','path':'box.json'}],'width_mm':120,'height_mm':90,'panels':[{'id':'b','kind':'box','source':'b','x':'category','y':'median','x_label':'Condition','y_label':'Signal (a.u.)','x_limits':[-.5,1.5],'box':{'q1':'q1','med':'median','q3':'q3','whislo':'lo','whishi':'hi'}}]}
check('supplied_box_summaries',lambda:generate('box',box))

cjk=copy.deepcopy(example)
cjk.update(title='合成示例：可追溯科研绘图',caption='示例数据，非实验结果。误差线：标准差；每组样本量 n = 5。')
cjk['panels'][0].update(x_label='实验条件',y_label='信号强度（任意单位）',title='中文标注检查',error_kind='标准差')
check('cjk_labels_pdf_fonts',lambda:generate('chinese',cjk))

multi={'sources':numeric['sources']+heat['sources']+box['sources'],'width_mm':210,'height_mm':170,'columns':2,'title':'Synthetic multipanel checks','panels':[]}
for i,p in enumerate([numeric['panels'][0],scatter['panels'][0],heat['panels'][0],box['panels'][0]]):
    q=copy.deepcopy(p);q['id']=f'p{i}';q['title']=chr(65+i);multi['panels'].append(q)
check('four_panel_layout',lambda:generate('multipanel',multi))

converted=copy.deepcopy(example)
converted['panels'][0].update(y_multiplier=.001,transformation_reason='Synthetic mV to V conversion',y_label='Signal (V)')
check('explicit_unit_conversion',lambda:generate('units',converted))

neg=copy.deepcopy(example)
dump(RUN/'negative.json',[{'condition':'A','group':'A','value':-3,'sd':.5,'n':4},{'condition':'B','group':'A','value':2,'sd':.4,'n':4}])
neg['sources'][0]['path']='negative.json'
check('negative_bar_zero_baseline',lambda:generate('negative',neg))

def reject(name,spec,expected):
    path=RUN/(name+'-spec.json');dump(path,spec)
    try:
        build(path,RUN/name)
    except (ValueError,KeyError) as exc:
        assert_that(expected.lower() in str(exc).lower(),f'Wrong error: {exc}')
        return str(exc)
    raise AssertionError('Invalid input silently accepted')

bad=copy.deepcopy(example);bad['panels'][0]['y']='absent'
check('reject_missing_column',lambda:reject('missing',bad,'Missing column'))
bad2=copy.deepcopy(example);bad2['panels'][0].pop('error_kind')
check('reject_unknown_error_semantics',lambda:reject('error_kind',bad2,'error_kind'))
bad3=copy.deepcopy(example);bad3['panels'][0]['y_limits']=[0,13]
check('reject_clipped_uncertainty',lambda:reject('clipped',bad3,'clip'))
bad4=copy.deepcopy(example);bad4['panels'][0].update(y_multiplier=.001)
check('reject_unexplained_conversion',lambda:reject('unexplained',bad4,'explanation'))
bad5=copy.deepcopy(scatter);bad5['panels'][0]['x_limits']=[0,5]
check('reject_nonpositive_log_range',lambda:reject('bad_log',bad5,'Invalid x'))
bad6=copy.deepcopy(example);bad6['panels'][0]['records']=[1,2]
check('reject_unexplained_selection',lambda:reject('selection',bad6,'selection_reason'))
dump(RUN/'badvalues.json',[{'condition':'A','group':'A','value':'nan','sd':1,'n':4}])
bad7=copy.deepcopy(example);bad7['sources'][0]['path']='badvalues.json'
check('reject_nonfinite',lambda:reject('nonfinite',bad7,'Nonfinite'))
dump(RUN/'duplicated.json',[{'condition':'A','group':'A','value':1,'sd':1,'n':4}]*2)
bad8=copy.deepcopy(example);bad8['sources'][0]['path']='duplicated.json'
check('reject_duplicate_category',lambda:reject('duplicated',bad8,'Duplicate categorical'))
dump(RUN/'negativeerror.json',[{'condition':'A','group':'A','value':1,'sd':-1,'n':4}])
bad9=copy.deepcopy(example);bad9['sources'][0]['path']='negativeerror.json'
check('reject_negative_uncertainty',lambda:reject('negativeerror',bad9,'negative'))

def tamper(name,mutate,expected):
    dest=RUN/name
    shutil.copytree(RUN/'bar',dest,dirs_exist_ok=True)
    mutate(dest)
    result=audit(dest)
    assert_that(not result['passed'],'Tampered artifact accepted')
    assert_that(any(expected in e for e in result['errors']),result['errors'])
    return result['errors']

def move_bar(dest):
    tree=parse_svg(dest/'figure.svg')
    tree.xpath('//*[@id="mark-a-r1"]')[0].set('transform','translate(0,-9)')
    tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
check('detect_saved_bar_movement',lambda:tamper('tamper_geometry',move_bar,'transform'))

def distort_bar(dest):
    tree=parse_svg(dest/'figure.svg')
    node=tree.xpath('//*[@id="mark-a-r1"]/s:path',namespaces=NS)[0]
    tokens=node.get('d').split()
    # Move an actual endpoint, without adding a transform or changing metadata.
    tokens[5]=str(float(tokens[5])-7)
    node.set('d',' '.join(tokens))
    tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
check('detect_distorted_svg_path',lambda:tamper('tamper_path',distort_bar,'height'))

def distort_error(dest):
    tree=parse_svg(dest/'figure.svg')
    node=tree.xpath('//*[@id="mark-a-r1-error"]/s:path',namespaces=NS)[0]
    tokens=node.get('d').split();tokens[2]=str(float(tokens[2])+5);node.set('d',' '.join(tokens))
    tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
check('detect_changed_uncertainty_endpoint',lambda:tamper('tamper_error',distort_error,'Error-bar'))

def distort_legend(dest):
    tree=parse_svg(dest/'figure.svg')
    node=tree.xpath('//*[@id="legend-a"]//s:text',namespaces=NS)[0];node.text='Wrong group'
    tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
check('detect_changed_legend',lambda:tamper('tamper_legend',distort_legend,'Legend'))

def change_color(dest):
    tree=parse_svg(dest/'figure.svg')
    node=tree.xpath('//*[@id="mark-a-r1"]/s:path',namespaces=NS)[0]
    node.set('style',node.get('style').replace('#0072b2','#ff0000'))
    tree.write(str(dest/'figure.svg'),encoding='utf-8',xml_declaration=True)
check('detect_color_series_mismatch',lambda:tamper('tamper_color',change_color,'color'))

def change_source(dest):
    path=dest/'sources/measurements.csv'
    path.write_text(path.read_text().replace('12,1.2','19,1.2'))
check('detect_source_data_change',lambda:tamper('tamper_source',change_source,'fingerprint'))

def change_map(dest):
    path=dest/'source-map.json';d=read_json(path);d['marks'][0]['plot_y']=99;dump(path,d)
check('detect_forged_map_value',lambda:tamper('tamper_map',change_map,'Mapped y'))

def edit_test():
    original=RUN/'edit-source.svg'
    original.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="60mm" viewBox="0 0 480 240"><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M 0 0 L 8 4 L 0 8 z" fill="#333333"/></marker></defs><g id="nodes"><rect id="node-a" x="25" y="80" width="150" height="60" rx="5" fill="#deedf6"/><text id="label-a" x="100" y="115" font-family="DejaVu Sans" text-anchor="middle">Synthetic A</text><rect id="node-b" x="305" y="80" width="150" height="60" rx="5" fill="#eee6f4"/><text id="label-b" x="380" y="115" font-family="DejaVu Sans" text-anchor="middle">Synthetic B</text></g><path id="relation" d="M 175 110 L 300 110" stroke="#333333" stroke-width="2" marker-end="url(#arrow)"/><text id="caption" x="240" y="205" font-family="DejaVu Sans" text-anchor="middle">Synthetic edit demonstration only</text></svg>',encoding='utf-8')
    patch={'source_sha256':sha(original),'operations':[{'id':'label-b','op':'text','old':'Synthetic B','new':'Edited B','reason':'Synthetic edit test','source_locator':'local synthetic workorder'},{'id':'node-a','op':'attribute','attribute':'fill','old':'#deedf6','new':'#cfe8df','reason':'Synthetic palette edit','source_locator':'local synthetic workorder'}]}
    dump(RUN/'edits.json',patch)
    result=edit(original,RUN/'edits.json',RUN/'edited')
    assert_that(sha(original)==sha(RUN/'edited/original.svg'),'Original source modified')
    assert_that(result['ids_preserved'] and result['untargeted_elements_unchanged'],'Structure not preserved')
    assert_that(len(result['changed_element_paths'])==2,'Unexpected number of changes')
    return result
check('source_preserving_edit',edit_test)

def stale_edit():
    patch=read_json(RUN/'edits.json');patch['operations'][0]['old']='stale';dump(RUN/'stale.json',patch)
    try:
        edit(RUN/'edit-source.svg',RUN/'stale.json',RUN/'stale-edit')
    except ValueError as exc:
        assert_that('Stale text' in str(exc),'Wrong edit rejection')
        return str(exc)
    raise AssertionError('Stale patch accepted')
check('reject_stale_edit',stale_edit)

def reproduction():
    proc=subprocess.run([sys.executable,str(RUN/'bar/reproduce.py'),'--out',str(RUN/'replayed')],capture_output=True,text=True,timeout=90)
    assert_that(proc.returncode==0,proc.stdout+proc.stderr)
    a,b=read_json(RUN/'bar/source-map.json'),read_json(RUN/'replayed/source-map.json')
    assert_that(a['marks']==b['marks'],'Reproduction changed mapping/values')
    assert_that(sha(RUN/'bar/figure.svg')==sha(RUN/'replayed/figure.svg'),'SVG reproduction not identical in same environment')
    return {'identical_svg':True,'identical_mapping':True}
check('standalone_reproduction',reproduction)

print(json.dumps({'passed':sum(r['passed'] for r in results),'total':len(results)},ensure_ascii=False))
sys.exit(0 if all(r['passed'] for r in results) else 1)
