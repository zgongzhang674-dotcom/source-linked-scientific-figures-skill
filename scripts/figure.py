"""Source-linked Matplotlib charts with editable SVG and replayable data bindings."""
import argparse
import copy
import math
from pathlib import Path
import shutil
import sys
import textwrap
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors, font_manager
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
from matplotlib.text import Text
import numpy as np
from lxml import etree

from common import dump, font_for, identifier, number, read_json, read_table, sha, versions, snapshot_attachments
from export_svg import render
from layers import supplied_lines

ROOT = Path(__file__).resolve().parent.parent
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#444444"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X"]


def unique(values):
    return list(dict.fromkeys(values))


def ordered(values, specified, label):
    present = unique(values)
    if specified is not None:
        if len(specified)!=len(set(specified)) or set(specified)!=set(present):
            raise ValueError(f"{label} must contain each actual category exactly once")
        return specified
    return present


def field(row, name):
    if name not in row["values"]:
        raise ValueError(f"Missing column {name!r} at record {row['record']}")
    value = row["values"][name]
    if value is None or str(value).strip()=="":
        raise ValueError(f"Missing value in column {name!r}, record {row['record']}")
    return value


def num(row,name):
    return number(field(row,name),f"record {row['record']}, field {name}")


def limits(row,p,mult):
    y = num(row,p["y"])*mult
    if p.get("error"):
        err = num(row,p["error"])*mult
        if err < 0:
            raise ValueError("Uncertainty magnitude cannot be negative")
        return y-err,y+err
    if p.get("error_low") or p.get("error_high"):
        lo,hi = num(row,p["error_low"])*mult,num(row,p["error_high"])*mult
        if not lo <= y <= hi:
            raise ValueError("Supplied interval must bracket the supplied value")
        return lo,hi
    return None


def horizontal_limits(row,p):
    x=num(row,p['x'])
    if p.get('x_error'):
        err=num(row,p['x_error'])
        if err<0:
            raise ValueError('Horizontal uncertainty magnitude cannot be negative')
        return x-err,x+err
    if p.get('x_error_low') or p.get('x_error_high'):
        lo,hi=num(row,p['x_error_low']),num(row,p['x_error_high'])
        if not lo<=x<=hi:
            raise ValueError('Supplied horizontal interval must bracket x')
        return lo,hi
    return None


