"""Render source-supplied line layers; never fit a model or select statistics."""
from matplotlib import colors
from common import identifier, number


def supplied_lines(ax, panel, tables, parent_colors):
    result=[]
    identifiers=set()
    for layer in panel.get('overlays',[]):
        lid=identifier(layer['id'])
        if lid in identifiers:
            raise ValueError('Duplicate overlay ID')
        identifiers.add(lid)
        if layer.get('kind')!='line':
            raise ValueError('Only source-supplied line overlays are supported')
        if not layer.get('source_locator') or not layer.get('method_note'):
            raise ValueError('A statistical overlay requires source_locator and method_note')
        data=tables[layer['source']]
        if layer.get('records') is not None:
            selected=layer['records']
            if not layer.get('selection_reason') or len(selected)!=len(set(selected)) or not set(selected)<=set(r['record'] for r in data):
                raise ValueError('Overlay selection requires valid unique records and selection_reason')
            data=[r for r in data if r['record'] in selected]
        gf=layer.get('group')
        groups=list(dict.fromkeys(str(r['values'][gf]) if gf else 'Series' for r in data))
        if not groups:
            raise ValueError('Overlay has no data')
        multiplier=number(layer.get('y_multiplier',1),'overlay y multiplier')
        if multiplier<=0 or (multiplier!=1 and not layer.get('transformation_reason')):
            raise ValueError('Overlay conversion requires a positive multiplier and explanation')
        alpha=number(layer.get('alpha',1),'overlay alpha')
        width=number(layer.get('linewidth',1.2),'overlay linewidth')
        if not 0<alpha<=1 or not 0<width<=10:
            raise ValueError('Overlay alpha or linewidth is outside the supported range')
        style=layer.get('linestyle','-')
        if style not in ('-','--','-.',':'):
            raise ValueError('Unsupported overlay line style')
        for gi,group in enumerate(groups):
            rows=[r for r in data if (str(r['values'][gf]) if gf else 'Series')==group]
            rows=sorted(rows,key=lambda r:number(r['values'][layer['x']],'overlay x'))
            xs=[number(r['values'][layer['x']],'overlay x') for r in rows]
            ys=[number(r['values'][layer['y']],'overlay y')*multiplier for r in rows]
            if len(rows)<2 or len(set(xs))!=len(xs):
                raise ValueError('A line overlay needs at least two distinct x coordinates per group')
            if panel.get('x_scale')=='log' and min(xs)<=0 or panel.get('y_scale')=='log' and min(ys)<=0:
                raise ValueError('Overlay contains nonpositive log coordinates')
            color=colors.to_hex(layer.get('colors',{}).get(group,parent_colors.get(group,'#252525')))
            gid=f"overlay-{panel['id']}-{lid}-{gi}"
            art=ax.plot(xs,ys,color=color,linewidth=width,alpha=alpha,linestyle=style,zorder=3)[0]
            art.set_gid(gid)
            fields={k:layer[k] for k in ('x','y','group') if layer.get(k)}
            result.append({'id':gid,'overlay_id':lid,'panel':panel['id'],'source':layer['source'],
                'fields':fields,'records':[r['record'] for r in rows],
                'raw_rows':[{'record':r['record'],'values':{k:r['values'][v] for k,v in fields.items()}} for r in rows],
                'group':group,'color':color,'alpha':alpha,'linewidth':width,'linestyle':style,
                'plot_x':xs,'plot_y':ys,'source_locator':layer['source_locator'],'method_note':layer['method_note']})
    return result
