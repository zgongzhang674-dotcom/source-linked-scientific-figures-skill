"""Build evidence-linked editable diagrams from explicit entities, relations and layout.

The caller interprets the primary material. This helper does not infer mechanisms,
invent edges, or claim SBGN compliance. Layout coordinates are millimetres.
"""
import argparse
import copy
import math
from pathlib import Path
import shutil
import sys
from lxml import etree
from PIL import ImageFont
from common import dump, font_for, identifier, number, read_json, sha, snapshot_attachments
from export_svg import render

SVG='http://www.w3.org/2000/svg'
KINDS={'activation':'arrow','inhibition':'bar','association':None,'transition':'arrow','transport':'arrow'}

def element(parent,tag,**attrs):
    return etree.SubElement(parent,'{'+SVG+'}'+tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})

def box(item):
    values=[number(item[k],k) for k in ('x','y','width','height')]
    if min(values[2:])<=0:
        raise ValueError('Node/region dimensions must be positive')
    return values

def inside(a,b,pad=0):
    return a[0]>=b[0]+pad and a[1]>=b[1]+pad and a[0]+a[2]<=b[0]+b[2]-pad and a[1]+a[3]<=b[1]+b[3]-pad

def overlap(a,b):
    return min(a[0]+a[2],b[0]+b[2])>max(a[0],b[0]) and min(a[1]+a[3],b[1]+b[3])>max(a[1],b[1])

def evidence(item,sources):
    entries=item.get('evidence',[])
    if not entries:
        raise ValueError('Missing evidence for '+item['id'])
    for e in entries:
        if e.get('source') not in sources or not str(e.get('locator','')).strip() or not str(e.get('statement','')).strip():
            raise ValueError('Evidence needs known source, locator and supported statement: '+item['id'])
    return copy.deepcopy(entries)

def boundary(bounds,towards):
    x,y,w,h=bounds
    cx,cy=x+w/2,y+h/2
    dx,dy=towards[0]-cx,towards[1]-cy
    if abs(dx)+abs(dy)<1e-10:
        raise ValueError('Degenerate route; supply distinct waypoints')
    t=min(w/2/abs(dx) if dx else math.inf,h/2/abs(dy) if dy else math.inf)
    return [cx+t*dx,cy+t*dy]

def route(edge,nodes):
    a,b=box(nodes[edge['from']]),box(nodes[edge['to']])
    ca,cb=[a[0]+a[2]/2,a[1]+a[3]/2],[b[0]+b[2]/2,b[1]+b[3]/2]
    way=[[number(v,'waypoint') for v in p] for p in edge.get('via',[])]
    if any(len(p)!=2 for p in way):
        raise ValueError('Each waypoint needs x,y')
    if edge['from']==edge['to'] and len(way)<2:
        raise ValueError('Self-loop needs two or more explicit waypoints')
    points=[boundary(a,way[0] if way else cb)]+way+[boundary(b,way[-1] if way else ca)]
    if any(math.dist(p,q)<1e-8 for p,q in zip(points,points[1:])):
        raise ValueError('Zero-length route segment')
    return points

def path_d(points):
    return 'M '+' L '.join(f'{x:.6f},{y:.6f}' for x,y in points)

def crosses_box(p,q,b):
    # Liang-Barsky on a shrunken box: contact at a boundary is not an occlusion.
    x,y,w,h=b; x+=.05; y+=.05; w-=.1; h-=.1
    if min(w,h)<=0: return False
    lo,hi=0.,1.
    dx,dy=q[0]-p[0],q[1]-p[1]
    for d,n in ((-dx,p[0]-x),(dx,x+w-p[0]),(-dy,p[1]-y),(dy,y+h-p[1])):
        if abs(d)<1e-12:
            if n<0: return False
        elif d<0: lo=max(lo,n/d)
        else: hi=min(hi,n/d)
    return lo<hi and hi>0 and lo<1

