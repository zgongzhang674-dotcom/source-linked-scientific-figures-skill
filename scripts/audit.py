"""Audit saved SVG against original table snapshots without rerunning the drawing code."""
import argparse
import math
from pathlib import Path
import re
import sys
from lxml import etree
from matplotlib import colors, colormaps
from common import dump, number, read_json, read_table, sha, audit_attachments
from export_svg import parse_svg, NS


def close(a,b,tol=.06):
    return abs(float(a)-float(b))<=tol


def pathpoints(element):
    paths = element.xpath("./s:path",namespaces=NS)
    if not paths:
        return []
    d = paths[0].get("d","")
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?",d)
    points,i,command = [],0,None
    while i<len(tokens):
        if tokens[i].isalpha():
            command=tokens[i]
            i+=1
            if command in ("z","Z"):
                continue
            if command not in ("M","L"):
                raise ValueError(f"Unsupported transformed SVG path command {command}; inspect manually")
        if i+1<len(tokens) and not tokens[i].isalpha():
            points.append([float(tokens[i]),float(tokens[i+1])])
            i+=2
        elif command not in ("z","Z"):
            raise ValueError("Malformed SVG path")
    return points


def position(panel,x,y):
    left,top,width,height = panel["svg_box_pt"]
    def fraction(value,limits,scale):
        if scale=="log":
            value,lo,hi = math.log10(value),math.log10(limits[0]),math.log10(limits[1])
        else:
            lo,hi=limits
        return (value-lo)/(hi-lo)
    return [left+width*fraction(x,panel["xlim"],panel["xscale"]),
            top+height*(1-fraction(y,panel["ylim"],panel["yscale"]))]


def rectangle_matches(actual,corners):
    """Check all corners and edge order, not just a bounding box."""
    def same(a,b):
        return all(close(x,y) for x,y in zip(a,b))
    if len(actual)==5 and same(actual[0],actual[-1]):
        actual=actual[:-1]
    if len(actual)!=4:
        return False
    for ordered in (corners,list(reversed(corners))):
        for offset in range(4):
            if all(same(pt,ordered[(i+offset)%4]) for i,pt in enumerate(actual)):
                return True
    return False


def rgb_of(element,property_name):
    candidates = element.xpath(".//s:use[@x][@y] | .//s:path[not(ancestor::s:defs)]",namespaces=NS)+[element]
    for node in candidates:
        style = dict(part.split(":",1) for part in node.get("style","").split(";") if ":" in part)
        style = {k.strip():v.strip() for k,v in style.items()}
        value = style.get(property_name,node.get(property_name))
        if value and value!="none":
            return value.lower()
    return None


def opacity_of(element):
    return float(rgb_of(element,'opacity') or rgb_of(element,'stroke-opacity') or 1)


def marker_path(element,elements):
    uses=element.xpath('.//s:use[@x][@y]',namespaces=NS)
    if len(uses)!=1:
        raise ValueError('Expected exactly one visible marker')
    ref=uses[0].get('{http://www.w3.org/1999/xlink}href',uses[0].get('href','')).lstrip('#')
    return elements[ref].get('d')


def same_marker_shape(a,b):
    # Legend markers may be larger than plotted markers. Compare normalized glyphs.
    def normalize(path):
        tokens=re.findall(r'[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',path)
        scale=max(abs(float(t)) for t in tokens if not t.isalpha()) or 1
        return [t if t.isalpha() else float(t)/scale for t in tokens]
    left,right=normalize(a),normalize(b)
    return len(left)==len(right) and all(x==y if isinstance(x,str) or isinstance(y,str) else close(x,y,1e-5) for x,y in zip(left,right))