def build(spec_path,out):
    spec_path,out = Path(spec_path).resolve(),Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    spec = read_json(spec_path)
    if not isinstance(spec.get("panels"),list) or not spec["panels"]:
        raise ValueError("Spec needs a nonempty panels list")
    panel_ids = [identifier(p["id"]) for p in spec["panels"]]
    if len(set(panel_ids))!=len(panel_ids):
        raise ValueError("Duplicate panel IDs")
    tables, manifest = {},[]
    normalized = copy.deepcopy(spec)
    for source in normalized["sources"]:
        sid = identifier(source["id"])
        if sid in tables:
            raise ValueError("Duplicate source ID")
        path = Path(source["path"])
        if not path.is_absolute():
            path = spec_path.parent/path
        path = path.resolve()
        dest = out/"sources"/(sid+path.suffix.lower())
        dest.parent.mkdir(exist_ok=True)
        if path!=dest:
            shutil.copyfile(path,dest)
        source["path"] = str(dest.relative_to(out))
        records = read_table(dest,source)
        tables[sid] = records
        manifest.append({"id":sid,"original_path":str(path),"snapshot":source["path"],"sha256":sha(dest),
                         "records":len(records),"sheet":source.get("sheet"),"description":source.get("description"),
                         "upstream_evidence":source.get("upstream_evidence",[]),
                         "locator_convention":"record is 1-based data record; table_row is 1-based including header; CSV multiline records are not physical text lines"})
    attachments=snapshot_attachments(normalized,spec_path.parent,out)
    dump(out/"spec.json",normalized)
    dump(out/"source-manifest.json",manifest)
    width,height = number(spec.get("width_mm",180),"width_mm"),number(spec.get("height_mm",110),"height_mm")
    dpi = int(spec.get("dpi",300))
    if not (20 <= width <= 1000 and 20 <= height <= 1000 and 36 <= dpi <= 2400):
        raise ValueError("Unsupported dimensions/DPI")
    style_files = [ROOT/"styles"/"science.mplstyle.txt",ROOT/"styles"/"no-latex.mplstyle.txt"]
    plt.style.use([str(p) for p in style_files])
    # Context-specific overrides: editable text, declared dimensions, multilingual labels.
    plt.rcParams.update({"svg.fonttype":"none","svg.hashsalt":"source-linked-figures-v1",
                         "pdf.fonttype":42,"text.usetex":False,"axes.formatter.use_mathtext":False,
                         "savefig.bbox":None,"font.size":spec.get("font_size",9),"axes.unicode_minus":False,
                         "axes.spines.top":False,"axes.spines.right":False,"xtick.top":False,"ytick.right":False,
                         "xtick.minor.visible":False,"ytick.minor.visible":False,"path.simplify":False})
    alltext = "0123456789.-+e"+str(spec.get("title",""))+str(spec.get("subtitle",""))+str(spec.get("caption",""))
    for p in spec["panels"]:
        alltext += "".join(str(v) for v in p.values())
        for r in tables[p["source"]]:
            alltext += "".join(str(v) for v in r["values"].values())
    font = font_for(alltext,spec.get("font_family"))
    plt.rcParams["font.family"] = font["family"]
    cols = int(spec.get("columns",min(2,len(spec["panels"]))))
    if cols<1 or cols>len(spec["panels"]):
        raise ValueError("columns must be between 1 and panel count")
    rows = math.ceil(len(spec["panels"])/cols)
    fig,axes = plt.subplots(rows,cols,figsize=(width/25.4,height/25.4),dpi=72,squeeze=False,layout="constrained")
    if spec.get("title") or spec.get("subtitle"):
        title="\n".join(str(spec[k]) for k in ("title","subtitle") if spec.get(k))
        fig.suptitle(title,fontsize=spec.get("font_size",9)+1)
    if spec.get("caption"):
        # A bottom decoration participates in constrained-layout via supxlabel.
        fig.supxlabel("\n".join(textwrap.wrap(spec["caption"],max(35,int(width/1.7)))),fontsize=spec.get("font_size",9)-1)
    bindings,axis_records,notices,overlays = [],[],[],[]
    for ax in axes.flat[len(spec["panels"]):]:
        ax.set_visible(False)
    for p,ax in zip(spec["panels"],axes.flat):
        pid,kind = p["id"],p["kind"]
        if kind not in ("bar","line","scatter","heatmap","box"):
            raise ValueError(f"Unsupported chart kind {kind}; use native plotting plus the same evidence contract")
        data = tables[p["source"]]
        if p.get("records") is not None:
            if not p.get("selection_reason"):
                raise ValueError("Explicit row selection requires selection_reason")
            selected = p["records"]
            if len(selected)!=len(set(selected)) or not set(selected)<=set(r["record"] for r in data):
                raise ValueError("Invalid selected record numbers")
            data = [r for r in data if r["record"] in selected]
            if not data:
                raise ValueError("Selection contains no rows")
        mult = number(p.get("y_multiplier",1),"y_multiplier")
        if mult<=0 or (mult!=1 and not p.get("transformation_reason")):
            raise ValueError("Positive unit multiplier and explanation required")
        if p.get("error") or p.get("error_low") or p.get("error_high"):
            if not p.get("error_kind"):
                raise ValueError("Supply error_kind from the source; SD/SEM/CI are not interchangeable")
            if p.get("error") and (p.get("error_low") or p.get("error_high")):
                raise ValueError("Use error magnitude OR interval endpoints")
        if p.get('x_error') or p.get('x_error_low') or p.get('x_error_high'):
            if kind not in ('scatter','line') or not p.get('x_error_kind'):
                raise ValueError('Horizontal errors require numerical scatter/line axes and x_error_kind')
            if p.get('x_error') and (p.get('x_error_low') or p.get('x_error_high')):
                raise ValueError('Use horizontal magnitude OR interval endpoints')
        groupfield = p.get("group")
        groups = ordered([str(field(r,groupfield)) if groupfield else "Series" for r in data],p.get("group_order"),"group_order")
        palette = p.get("colors",{})
        color_map = {g:colors.to_hex(palette.get(g,COLORS[i%len(COLORS)])) for i,g in enumerate(groups)}
        marker_map = {g:p.get("markers",{}).get(g,MARKERS[i%len(MARKERS)]) for i,g in enumerate(groups)}
        if any(m not in MARKERS+["<",">","*","+","x"] for m in marker_map.values()):
            raise ValueError("Unsupported marker; use an explicit standard marker")
        alpha=number(p.get("marker_alpha",1),"marker_alpha")
        if not 0<alpha<=1:
            raise ValueError("marker_alpha must be greater than 0 and at most 1")
        for c in color_map.values():
            colors.to_rgba(c)
        categories = ordered([str(field(r,p["x"])) for r in data],p.get("category_order"),"category_order") if kind in ("bar","box","heatmap") else []
        ycategories = ordered([str(field(r,p["y"])) for r in data],p.get("row_order"),"row_order") if kind=="heatmap" else []
        if kind in ("bar","heatmap","box"):
            keys = [(str(field(r,p["x"])),str(field(r,p["y"])) if kind=="heatmap" else (str(field(r,groupfield)) if groupfield else "Series")) for r in data]
            if len(keys)!=len(set(keys)):
                raise ValueError("Duplicate categorical marks; do not silently aggregate replicates")
        ax.set_gid("panel-"+pid)
        ax.set_title(p.get("title",pid.upper()),loc="left",fontweight=p.get("title_weight","bold")).set_gid('panel-title-'+pid)
        ax.xaxis.label.set_gid('axis-x-label-'+pid)
        ax.yaxis.label.set_gid('axis-y-label-'+pid)
        if "x_label" not in p or "y_label" not in p:
            raise ValueError("Explicit x_label and y_label are required; include source units where applicable")
        ax.set_xlabel(p["x_label"])
        ax.set_ylabel(p["y_label"])
        axisrec = {"panel":pid,"kind":kind,"spec":p,"categories":categories,"row_categories":ycategories,
                   "groups":groups,"colors":color_map,"markers":marker_map,"marker_alpha":alpha,
                   "legend_title":p.get("legend_title",""),"series_legend":groups if groupfield else []}
        if p.get("grid"):
            ax.grid(True,color="#e8e8e8",linewidth=.5)
            ax.set_axisbelow(True)
        extrema,x_extrema = [],[]
        series_lines = {}
        if kind=="heatmap":
            values = [num(r,p["value"])*mult for r in data]
            norm = colors.Normalize(vmin=p.get("vmin",min(values)),vmax=p.get("vmax",max(values)))
            if norm.vmin==norm.vmax:
                norm = colors.Normalize(vmin=norm.vmin-0.5,vmax=norm.vmax+0.5)
            if (min(values)<norm.vmin or max(values)>norm.vmax) and not p.get("clipping_reason"):
                raise ValueError("Color range clips data; supply task-authorized clipping_reason")
            cmap = matplotlib.colormaps[p.get("cmap","viridis")]
            axisrec["color_scale"] = {"vmin":norm.vmin,"vmax":norm.vmax,"cmap":p.get("cmap","viridis")}
        for row in data:
            record = row["record"]
            gid = f"mark-{pid}-r{record}"
            group = str(field(row,groupfield)) if groupfield else "Series"
            gi = groups.index(group)
            fields = {channel:p[channel] for channel in ("x","y","group","error","error_low","error_high","x_error","x_error_low","x_error_high","n","value") if p.get(channel)}
            bind = {"id":gid,"panel":pid,"kind":kind,"source":p["source"],"record":record,"table_row":row["table_row"],
                    "fields":fields,"raw":{k:field(row,v) for k,v in fields.items()},"group":group}
            color = color_map[group]
            slot = (gi-(len(groups)-1)/2)*0.8/len(groups)
            if p.get("n") and num(row,p["n"])<=0:
                raise ValueError("Sample size must be positive when provided")
            if kind=="heatmap":
                x,y = categories.index(str(field(row,p["x"]))),ycategories.index(str(field(row,p["y"])))
                value = num(row,p["value"])*mult
                color = colors.to_hex(cmap(norm(value)),keep_alpha=False)
                art = Rectangle((x-.5,y-.5),1,1,facecolor=color,edgecolor="white",linewidth=.6)
                ax.add_patch(art)
                bind.update({"value":value,"plot_x":x,"plot_y":y,"color":color})
                if p.get("show_values"):
                    rgb = colors.to_rgb(color)
                    label = ax.text(x,y,format(value,p.get("value_format",".3g")),ha="center",va="center",color="white" if sum(rgb)<1.5 else "black")
                    label.set_gid("label-"+gid)
            elif kind=="box":
                boxfields = p["box"]
                values = {k:num(row,boxfields[k])*mult for k in ("q1","med","q3","whislo","whishi")}
                if not values["whislo"]<=values["q1"]<=values["med"]<=values["q3"]<=values["whishi"]:
                    raise ValueError("Invalid precomputed box summary ordering")
                x = categories.index(str(field(row,p["x"])))+slot
                artists = ax.bxp([values],positions=[x],widths=.65/len(groups),patch_artist=True,showfliers=False,manage_ticks=False,
                                 boxprops={"facecolor":color,"alpha":.75},medianprops={"color":"black"})
                art = artists["boxes"][0]
                for role in ("medians","whiskers","caps"):
                    for i,item in enumerate(artists[role]):
                        item.set_gid(gid+"-"+role+str(i))
                bind.update({"plot_x":x,"box":values,"box_fields":boxfields,"color":color})
                extrema.extend(values.values())
                x_extrema.append(x)
            else:
                x = categories.index(str(field(row,p["x"])))+slot if kind=="bar" else num(row,p["x"])
                y = num(row,p["y"])*mult
                interval = limits(row,p,mult)
                extrema.extend(interval or [y])
                x_interval=horizontal_limits(row,p) if kind in ('scatter','line') else None
                x_extrema.extend(x_interval or [x])
                if kind=="bar":
                    art = ax.bar([x],[y],width=.72/len(groups),color=color,edgecolor="white",linewidth=.6)[0]
                else:
                    art = ax.plot([x],[y],linestyle="none",marker=marker_map[group],markersize=p.get("marker_size",4),color=color,alpha=alpha)[0]
                    series_lines.setdefault(group,[]).append((x,y,record))
                bind.update({"plot_x":x,"plot_y":y,"color":color})
                if kind in ("scatter","line"):
                    bind.update({"marker":marker_map[group],"alpha":alpha})
                if interval is not None:
                    lo,hi = interval
                    error_color=color if kind in ('scatter','line') else '#252525'
                    stem = ax.plot([x,x],[lo,hi],color=error_color,linewidth=.8,zorder=4)[0]
                    stem.set_gid(gid+"-error")
                    cap = ax.plot([x,x],[lo,hi],linestyle="none",marker="_",markersize=5,color=error_color,zorder=4)[0]
                    cap.set_gid(gid+"-caps")
                    bind["interval"] = [lo,hi]
                if x_interval is not None:
                    lo,hi=x_interval
                    stem=ax.plot([lo,hi],[y,y],color=color,linewidth=.8,zorder=4)[0]
                    stem.set_gid(gid+'-x-error')
                    cap=ax.plot([lo,hi],[y,y],linestyle='none',marker='|',markersize=5,color=color,zorder=4)[0]
                    cap.set_gid(gid+'-x-caps')
                    bind['x_interval']=[lo,hi]
                if p.get("show_values"):
                    label = ax.annotate(format(y,p.get("value_format",".3g")),(x,max(interval or [y])),xytext=(0,4),textcoords="offset points",ha="center",fontsize=plt.rcParams["font.size"]-1)
                    label.set_gid("label-"+gid)
            art.set_gid(gid)
            bindings.append(bind)
        if kind=="line":
            for gi,(group,points) in enumerate(series_lines.items()):
                if len({p[0] for p in points})!=len(points):
                    raise ValueError("Duplicate x within a line series; define grouping or a justified aggregation")
                points = sorted(points)
                line = ax.plot([pt[0] for pt in points],[pt[1] for pt in points],color=color_map[group],linestyle=["-","--","-.",":"][gi%4],zorder=1)[0]
                line.set_gid(f"series-{pid}-{gi}")
                axisrec.setdefault("lines",[]).append({"id":f"series-{pid}-{gi}","records":[pt[2] for pt in points],"group":group})
        panel_overlays=supplied_lines(ax,p,tables,color_map)
        if panel_overlays and kind not in ("scatter","line"):
            raise ValueError("Line overlays require numerical scatter/line axes")
        overlays.extend(panel_overlays)
        for layer in panel_overlays:
            extrema.extend(layer["plot_y"])
            x_extrema.extend(layer['plot_x'])
        if kind=="heatmap":
            ax.set_xlim(-.5,len(categories)-.5)
            ax.set_ylim(len(ycategories)-.5,-.5)
            ax.set_yticks(range(len(ycategories)),ycategories)
            ax.set_aspect("auto")
            colorbar = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm,cmap=cmap),ax=ax,pad=.03)
            if colorbar.solids is not None:
                colorbar.solids.set_rasterized(False)
            colorbar.set_label(p.get("color_label",p["value"]))
        else:
            xscale,yscale = p.get("x_scale","linear"),p.get("y_scale","linear")
            if xscale not in ("linear","log") or yscale not in ("linear","log"):
                raise ValueError("Only explicitly linear/log scales supported")
            if kind in ("bar","box") and xscale!="linear":
                raise ValueError("Categorical x cannot use log scale")
            if kind=="bar" and yscale!="linear":
                raise ValueError("Log bar baseline is undefined; use points or a task-specific implementation")
            if yscale=="log" and min(extrema)<=0:
                raise ValueError("Log y would discard nonpositive value/uncertainty")
            if xscale=="log" and min(x_extrema)<=0:
                raise ValueError("Log x would discard nonpositive values or uncertainty")
            ax.set_xscale(xscale)
            ax.set_yscale(yscale)
            if kind=="bar":
                low,high = min(0,min(extrema)),max(0,max(extrema))
                span = high-low or 1
                ax.set_ylim(low-(.15*span if low<0 else 0),high+.2*span)
            else:
                ax.margins(y=.2)
            if p.get("y_limits"):
                lo,hi = [number(v,"y_limits") for v in p["y_limits"]]
                if lo>=hi or (yscale=="log" and lo<=0):
                    raise ValueError("Invalid y limits")
                if (min(extrema)<lo or max(extrema)>hi) and not p.get("clipping_reason"):
                    raise ValueError("y_limits clip data or uncertainty")
                if kind=="bar" and not lo<=0<=hi:
                    raise ValueError("Bar y limits must include zero")
                ax.set_ylim(lo,hi)
            if p.get("x_limits"):
                lo,hi = [number(v,"x_limits") for v in p["x_limits"]]
                xs = x_extrema
                if lo>=hi or (xscale=="log" and lo<=0):
                    raise ValueError("Invalid x limits")
                if (min(xs)<lo or max(xs)>hi) and not p.get("clipping_reason"):
                    raise ValueError("x_limits clip data or uncertainty")
                ax.set_xlim(lo,hi)
        if categories:
            ax.set_xticks(range(len(categories)),categories,rotation=p.get("x_rotation",0))
        if groupfield and kind!="heatmap":
            handles = [Line2D([],[],color=color_map[g],marker=marker_map[g],alpha=alpha if kind in ("scatter","line") else 1,linestyle="-" if kind=="line" else "none",label=g) for i,g in enumerate(groups)]
            legend_options={'bbox_to_anchor':(1.02,.5),'loc':'center left'} if p.get('legend_outside') else {'loc':p.get('legend_location','best')}
            legend = ax.legend(handles=handles,title=p.get("legend_title"),fontsize=plt.rcParams["font.size"]-1,**legend_options)
            legend.set_gid("legend-"+pid)
            for i,handle in enumerate(legend.legend_handles):
                handle.set_gid(f"legend-symbol-{pid}-{i}")
        error_labels=[prefix+str(p[key]) for key,prefix in (('x_error_kind','X: '),('error_kind','Y: ')) if p.get(key)]
        if error_labels:
            ax.text(1,1.015,'; '.join(error_labels),transform=ax.transAxes,ha="right",va="bottom",fontsize=plt.rcParams["font.size"]-1).set_gid("error-kind-"+pid)
        axis_records.append(axisrec)
    fig.canvas.draw()
    # Freeze positions before the SVG renderer changes text metrics.
    fig.set_layout_engine("none")
    renderer = fig.canvas.get_renderer()
    canvas = fig.bbox
    undrawn_tick_labels=set()
    for ax in fig.axes:
        for axis in (ax.xaxis,ax.yaxis):
            lower,upper=sorted(axis.get_view_interval())
            for tick in axis.get_major_ticks()+axis.get_minor_ticks():
                if not lower<=tick.get_loc()<=upper:
                    undrawn_tick_labels.update((id(tick.label1),id(tick.label2)))
    for item in fig.findobj(match=Text):
        if item.get_visible() and item.get_text().strip() and id(item) not in undrawn_tick_labels:
            box = item.get_window_extent(renderer)
            if box.width>0 and box.height>0 and (box.x0<canvas.x0-1 or box.y0<canvas.y0-1 or box.x1>canvas.x1+1 or box.y1>canvas.y1+1):
                notices.append({"kind":"text_outside_canvas","text":item.get_text()})
    for rec,ax in zip(axis_records,axes.flat):
        pos = ax.get_position()
        wpt,hpt = width/25.4*72,height/25.4*72
        rec.update({"svg_box_pt":[pos.x0*wpt,(1-pos.y1)*hpt,pos.width*wpt,pos.height*hpt],
                    "xlim":list(ax.get_xlim()),"ylim":list(ax.get_ylim()),"xscale":ax.get_xscale(),"yscale":ax.get_yscale()})
    svg = out/"figure.svg"
    fig.savefig(svg,format="svg",metadata={"Date":None,"Creator":"Matplotlib / source-linked-scientific-figures"},bbox_inches=None,transparent=spec.get("transparent",False))
    plt.close(fig)
    # Put local provenance pointers on the actual rendered mark groups.
    parser = etree.XMLParser(resolve_entities=False,no_network=True)
    tree = etree.parse(str(svg),parser)
    elements = {e.get("id"):e for e in tree.getroot().iter() if e.get("id")}
    reverse = {}
    for bind in bindings:
        if bind["id"] not in elements:
            raise ValueError(f"Renderer did not preserve mark {bind['id']}")
        el = elements[bind["id"]]
        el.set("data-source",bind["source"])
        el.set("data-record",str(bind["record"]))
        el.set("data-map","source-map.json#"+bind["id"])
        if bind['kind'] in ('scatter','line'):
            use=el.xpath('.//s:use[@x][@y]',namespaces={'s':'http://www.w3.org/2000/svg'})[0]
            ref=use.get('{http://www.w3.org/1999/xlink}href',use.get('href','')).lstrip('#')
            bind['marker_svg_path']=elements[ref].get('d')
        for column in set(bind["fields"].values())|set(bind.get("box_fields",{}).values()):
            key = f"{bind['source']}:{bind['record']}:{column}"
            reverse.setdefault(key,[]).append(bind["id"])
    for layer in overlays:
        elements[layer['id']].set('data-source',layer['source'])
        elements[layer['id']].set('data-map','source-map.json#'+layer['id'])
        for record in layer['records']:
            for column in set(layer['fields'].values()):
                reverse.setdefault(f"{layer['source']}:{record}:{column}",[]).append(layer['id'])
    tree.write(str(svg),encoding="utf-8",xml_declaration=True)
    dump(out/"source-map.json",{"version":1,"case_id":spec.get("case_id"),"sources":manifest,
                                "panels":axis_records,"marks":bindings,"overlays":overlays,"source_to_marks":reverse,"font":font,
                                "spec_sha256":sha(out/"spec.json"),"software":versions(),
                                "attachments":attachments,"label_checks_version":1})
    # Reproduction is self-contained apart from documented standard packages/fonts.
    support = out/"reproduce-support"
    (support/"scripts").mkdir(parents=True,exist_ok=True)
    (support/"styles").mkdir(exist_ok=True)
    for name in ("figure.py","audit.py","common.py","export_svg.py","layers.py"):
        shutil.copyfile(ROOT/"scripts"/name,support/"scripts"/name)
    for path in (ROOT/"styles").iterdir():
        if path.is_file():
            shutil.copyfile(path,support/"styles"/path.name)
    (out/"reproduce.py").write_text("from pathlib import Path\nimport subprocess,sys\np=Path(__file__).resolve().parent\nraise SystemExit(subprocess.call([sys.executable,str(p/'reproduce-support/scripts/figure.py'),str(p/'spec.json')]+sys.argv[1:]))\n",encoding="utf-8")
    export = render(svg,out,dpi,spec.get("transparent",False))
    from audit import audit
    validation = audit(out)
    validation["layout_warnings"] = notices
    validation["font"] = font
    validation["scientific_review"] = "required; source interpretation is not automated"
    validation["visual_review"] = "required; inspect figure.png and actual pdf-preview.png"
    if font["missing_codepoints"]:
        validation["errors"].append("Chosen font does not cover all labels")
    validation["passed"] = not validation["errors"]
    dump(out/"validation.json",validation)
    return validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec",help="JSON figure specification; relative sources resolve beside spec")
    parser.add_argument("--out",required=True,help="New output directory for actual artifacts")
    args = parser.parse_args()
    out = Path(args.out)
    try:
        with warnings.catch_warnings(record=True) as messages:
            warnings.simplefilter("always")
            result = build(args.spec,out)
        if messages:
            dump(out/"renderer-warnings.json",[str(w.message) for w in messages])
        print(f"Created editable figure and evidence at {out}; mechanical audit passed={result['passed']}; visual/scientific review required")
        return 0 if result["passed"] else 2
    except Exception as exc:
        plt.close("all")
        dump(out/"failure.json",{"status":"failed","error_type":type(exc).__name__,"error":str(exc),"partial_artifacts_retained":True})
        print(f"Figure failed: {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    sys.exit(main())