def text_block(parent,text,x,y,font_mm,face,max_width,anchor='middle',weight='normal',gid=None):
    lines=str(text).split('\n')
    widths=[face.getlength(line)/100*font_mm for line in lines]
    if max(widths,default=0)>max_width:
        raise ValueError(f'Label too wide; insert explicit line breaks or enlarge its box: {text}')
    attrs=dict(x=x,y=y,font_size=font_mm,text_anchor=anchor,font_weight=weight)
    if gid: attrs['id']=gid
    node=element(parent,'text',**attrs)
    for i,line in enumerate(lines):
        span=element(node,'tspan',x=x,dy=0 if i==0 else font_mm*1.25)
        span.text=line
    return node


def rich_label(parent,runs,canonical,x,y,font_mm,face,max_width,gid):
    if not runs or any(not isinstance(r.get('text'),str) or r.get('script','normal') not in ('normal','sub','super') for r in runs):
        raise ValueError('Label runs need text and normal/sub/super script')
    sizes=[font_mm*(.72 if r.get('script','normal')!='normal' else 1) for r in runs]
    widths=[face.getlength(r['text'])/100*size for r,size in zip(runs,sizes)]
    if sum(widths)>max_width:raise ValueError('Rich label too wide: '+canonical)
    node=element(parent,'text',id=gid,x=x-sum(widths)/2,y=y,font_size=font_mm,data_entity_label=canonical)
    cursor=x-sum(widths)/2
    for r,size,width in zip(runs,sizes,widths):
        script=r.get('script','normal');offset={'normal':0,'sub':.25,'super':-.4}[script]*font_mm
        span=element(node,'tspan',x=cursor,y=y+offset,font_size=size,data_script=script);span.text=r['text'];cursor+=width
    return node