def audit(out):
    out=Path(out)
    mapping=read_json(out/"source-map.json")
    spec=read_json(out/"spec.json")
    svg=parse_svg(out/"figure.svg")
    ids=svg.xpath("//@id")
    elements={e.get("id"):e for e in svg.getroot().iter() if e.get("id")}
    errors,checks=[],[]
    errors.extend(audit_attachments(out,spec,mapping.get('attachments',[])))
    if len(ids)!=len(set(ids)):
        errors.append("Duplicate SVG IDs")
    if sha(out/"spec.json")!=mapping["spec_sha256"]:
        errors.append("Spec changed since figure generation")
    sources={s["id"]:s for s in spec["sources"]}
    tables={sid:read_table(out/s["path"],s) for sid,s in sources.items()}
    for source in mapping["sources"]:
        if sha(out/source["snapshot"])!=source["sha256"]:
            errors.append("Source fingerprint mismatch: "+source["id"])
    panels={p["panel"]:p for p in mapping["panels"]}
    marks={m["id"]:m for m in mapping["marks"]}
    originals={p['id']:p for p in spec['panels']}
    expected_ids={f"mark-{p['id']}-r{r['record']}" for p in spec['panels'] for r in tables[p['source']]
                  if p.get('records') is None or r['record'] in p['records']}
    if set(marks)!=expected_ids or len(marks)!=len(mapping['marks']):
        errors.append('Mark coverage differs from source records selected by the spec')
    for pid,panel in panels.items():
        if panel['spec']!=originals.get(pid):
            errors.append('Mapped panel specification differs from original spec: '+pid)
        if mapping.get('label_checks_version'):
            p=originals[pid]
            for key,want in [('panel-title-'+pid,p.get('title',pid.upper())),('axis-x-label-'+pid,p.get('x_label','')),('axis-y-label-'+pid,p.get('y_label',''))]:
                actual='\n'.join(''.join(t.itertext()) for t in elements[key].xpath('.//s:text',namespaces=NS)) if key in elements else ''
                if actual!=want:errors.append('Saved axis/title label differs from specification: '+key)
    expected_reverse={}
    for mark in mapping["marks"]:
        gid=mark["id"]
        try:
            element=elements[gid]
            if element.get("transform") or any(parent.get("transform") for parent in element.iterancestors()):
                raise ValueError("Unexpected transform on mark or ancestor")
            panel=panels[mark["panel"]]
            p=panel["spec"]
            source=mark["source"]
            if source!=p["source"]:
                raise ValueError("Panel source differs from mapping source")
            row=tables[source][mark["record"]-1]["values"]
            for channel,column in mark["fields"].items():
                if column!=p[channel] or row[column]!=mark["raw"][channel]:
                    raise ValueError(f"Raw cell mismatch for {channel}/{column}")
            for column in set(mark["fields"].values())|set(mark.get("box_fields",{}).values()):
                expected_reverse.setdefault(f"{source}:{mark['record']}:{column}",[]).append(gid)
            group=str(row[p["group"]]) if p.get("group") else "Series"
            if mark["group"]!=group:
                raise ValueError("Group assignment mismatch")
            kind=mark["kind"]
            mult=float(p.get("y_multiplier",1))
            if kind in ("bar","box","heatmap"):
                x=panel["categories"].index(str(row[p["x"]]))
                if kind!="heatmap":
                    x+=(panel["groups"].index(group)-(len(panel["groups"])-1)/2)*.8/len(panel["groups"])
            else:
                x=number(row[p["x"]],gid+" x")
            if not close(x,mark["plot_x"],1e-10):
                raise ValueError("Mapped x value differs from source")
            if kind=="heatmap":
                y=panel["row_categories"].index(str(row[p["y"]]))
                value=number(row[p["value"]],gid+" value")*mult
                if not close(value,mark["value"],1e-10):
                    raise ValueError("Heatmap mapped value differs from source")
                expected=[position(panel,x-.5,y-.5),position(panel,x+.5,y-.5),position(panel,x+.5,y+.5),position(panel,x-.5,y+.5)]
                actual=pathpoints(element)
                if not rectangle_matches(actual,expected):
                    raise ValueError("Heatmap cell geometry mismatch")
                scale=panel["color_scale"]
                color=colors.to_hex(colormaps[scale["cmap"]](colors.Normalize(scale["vmin"],scale["vmax"])(value)))
            elif kind=="box":
                values={k:number(row[c],gid+" "+c)*mult for k,c in p["box"].items()}
                if any(not close(v,mark["box"][k],1e-10) for k,v in values.items()):
                    raise ValueError("Box mapped statistics differ from source")
                actual=pathpoints(element)
                q1,q3=position(panel,x,values["q1"])[1],position(panel,x,values["q3"])[1]
                halfwidth=.325/len(panel["groups"])
                corners=[position(panel,x-halfwidth,values["q1"]),position(panel,x+halfwidth,values["q1"]),position(panel,x+halfwidth,values["q3"]),position(panel,x-halfwidth,values["q3"])]
                if not rectangle_matches(actual,corners):
                    raise ValueError("Box quartile geometry mismatch")
                median=pathpoints(elements[gid+"-medians0"])
                if not median or not all(close(pt[1],position(panel,x,values["med"])[1]) for pt in median):
                    raise ValueError("Box median geometry mismatch")
                for i,key in enumerate(("whislo","whishi")):
                    cap=pathpoints(elements[gid+"-caps"+str(i)])
                    if not cap or not all(close(pt[1],position(panel,x,values[key])[1]) for pt in cap):
                        raise ValueError("Box whisker cap mismatch")
                color=panel["colors"][group]
            else:
                y=number(row[p["y"]],gid+" y")*mult
                if not close(y,mark["plot_y"],1e-10):
                    raise ValueError("Mapped y value differs from source")
                expected=position(panel,x,y)
                if kind=="bar":
                    pts=pathpoints(element)
                    zero=position(panel,x,0)[1]
                    halfwidth=.36/len(panel["groups"])
                    corners=[position(panel,x-halfwidth,0),position(panel,x+halfwidth,0),position(panel,x+halfwidth,y),position(panel,x-halfwidth,y)]
                    if not rectangle_matches(pts,corners):
                        raise ValueError("Bar position/height differs from source-mapped value")
                else:
                    uses=element.xpath(".//s:use[@x][@y]",namespaces=NS)
                    if len(uses)!=1 or not close(uses[0].get("x"),expected[0]) or not close(uses[0].get("y"),expected[1]):
                        raise ValueError("Point position differs from source-mapped value")
                    if 'marker_svg_path' in mark and marker_path(element,elements)!=mark['marker_svg_path']:
                        raise ValueError('Saved marker shape differs from its recorded glyph')
                    if not close(opacity_of(element),float(p.get('marker_alpha',1)),1e-7):
                        raise ValueError('Point opacity differs from spec')
                interval=None
                if p.get("error"):
                    err=number(row[p["error"]],gid+" error")*mult
                    interval=[y-err,y+err]
                elif p.get("error_low"):
                    interval=[number(row[p[k]],gid+" "+k)*mult for k in ("error_low","error_high")]
                if interval is not None:
                    pts=pathpoints(elements[gid+"-error"])
                    expected_interval=[position(panel,x,v) for v in interval]
                    if len(pts)!=2 or any(not close(a,b) for pt,ex in zip(pts,expected_interval) for a,b in zip(pt,ex)):
                        raise ValueError("Error-bar endpoints differ from source")
                x_interval=None
                if p.get('x_error'):
                    err=number(row[p['x_error']],gid+' x error');x_interval=[x-err,x+err]
                elif p.get('x_error_low'):
                    x_interval=[number(row[p[k]],gid+' '+k) for k in ('x_error_low','x_error_high')]
                if x_interval is not None:
                    pts=pathpoints(elements[gid+'-x-error'])
                    expected_interval=[position(panel,v,y) for v in x_interval]
                    if len(pts)!=2 or any(not close(a,b) for pt,ex in zip(pts,expected_interval) for a,b in zip(pt,ex)):
                        raise ValueError('Horizontal error-bar endpoints differ from source')
                color=panel["colors"][group]
            actual_color=rgb_of(element,"fill" if kind in ("bar","box","heatmap") else "stroke")
            if actual_color is None or colors.to_hex(actual_color)!=colors.to_hex(color):
                raise ValueError(f"Series/color encoding mismatch: {actual_color} != {color}")
            checks.append({"id":gid,"raw_cells":True,"saved_svg_geometry":True,"color_encoding":True})
        except Exception as exc:
            errors.append(gid+": "+str(exc))
    overlay_checks=[]
    for layer in mapping.get('overlays',[]):
        try:
            panel=panels[layer['panel']]
            p=next(p for p in originals[layer['panel']].get('overlays',[]) if p['id']==layer['overlay_id'])
            if p['source']!=layer['source'] or not p.get('source_locator') or not p.get('method_note'):
                raise ValueError('Overlay source or provenance differs from spec')
            fields={k:p[k] for k in ('x','y','group') if p.get(k)}
            if fields!=layer['fields']:
                raise ValueError('Overlay fields differ from spec')
            rows=tables[p['source']]
            rows=[r for r in rows if p.get('records') is None or r['record'] in p['records']]
            rows=[r for r in rows if (str(r['values'][p['group']]) if p.get('group') else 'Series')==layer['group']]
            rows=sorted(rows,key=lambda r:number(r['values'][p['x']],'overlay x'))
            expected_rows=[{'record':r['record'],'values':{k:r['values'][v] for k,v in fields.items()}} for r in rows]
            if expected_rows!=layer['raw_rows'] or [r['record'] for r in rows]!=layer['records']:
                raise ValueError('Overlay raw rows differ from source')
            expected=[position(panel,number(r['values'][p['x']],'overlay x'),number(r['values'][p['y']],'overlay y')*float(p.get('y_multiplier',1))) for r in rows]
            element=elements[layer['id']]
            if element.get('transform') or any(parent.get('transform') for parent in element.iterancestors()):
                raise ValueError('Unexpected overlay transform')
            actual=pathpoints(element)
            if len(actual)!=len(expected) or any(not close(a,b) for pt,ex in zip(actual,expected) for a,b in zip(pt,ex)):
                raise ValueError('Overlay line differs from source-supplied coordinates')
            expected_color=p.get('colors',{}).get(layer['group'],panel['colors'].get(layer['group'],'#252525'))
            if colors.to_hex(rgb_of(element,'stroke'))!=colors.to_hex(expected_color):
                raise ValueError('Overlay color differs from spec')
            if not close(opacity_of(element),float(p.get('alpha',1)),1e-7):
                raise ValueError('Overlay opacity differs from spec')
            for r in rows:
                for column in set(fields.values()):
                    expected_reverse.setdefault(f"{p['source']}:{r['record']}:{column}",[]).append(layer['id'])
            overlay_checks.append({'id':layer['id'],'source_coordinates_checked':len(rows)})
        except Exception as exc:
            errors.append(layer['id']+': '+str(exc))
    expected_overlay_keys={(p['id'],layer['id'],g) for p in spec['panels'] for layer in p.get('overlays',[])
        for g in dict.fromkeys(str(r['values'][layer['group']]) if layer.get('group') else 'Series' for r in tables[layer['source']]
            if layer.get('records') is None or r['record'] in layer['records'])}
    actual_overlay_keys=[(layer['panel'],layer['overlay_id'],layer['group']) for layer in mapping.get('overlays',[])]
    if set(actual_overlay_keys)!=expected_overlay_keys or len(actual_overlay_keys)!=len(expected_overlay_keys):
        errors.append('Overlay coverage differs from spec')
    if mapping["source_to_marks"]!=expected_reverse:
        errors.append("Reverse source-to-mark mapping is inconsistent")
    for panel in mapping["panels"]:
        if panel["series_legend"]:
            try:
                labels=["".join(el.itertext()) for el in elements["legend-"+panel["panel"]].xpath(".//s:text",namespaces=NS)]
                wanted=([panel['legend_title']] if panel.get('legend_title') else [])+panel["series_legend"]
                if labels!=wanted:
                    errors.append("Legend labels/order mismatch: "+panel["panel"])
                for i,group in enumerate(panel['series_legend']):
                    key=f"legend-symbol-{panel['panel']}-{i}"
                    if key not in elements:
                        continue # Compatibility with already generated v1 artifacts.
                    symbol=elements[key]
                    if colors.to_hex(rgb_of(symbol,'stroke'))!=colors.to_hex(panel['colors'][group]):
                        errors.append('Legend symbol color mismatch: '+key)
                    representative=next(m for m in mapping['marks'] if m['panel']==panel['panel'] and m['group']==group)
                    if representative.get('marker_svg_path') and not same_marker_shape(marker_path(symbol,elements),representative['marker_svg_path']):
                        errors.append('Legend marker shape mismatch: '+key)
                    if representative['kind'] in ('scatter','line') and not close(opacity_of(symbol),panel.get('marker_alpha',1),1e-7):
                        errors.append('Legend opacity mismatch: '+key)
            except KeyError:
                errors.append("Missing series legend: "+panel["panel"])
        for line in panel.get("lines",[]):
            expected=[]
            for record in line["records"]:
                row=tables[panel["spec"]["source"]][record-1]["values"]
                p=panel["spec"]
                expected.append(position(panel,float(row[p["x"]]),float(row[p["y"]])*float(p.get("y_multiplier",1))))
            actual=pathpoints(elements[line["id"]]) if line["id"] in elements else []
            if len(actual)!=len(expected) or any(not close(a,b) for pt,ex in zip(actual,expected) for a,b in zip(pt,ex)):
                errors.append("Line connections differ from source sequence: "+line["id"])
    return {"passed":not errors,"errors":errors,"checked_marks":len(checks),"expected_marks":len(mapping["marks"]),
            "checks":checks,"checked_overlays":len(overlay_checks),"overlay_checks":overlay_checks,
            "limitations":["Source interpretation and statistical validity require scientific review", "Independent axis calibration and all visual overlaps require inspection", "Marker glyph identity is checked against saved provenance and legend, not a new rendering", "Arbitrary externally authored SVG transforms are reported, not silently accepted"]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir")
    args=parser.parse_args()
    try:
        report=audit(args.output_dir)
    except Exception as exc:
        report={"passed":False,"errors":[str(exc)]}
    dump(Path(args.output_dir)/"audit.json",report)
    print(f"Audit passed={report['passed']}; errors={len(report['errors'])}")
    for error in report["errors"]:
        print(error)
    return 0 if report["passed"] else 2


if __name__=="__main__":
    sys.exit(main())
