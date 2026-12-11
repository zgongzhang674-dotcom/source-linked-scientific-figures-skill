"""Inspect saved diagram structure against the explicit evidence/layout specification.

No drawing code is executed. Interpretation of biological claims is a separate review.
"""
import argparse
from pathlib import Path
import re
import sys
from common import dump,read_json,sha,audit_attachments
from export_svg import parse_svg,NS,inches

def audit(out):
    out=Path(out);spec=read_json(out/'diagram-spec.json');mapping=read_json(out/'diagram-map.json')
    tree=parse_svg(out/'figure.svg');root=tree.getroot();errors=[]
    errors.extend(audit_attachments(out,spec,mapping.get('attachments',[])))
    ids=tree.xpath('//@id');els={e.get('id'):e for e in root.iter() if e.get('id')}
    if len(ids)!=len(set(ids)):errors.append('Duplicate SVG ID')
    if mapping['spec_sha256']!=sha(out/'diagram-spec.json'):errors.append('Changed diagram spec fingerprint')
    if root.get('font-family')!=mapping['font']['family']:errors.append('Changed diagram font family')
    if root.xpath('//*[@transform or @display="none" or @opacity="0"]'):errors.append('Unsupported hidden/transformed diagram content')
    for key,d in (('end-arrow','M 0 0 L 6 3 L 0 6 Z'),('end-bar','M 6 0 L 6 6')):
        if key not in els or els[key][0].get('d')!=d:errors.append('Changed relation marker definition: '+key)
    expected={x['id']:x for x in spec.get('regions',[])+spec['nodes']+spec.get('edges',[])}
    if set(expected)!=set(mapping['elements']):errors.append('Evidence-map coverage mismatch')
    for sid,source in {s['id']:s for s in mapping['sources']}.items():
        if sha(out/source['snapshot'])!=source['sha256']:errors.append('Changed source: '+sid)
        want=sorted(k for k,v in expected.items() if any(e['source']==sid for e in v['evidence']))
        if sorted(mapping['source_to_elements'].get(sid,[]))!=want:errors.append('Reverse evidence index mismatch')
    for key,item in expected.items():
        if mapping['elements'].get(key)!=item['evidence']:errors.append('Changed element evidence: '+key)
    for node in spec['nodes']:
        key=node['id']
        try:
            body=els['body-'+key];label=els['label-'+key]
            if any(abs(float(body.get(k))-float(node[k]))>1e-6 for k in ('x','y','width','height')):errors.append('Node geometry mismatch: '+key)
            if node.get('label_runs'):
                if len(label)!=len(node['label_runs']) or label.get('data-entity-label')!=node['label']:errors.append('Rich label identity mismatch: '+key)
                for t,r in zip(label,node['label_runs']):
                    script=r.get('script','normal');nf=float(node.get('font_size',spec.get('font_size',9)))*25.4/72
                    offset={'normal':0,'sub':.25,'super':-.4}[script]*nf
                    if (t.text or '')!=r['text'] or t.get('data-script')!=script or abs(float(t.get('y'))-float(label.get('y'))-offset)>1e-5:
                        errors.append('Rich label text/script mismatch: '+key)
            elif '\n'.join(t.text or '' for t in label)!=node['label']:errors.append('Node label mismatch: '+key)
            if els['node-'+key].get('data-evidence')!=key:errors.append('Node evidence pointer mismatch')
        except (KeyError,TypeError,ValueError):errors.append('Missing/invalid node: '+key)
    for region in spec.get('regions',[]):
        key=region['id']
        try:
            rect=els['region-'+key].find('{'+NS['s']+'}rect')
            if any(abs(float(rect.get(k))-float(region[k]))>1e-6 for k in ('x','y','width','height')):errors.append('Region geometry mismatch: '+key)
            if '\n'.join(t.text or '' for t in els['label-'+key])!=region.get('label',''):errors.append('Region label mismatch: '+key)
        except (KeyError,TypeError,ValueError):errors.append('Missing/invalid region: '+key)
    mapped_edges={e['id']:e for e in mapping['edges']}
    if set(mapped_edges)!={e['id'] for e in spec.get('edges',[])}:errors.append('Edge-map coverage mismatch')
    markers={'activation':'arrow','inhibition':'bar','transition':'arrow','transport':'arrow','association':None}
    for edge in spec.get('edges',[]):
        key=edge['id']
        try:
            path=els['edge-'+key];rec=mapped_edges[key]
            for attr,field in (('data-from','from'),('data-to','to'),('data-relation','relation')):
                if path.get(attr)!=edge[field] or rec[field]!=edge[field]:errors.append('Relation semantics mismatch: '+key)
            want='url(#end-'+markers[edge['relation']]+')' if markers[edge['relation']] else None
            if path.get('marker-end')!=want:errors.append('Relation arrowhead mismatch: '+key)
            dash='1.8 1.2' if edge['directness']=='indirect' else None
            if path.get('stroke-dasharray')!=dash:errors.append('Relation directness mismatch: '+key)
            values=[float(v) for v in re.findall(r'[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?',path.get('d',''))]
            wanted=[v for p in rec['points_mm'] for v in p]
            if len(values)!=len(wanted) or any(abs(a-b)>1e-5 for a,b in zip(values,wanted)):errors.append('Saved route mismatch: '+key)
            if path.get('transform') or path.get('display')=='none' or path.get('opacity')=='0':errors.append('Hidden/transformed relation: '+key)
            # Independently check that endpoint positions touch the stated node's rectangle.
            for ref,xy in ((edge['from'],values[:2]),(edge['to'],values[-2:])):
                n=next(n for n in spec['nodes'] if n['id']==ref);x,y,w,h=[float(n[k]) for k in ('x','y','width','height')]
                px,py=xy
                on_edge=(x-1e-5<=px<=x+w+1e-5 and y-1e-5<=py<=y+h+1e-5 and min(abs(px-x),abs(px-x-w),abs(py-y),abs(py-y-h))<1e-5)
                if not on_edge:errors.append('Relation endpoint not on stated entity: '+key)
        except (KeyError,ValueError,TypeError):errors.append('Missing/invalid relation: '+key)
    if any(abs(inches(root.get(k))*25.4-spec[k+'_mm'])>1e-5 for k in ('width','height')):errors.append('Physical dimensions mismatch')
    if tree.xpath('//s:image',namespaces=NS):errors.append('Unexpected raster in native diagram')
    return {'passed':not errors,'errors':errors,'checked_nodes':len(spec['nodes']),'checked_edges':len(spec.get('edges',[])),
        'scientific_review':'required; source claims and relation interpretation are not independently proved by structural checks',
        'visual_review':'required; inspect final PDF/PNG for all overlaps and arrow legibility',
        'limitations':['Explicit layouts only; no inferred mechanisms or automatic biological ontology',
                       'Not a full SBGN implementation or arbitrary SVG validator; external edits need renewed source and visual review']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory');args=p.parse_args()
    try:result=audit(args.directory)
    except Exception as exc:result={'passed':False,'errors':[str(exc)]}
    dump(Path(args.directory)/'diagram-validation.json',result);print(result)
    return 0 if result['passed'] else 2
if __name__=='__main__':sys.exit(main())