def build(spec_path,out):
    spec_path,out=Path(spec_path).resolve(),Path(out).resolve()
    spec=read_json(spec_path)
    if not spec.get('nodes'): raise ValueError('A diagram needs actual nodes')
    out.mkdir(parents=True,exist_ok=True)
    spec=copy.deepcopy(spec)
    attachments=snapshot_attachments(spec,spec_path.parent,out)
    source_ids=set(); manifest=[]
    for s in spec['sources']:
        sid=identifier(s['id'])
        if sid in source_ids: raise ValueError('Duplicate source ID')
        source_ids.add(sid)
        src=Path(s['path'])
        if not src.is_absolute(): src=spec_path.parent/src
        src=src.resolve(); dest=out/'sources'/(sid+src.suffix)
        dest.parent.mkdir(exist_ok=True)
        if src!=dest: shutil.copyfile(src,dest)
        s['path']=dest.relative_to(out).as_posix()
        manifest.append({'id':sid,'snapshot':s['path'],'sha256':sha(dest),'original_path':str(src),'description':s.get('description')})
    w,h=number(spec['width_mm'],'width_mm'),number(spec['height_mm'],'height_mm')
    if not (20<=w<=1000 and 20<=h<=1000): raise ValueError('Invalid diagram dimensions')
    items=spec.get('regions',[])+spec['nodes']+spec.get('edges',[])
    ids=[identifier(i['id']) for i in items]
    if len(ids)!=len(set(ids)): raise ValueError('Duplicate semantic ID')
    bindings={i['id']:evidence(i,source_ids) for i in items}
    alltext=''.join(str(i.get('label','')) for i in items)+spec.get('title','')+spec.get('caption','')
    font=font_for(alltext,spec.get('font_family'))
    if font['missing_codepoints']: raise ValueError('Selected font lacks required glyphs')
    face=ImageFont.truetype(font['path'],100)
    f=number(spec.get('font_size',9),'font_size')*25.4/72
    if not 1.4<=f<=10: raise ValueError('Unsupported physical font size')
    edge_width=number(spec.get('edge_width_mm',.4),'edge width')
    if not .05<=edge_width<=3:raise ValueError('Invalid visible edge width')
    root=etree.Element('{'+SVG+'}svg',nsmap={None:SVG},width=f'{w}mm',height=f'{h}mm',viewBox=f'0 0 {w} {h}')
    root.set('font-family',font['family']);root.set('fill','#202c38')
    defs=element(root,'defs')
    for name in ('arrow','bar'):
        size=number(spec.get('arrow_size_mm',2.5),'arrow size')
        if not .5<=size<=5:raise ValueError('Invalid physical arrowhead size')
        marker=element(defs,'marker',id='end-'+name,viewBox='0 0 6 6',refX=6,refY=3,markerWidth=size,markerHeight=size,markerUnits='userSpaceOnUse',orient='auto')
        if name=='arrow': element(marker,'path',d='M 0 0 L 6 3 L 0 6 Z',fill='#34495e')
        else: element(marker,'path',d='M 6 0 L 6 6',fill='none',stroke='#34495e',stroke_width=1.1)
    if not spec.get('transparent',False): element(root,'rect',x=0,y=0,width=w,height=h,fill='white',id='background')
    region_group=element(root,'g',id='regions')
    regions={i['id']:i for i in spec.get('regions',[])}
    for r in regions.values():
        if r.get('role') not in ('panel','compartment','group'): raise ValueError('Region role must distinguish panels, compartments and groups')
        b=box(r)
        if not inside(b,[0,0,w,h]): raise ValueError('Region outside canvas')
        g=element(region_group,'g',id='region-'+r['id'],data_evidence=r['id'])
        element(g,'rect',x=b[0],y=b[1],width=b[2],height=b[3],rx=1.5,fill=r.get('fill','#f6f8fa'),stroke='#c1c9cf',stroke_width=.25)
        text_block(g,r.get('label',''),b[0]+2,b[1]+f*1.6,f,face,b[2]-4,anchor='start',weight='bold',gid='label-'+r['id'])
    nodes={n['id']:n for n in spec['nodes']}
    for i,n in enumerate(spec['nodes']):
        b=box(n)
        if not inside(b,[0,0,w,h]): raise ValueError('Node outside canvas: '+n['id'])
        if n.get('region') and (n['region'] not in regions or not inside(b,box(regions[n['region']]),1)):
            raise ValueError('Node not inside its declared region: '+n['id'])
        for other in spec['nodes'][:i]:
            if overlap(b,box(other)): raise ValueError('Overlapping nodes: '+n['id']+' / '+other['id'])
    edge_group=element(root,'g',id='relations'); edge_records=[]
    for e in spec.get('edges',[]):
        if e.get('relation') not in KINDS or e.get('from') not in nodes or e.get('to') not in nodes:
            raise ValueError('Unknown relation or endpoint: '+e['id'])
        if e.get('directness') not in ('direct','indirect','unspecified'):
            raise ValueError('Declare directness as direct, indirect or unspecified')
        points=route(e,nodes)
        if any(not(0<=x<=w and 0<=y<=h) for x,y in points): raise ValueError('Route outside canvas')
        for nid,n in nodes.items():
            if any(crosses_box(p,q,box(n)) for p,q in zip(points,points[1:])):
                raise ValueError('Route crosses a node interior: '+e['id']+' / '+nid)
        attrs=dict(id='edge-'+e['id'],d=path_d(points),fill='none',stroke='#34495e',stroke_width=edge_width,
                   data_from=e['from'],data_to=e['to'],data_relation=e['relation'],data_evidence=e['id'])
        if KINDS[e['relation']]: attrs['marker_end']='url(#end-'+KINDS[e['relation']]+')'
        if e['directness']=='indirect': attrs['stroke_dasharray']='1.8 1.2'
        element(edge_group,'path',**attrs)
        if e.get('label'):
            xy=e.get('label_xy')
            if not xy or len(xy)!=2: raise ValueError('Edge label needs explicit label_xy')
            text_block(edge_group,e['label'],xy[0],xy[1],f*.85,face,e.get('label_width',w/3),gid='label-'+e['id'])
        edge_records.append({'id':e['id'],'from':e['from'],'to':e['to'],'relation':e['relation'],'points_mm':points})
    node_group=element(root,'g',id='entities')
    for n in spec['nodes']:
        x,y,nw,nh=box(n)
        nf=number(n.get('font_size',f*72/25.4),'node font')*25.4/72
        pad=number(n.get('padding_mm',1),'node padding')
        if not .2<=pad<=5:raise ValueError('Invalid physical node padding')
        lines=str(n['label']).split('\n')
        if len(lines)*nf*1.25>nh-2*pad: raise ValueError('Label too tall: '+n['id'])
        g=element(node_group,'g',id='node-'+n['id'],data_evidence=n['id'])
        element(g,'rect',id='body-'+n['id'],x=x,y=y,width=nw,height=nh,rx=n.get('radius',1.3),fill=n.get('fill','#e9eff4'),stroke='#536b7d',stroke_width=.35)
        yy=y+nh/2-(len(lines)-1)*nf*.625+nf*.34
        if n.get('label_runs'):
            rich_label(g,n['label_runs'],n['label'],x+nw/2,yy,nf,face,nw-2*pad,'label-'+n['id'])
        else:
            text_block(g,n['label'],x+nw/2,yy,nf,face,nw-2*pad,gid='label-'+n['id'])
    if spec.get('title'): text_block(root,spec['title'],w/2,f*1.8,f*1.1,face,w-8,weight='bold',gid='diagram-title')
    if spec.get('caption'):
        lines=spec['caption'].split('\n')
        yy=h-3-(len(lines)-1)*f*1.25
        text_block(root,spec['caption'],w/2,yy,f*.85,face,w-8,gid='diagram-caption')
    svg=out/'figure.svg'
    etree.ElementTree(root).write(str(svg),encoding='utf-8',xml_declaration=True)
    dump(out/'diagram-spec.json',spec)
    dump(out/'source-manifest.json',manifest)
    dump(out/'diagram-map.json',{'version':1,'case_id':spec.get('case_id'),'sources':manifest,'elements':bindings,
        'edges':edge_records,'font':font,'spec_sha256':sha(out/'diagram-spec.json'),'attachments':attachments,
        'source_to_elements':{sid:[k for k,es in bindings.items() if any(e['source']==sid for e in es)] for sid in source_ids},
        'scientific_review':'Required: evidence text is supplied by the Agent, not inferred or scientifically verified by this helper.'})
    support=out/'reproduce-support'/'scripts';support.mkdir(parents=True,exist_ok=True)
    for name in ('diagram.py','diagram_audit.py','common.py','export_svg.py'):
        shutil.copyfile(Path(__file__).parent/name,support/name)
    (out/'reproduce.py').write_text("from pathlib import Path\nimport subprocess,sys\np=Path(__file__).resolve().parent\nraise SystemExit(subprocess.call([sys.executable,str(p/'reproduce-support/scripts/diagram.py'),str(p/'diagram-spec.json')]+sys.argv[1:]))\n",encoding='utf-8')
    render(svg,out,int(spec.get('dpi',300)),spec.get('transparent',False))
    from diagram_audit import audit
    result=audit(out);dump(out/'diagram-validation.json',result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('spec');parser.add_argument('--out',required=True)
    args=parser.parse_args()
    try:
        result=build(args.spec,args.out);print(f"Diagram mechanical checks passed={result['passed']}; scientific and visual review required")
        return 0 if result['passed'] else 2
    except Exception as exc:
        dump(Path(args.out)/'diagram-failure.json',{'status':'failed','error':str(exc),'partial_artifacts_retained':True})
        print(str(exc),file=sys.stderr);return 2
if __name__=='__main__': sys.exit(main())
