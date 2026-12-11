"""Retain evidence, patch companion JSON with preconditions, and replay actual SVG edits."""
import argparse
import copy
from pathlib import Path
import shutil
import sys
from common import dump,read_json,sha

KNOWN=('figure.svg','spec.json','source-map.json','source-manifest.json','diagram-spec.json','diagram-map.json','evidence-manifest.json')

def local(base,name):
    path=(base/name).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file() or path.is_symlink():
        raise ValueError('Missing/nonlocal evidence file: '+str(name))
    return path

def json_update(data,pointer,old,new):
    if not pointer.startswith('/') or pointer=='/': raise ValueError('Use an explicit JSON pointer to an existing field')
    keys=[k.replace('~1','/').replace('~0','~') for k in pointer[1:].split('/')]
    node=data
    for k in keys[:-1]: node=node[int(k)] if isinstance(node,list) else node[k]
    k=int(keys[-1]) if isinstance(node,list) else keys[-1]
    if node[k]!=old: raise ValueError('Stale companion JSON field: '+pointer)
    node[k]=copy.deepcopy(new)

def retain_bundle(bundle,out,patch):
    bundle=Path(bundle).resolve();out=Path(out)
    names={n for n in KNOWN if (bundle/n).is_file()}
    for manifest in ('source-manifest.json','evidence-manifest.json'):
        if (bundle/manifest).exists():
            names.update(s['snapshot'] for s in read_json(bundle/manifest))
    if (bundle/'diagram-map.json').exists():
        names.update(s['snapshot'] for s in read_json(bundle/'diagram-map.json')['sources'])
    names.update(patch.get('retain_files',[]))
    names.update(j['file'] for j in patch.get('json_updates',[]))
    snapshots=[]
    # Validate every input and every JSON precondition before mutating outputs.
    staged={}
    for name in names:
        src=local(bundle,name);snapshots.append({'path':name,'sha256':sha(src)})
    for item in patch.get('json_updates',[]):
        name=item['file'];src=local(bundle,name)
        if src.suffix!='.json' or item.get('sha256')!=sha(src):raise ValueError('Stale/missing companion JSON fingerprint: '+name)
        data=staged.setdefault(name,read_json(src))
        for change in item['updates']:
            if 'old' not in change or 'new' not in change or not change.get('reason'):
                raise ValueError('JSON update needs old, new and reason')
            json_update(data,change['pointer'],change['old'],change['new'])
    for name in names:
        src=local(bundle,name)
        for dest in (out/'original-bundle'/name,out/name):
            if name=='figure.svg' and dest==out/name:continue
            dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
    for name,data in staged.items():dump(out/name,data)
    for mapping,spec in (('source-map.json','spec.json'),('diagram-map.json','diagram-spec.json')):
        if (out/mapping).exists() and (out/spec).exists():
            data=read_json(out/mapping);data['spec_sha256']=sha(out/spec);dump(out/mapping,data)
    dump(out/'retained-inputs.json',snapshots)

def finish_package(out,patch,dpi,has_bundle,change_report):
    out=Path(out);checks={}
    if has_bundle and (out/'source-map.json').exists():
        from audit import audit
        checks['chart']=audit(out);dump(out/'audit.json',checks['chart'])
    if has_bundle and (out/'diagram-map.json').exists():
        from diagram_audit import audit
        checks['diagram']=audit(out);dump(out/'diagram-validation.json',checks['diagram'])
    support=out/'edit-support';support.mkdir(exist_ok=True)
    for name in ('svg_edit.py','edit_package.py','common.py','export_svg.py','audit.py','diagram_audit.py'):
        src=Path(__file__).parent/name
        if src.exists():shutil.copyfile(src,support/name)
    dump(out/'edit-package.json',{'source_sha256':sha(out/'original.svg'),'edited_sha256':sha(out/'figure.svg'),
        'patch_sha256':sha(out/'edits.json'),'bundle':has_bundle,'dpi':dpi,'numeric_checks':checks,
        'companion_json_updates':patch.get('json_updates',[]),
        'limits':'Without a supported source map, preservation and replay do not establish numerical/scientific validity. Inspect final exports and review changed meaning.',
        'visual_review':'required'})
    (out/'reproduce.py').write_text("from pathlib import Path\nimport sys\np=Path(__file__).resolve().parent\nsys.path.insert(0,str(p/'edit-support'))\nfrom edit_package import replay_main\nraise SystemExit(replay_main(p))\n",encoding='utf-8')
    if any(not r['passed'] for r in checks.values()):
        raise ValueError('Edited artifact failed saved-output audit; update companion evidence/spec consistently and recheck')

def replay(base,out):
    base,out=Path(base).resolve(),Path(out).resolve()
    if out==base or out.is_relative_to(base):raise ValueError('Replay into a new directory outside the delivered bundle')
    meta=read_json(base/'edit-package.json')
    if sha(base/'original.svg')!=meta['source_sha256'] or sha(base/'edits.json')!=meta['patch_sha256']:
        raise ValueError('Changed replay input or patch')
    for item in read_json(base/'retained-inputs.json') if meta['bundle'] else []:
        if sha(local(base/'original-bundle',item['path']))!=item['sha256']:raise ValueError('Changed retained replay evidence')
    from svg_edit import edit
    edit(base/'original.svg',base/'edits.json',out,meta['dpi'],base/'original-bundle' if meta['bundle'] else None)
    same=sha(out/'figure.svg')==meta['edited_sha256']
    dump(out/'reproduction-check.json',{'exact_svg_bytes':same,'expected_sha256':meta['edited_sha256'],
         'actual_sha256':sha(out/'figure.svg'),'visual_review':'required for re-rendered exports'})
    if not same:raise ValueError('Replayed SVG differs from delivered edit')
    return {'exact_svg_bytes':same}

def replay_main(base):
    p=argparse.ArgumentParser(description='Replay retained original bytes plus exact SVG/JSON patches; no data refitting')
    p.add_argument('--out',required=True);a=p.parse_args()
    try:print(replay(base,a.out));return 0
    except Exception as exc:print(str(exc),file=sys.stderr);return 2
