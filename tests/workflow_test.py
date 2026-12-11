"""Local synthetic regressions for actual diagram artifacts, mapped edits and offline replay."""
import argparse,copy,json,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from lxml import etree
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out');a=p.parse_args()
ROOT=Path(__file__).resolve().parents[1];RUN=Path(a.out).resolve() if a.out else Path(tempfile.mkdtemp())
RUN.mkdir(parents=True,exist_ok=True);sys.path.insert(0,str(ROOT/'scripts'))
from common import dump,read_json,sha
from diagram import build as diagram
from diagram_audit import audit as diagram_audit
from figure import build as chart
from audit import audit
from svg_edit import edit
from edit_package import replay
from export_svg import parse_svg,NS
results=[]
def check(name,fn):
    start=time.perf_counter()
    try:detail=fn();r={'name':name,'passed':True,'detail':detail}
    except Exception as e:r={'name':name,'passed':False,'error':repr(e)}
    r['seconds']=round(time.perf_counter()-start,3);results.append(r)
    dump(RUN/'report.json',{'synthetic_only':True,'tests':results,'passed':sum(x['passed'] for x in results),'total':len(results)})
    print(name,r['passed'],r.get('error',''),flush=True)
def require(c,msg):
    if not c:raise AssertionError(msg)
base=read_json(ROOT/'examples/diagram.json');base['sources'][0]['path']=str(ROOT/'examples/diagram-evidence.txt')
def generate(name,spec):
    dump(RUN/(name+'.json'),spec);r=diagram(RUN/(name+'.json'),RUN/name);require(r['passed'],r);return r
check('association_inhibition_compartment',lambda:generate('diagram',base))
rich=copy.deepcopy(base);rich['nodes'][1].update(label='B_2',label_runs=[{'text':'B'},{'text':'2','script':'sub'}])
check('editable_subscript',lambda:generate('rich',rich))
cjk=copy.deepcopy(base);cjk['nodes'][0]['label']='实体甲';cjk['regions'][0]['label']='示例区室'
check('chinese_diagram_labels',lambda:generate('cjk',cjk))
def mutate(name,source,fn,validator):
    target=RUN/name;shutil.copytree(RUN/source,target,dirs_exist_ok=True)
    tree=parse_svg(target/'figure.svg');fn(tree);tree.write(str(target/'figure.svg'),encoding='utf-8',xml_declaration=True)
    report=validator(target);require(not report['passed'],'Saved corruption escaped checks');return report['errors']
check('detect_reversed_relation_metadata',lambda:mutate('wrong-from','diagram',lambda t:t.xpath('//*[@id="edge-inhibition"]')[0].set('data-from','B'),diagram_audit))
check('detect_changed_arrowhead_definition',lambda:mutate('wrong-marker','diagram',lambda t:t.xpath('//*[@id="end-bar"]')[0][0].set('d','M 0 0 L 6 3 L 0 6 Z'),diagram_audit))
check('detect_changed_label',lambda:mutate('wrong-label','diagram',lambda t:setattr(t.xpath('//*[@id="label-A"]')[0][0],'text','Wrong'),diagram_audit))
check('detect_changed_subscript',lambda:mutate('wrong-subscript','rich',lambda t:t.xpath('//*[@id="label-B"]')[0][1].set('y','0'),diagram_audit))
check('detect_hidden_node',lambda:mutate('hidden-node','diagram',lambda t:t.xpath('//*[@id="node-A"]')[0].set('opacity','0'),diagram_audit))
check('detect_changed_region',lambda:mutate('wrong-region','diagram',lambda t:t.xpath('//*[@id="region-zone"]')[0][0].set('width','10'),diagram_audit))
def reject(name,change,message):
    s=copy.deepcopy(base);change(s)
    try:generate(name,s)
    except ValueError as e:require(message.lower() in str(e).lower(),str(e));return str(e)
    raise AssertionError('Invalid diagram accepted')
check('reject_missing_edge_evidence',lambda:reject('no-evidence',lambda s:s['edges'][0].pop('evidence'),'evidence'))
check('reject_missing_directness',lambda:reject('no-directness',lambda s:s['edges'][0].pop('directness'),'directness'))
check('reject_node_overlap',lambda:reject('overlap',lambda s:s['nodes'][1].update(x=20),'overlap'))
check('reject_outside_compartment',lambda:reject('outside',lambda s:s['nodes'][0].update(x=0),'region'))
check('reject_label_overflow',lambda:reject('overflow',lambda s:s['nodes'][0].update(label='A very long label that cannot fit'),'too wide'))
check('reject_invisible_edge',lambda:reject('zero-width',lambda s:s.update(edge_width_mm=0),'edge width'))
check('reject_route_back_into_source',lambda:reject('source-crossing',lambda s:s['edges'][0].update(via=[[20,31]]),'node interior'))
def standalone_diagram():
    target=RUN/'diagram-reproduced'
    q=subprocess.run([sys.executable,'-B',str(RUN/'diagram/reproduce.py'),'--out',str(target)],capture_output=True,text=True)
    require(q.returncode==0,q.stderr);require(sha(target/'figure.svg')==sha(RUN/'diagram/figure.svg'),'Diagram replay differs')
    return {'exact_svg':True}
check('standalone_diagram_replay',standalone_diagram)

