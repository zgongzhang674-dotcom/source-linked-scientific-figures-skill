"""Apply exact-ID edits with source/hash and old-value preconditions; retain original bytes."""
import argparse
import copy
from pathlib import Path
import shutil
import sys
from lxml import etree
from common import dump, read_json, sha
from export_svg import parse_svg, render


def signatures(tree):
    # Each element's own content is compared, so untouched descendants remain measurable.
    out={}
    for element in tree.getroot().iter():
        if not isinstance(element.tag,str):
            continue
        out[tree.getpath(element)]={"tag":element.tag,"attributes":dict(element.attrib),"text":element.text,"tail":element.tail}
    return out


def edit(source,patch_path,out,dpi=300):
    source,patch_path,out=Path(source).resolve(),Path(patch_path).resolve(),Path(out).resolve()
    patch=read_json(patch_path)
    if patch.get("source_sha256")!=sha(source):
        raise ValueError("Source fingerprint missing or stale; inspect the actual original before editing")
    tree=parse_svg(source)
    before=signatures(tree)
    ids=tree.xpath("//@id")
    if len(ids)!=len(set(ids)):
        raise ValueError("Ambiguous duplicate SVG IDs; resolve explicitly first")
    nodes={e.get("id"):e for e in tree.getroot().iter() if e.get("id")}
    changes=[]
    for op in patch["operations"]:
        if not op.get("reason") or not op.get("source_locator"):
            raise ValueError("Every edit needs reason and source_locator (workorder for style edits)")
        node=nodes[op["id"]]
        mode=op["op"]
        if "old" not in op:
            raise ValueError("Every edit needs an explicit expected old value, including null")
        if mode=="text":
            if etree.QName(node).localname not in ("text","tspan") or len(node):
                raise ValueError("Text edits target a leaf text/tspan; preserve compound text structure")
            old=node.text
            if old!=op["old"]:
                raise ValueError("Stale text precondition: "+op["id"])
            node.text=str(op["new"])
        elif mode=="attribute":
            key=op["attribute"]
            if key in ("id","href","{http://www.w3.org/1999/xlink}href") or key.lower().startswith("on"):
                raise ValueError("Identity/external/active attributes are not scoped style edits")
            old=node.get(key)
            if old!=op["old"]:
                raise ValueError("Stale attribute precondition: "+op["id"])
            if op["new"] is None:
                node.attrib.pop(key,None)
            else:
                node.set(key,str(op["new"]))
        elif mode=="style":
            style={k.strip():v.strip() for k,v in (part.split(":",1) for part in node.get("style","").split(";") if ":" in part)}
            key=op["property"]
            old=style.get(key)
            if old!=op["old"]:
                raise ValueError("Stale style precondition: "+op["id"])
            if op["new"] is None:
                style.pop(key,None)
            else:
                style[key]=str(op["new"])
            node.set("style","; ".join(k+": "+v for k,v in style.items()))
        else:
            raise ValueError("Supported patch operations: text, attribute, style")
        changes.append({"id":op["id"],"path":tree.getpath(node),"operation":op,"actor":"agent","human_confirmation":None})
    after=signatures(tree)
    changed=[path for path in before if before[path]!=after.get(path)]
    allowed={change["path"] for change in changes}
    if set(changed)-allowed or set(before)!=set(after):
        raise ValueError("Patch altered untargeted structure")
    out.mkdir(parents=True,exist_ok=True)
    original=out/"original.svg"
    if source!=original:
        shutil.copyfile(source,original)
    if patch_path!=out/"edits.json":
        shutil.copyfile(patch_path,out/"edits.json")
    # The original is rendered too, rather than reconstructed from the edited tree.
    render(original,out/"before",dpi)
    target=out/"figure.svg"
    tree.write(str(target),encoding="utf-8",xml_declaration=True)
    report={"source_sha256":sha(original),"edited_sha256":sha(target),"changes":changes,
            "changed_element_paths":changed,"untouched_element_count":len(before)-len(changed),
            "untargeted_elements_unchanged":True,"ids_preserved":sorted(ids)==sorted(tree.xpath("//@id")),
            "scientific_review":"required for changed meaning/geometry/data", "visual_review":"pending"}
    dump(out/"change-record.json",report)
    render(target,out,dpi)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("patch")
    parser.add_argument("--out",required=True)
    parser.add_argument("--dpi",type=int,default=300)
    args=parser.parse_args()
    try:
        result=edit(args.source,args.patch,args.out,args.dpi)
        print(f"Edited {len(result['changes'])} targets; preserved source and rendered before/after")
        return 0
    except Exception as exc:
        dump(Path(args.out)/"edit-failure.json",{"status":"failed","error":str(exc)})
        print(str(exc),file=sys.stderr)
        return 2


if __name__=="__main__":
    sys.exit(main())