def rectangle_child_edit():
    patch={'source_sha256':sha(RUN/'diagram/figure.svg'),'operations':[{
      'id':'region-zone','selector':'./s:rect','op':'attribute','attribute':'fill',
      'old':'#f6f8fa','new':'white','reason':'Synthetic region background request',
      'source_locator':'Synthetic test workorder in workflow_test.py'}]}
    dump(RUN/'rectangle-edit.json',patch)
    r=edit(RUN/'diagram/figure.svg',RUN/'rectangle-edit.json',RUN/'rectangle-edited')
    require(r['ids_preserved'] and len(r['changed_element_paths'])==1,'Rectangle edit altered identity or unrelated nodes')
    require(parse_svg(RUN/'rectangle-edited/figure.svg').xpath('//*[@id="region-zone"]/s:rect',namespaces=NS)[0].get('fill')=='white','Rectangle fill unchanged')
    return {'changed_nodes':1,'ids_preserved':True}
check('edit_unidentified_region_rectangle',rectangle_child_edit)

dump(RUN/'table.json',[{'x':1,'y':2},{'x':2,'y':4}]);(RUN/'workorder.txt').write_text('Synthetic chart/edit workorder. Before changes to After; no numerical changes.\n')
spec={'width_mm':120,'height_mm':85,'sources':[{'id':'table','path':str(RUN/'table.json')}],
 'attachments':[{'id':'workorder','path':str(RUN/'workorder.txt'),'role':'style workorder','locator':'line 1'}],
 'panels':[{'id':'a','title':'Before','kind':'line','source':'table','x':'x','y':'y','x_label':'Time (h)','y_label':'Signal (a.u.)'}]}
dump(RUN/'chart.json',spec)
check('chart_actual_attachments',lambda:chart(RUN/'chart.json',RUN/'chart'))
def corrupt_attachment():
    target=RUN/'attachment-tampered';shutil.copytree(RUN/'chart',target,dirs_exist_ok=True)
    (target/'evidence/workorder.txt').write_text('Changed evidence')
    r=audit(target);require(not r['passed'],'Changed evidence not detected');return r['errors']
check('detect_changed_attachment',corrupt_attachment)
check('detect_changed_axis_unit',lambda:mutate('wrong-axis','chart',lambda t:setattr(t.xpath('//*[@id="axis-x-label-a"]//s:text',namespaces=NS)[0],'text','Time (s)'),audit))
patch={'source_sha256':sha(RUN/'chart/figure.svg'),'operations':[{'id':'panel-title-a','selector':'./s:text','op':'text','old':'Before','new':'After','reason':'Synthetic title request','source_locator':'evidence/workorder.txt, line 1'}],
 'json_updates':[{'file':f,'sha256':sha(RUN/'chart'/f),'updates':[{'pointer':pointer,'old':'Before','new':'After','reason':'Match edited title'}]} for f,pointer in [('spec.json','/panels/0/title'),('source-map.json','/panels/0/spec/title')]]}
dump(RUN/'edits.json',patch)
def mapped_edit():
    report=edit(RUN/'chart/figure.svg',RUN/'edits.json',RUN/'edited',bundle=RUN/'chart')
    require(report['untargeted_elements_unchanged'],'Unrelated SVG node altered')
    require(audit(RUN/'edited')['passed'],'Edited map invalid')
    require(sha(RUN/'edited/original.svg')==sha(RUN/'chart/figure.svg'),'Original bytes changed')
    require((RUN/'edited/evidence/workorder.txt').exists(),'Missing delivered evidence')
    return {'changed_nodes':len(report['changed_element_paths']),'original_bytes_retained':True}
check('mapped_unidentified_child_edit',mapped_edit)
check('standalone_actual_edit_replay',lambda:replay(RUN/'edited',RUN/'edited-replayed'))
def stale_json():
    s=copy.deepcopy(patch);s['json_updates'][0]['updates'][0]['old']='stale';dump(RUN/'stale.json',s)
    try:edit(RUN/'chart/figure.svg',RUN/'stale.json',RUN/'stale-edit',bundle=RUN/'chart')
    except ValueError as e:require('Stale companion' in str(e),str(e));return str(e)
    raise AssertionError('Stale JSON edit accepted')
check('reject_stale_companion_json',stale_json)
def inconsistent_json():
    s=copy.deepcopy(patch);s['json_updates']=s['json_updates'][:1];dump(RUN/'inconsistent.json',s)
    try:edit(RUN/'chart/figure.svg',RUN/'inconsistent.json',RUN/'inconsistent-edit',bundle=RUN/'chart')
    except ValueError as e:require('failed saved-output audit' in str(e),str(e));return str(e)
    raise AssertionError('Inconsistent map silently accepted')
check('reject_inconsistent_edited_map',inconsistent_json)
def ambiguous_selector():
    s=copy.deepcopy(patch);s['operations'][0].update(id='panel-a',selector='.//s:use');dump(RUN/'ambiguous.json',s)
    try:edit(RUN/'chart/figure.svg',RUN/'ambiguous.json',RUN/'ambiguous-edit')
    except ValueError as e:require('exactly one' in str(e),str(e));return str(e)
    raise AssertionError('Ambiguous selector accepted')
check('reject_ambiguous_descendant',ambiguous_selector)
print(json.dumps({'passed':sum(x['passed'] for x in results),'total':len(results)}))
sys.exit(0 if all(x['passed'] for x in results) else 1)
