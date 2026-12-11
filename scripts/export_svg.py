"""Render actual SVG and report actual export properties; never certify untested compliance."""
import argparse
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from lxml import etree
from common import dump, sha, versions

NS = {"s": "http://www.w3.org/2000/svg"}


def parse_svg(path):
    parser = etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=False)
    tree = etree.parse(str(path), parser)
    if tree.getroot().tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Not an SVG document")
    return tree


def inches(value):
    match = re.fullmatch(r"\s*([0-9.]+)\s*(mm|cm|in|pt|px)?\s*", value or "")
    if not match:
        raise ValueError(f"SVG needs explicit physical width/height, got {value!r}")
    number, unit = float(match[1]), match[2] or "px"
    return number * {"mm": 1/25.4, "cm": 1/2.54, "in": 1, "pt": 1/72, "px": 1/96}[unit]


def pdf_fonts(pdf):
    from pypdf import PdfReader
    reader = PdfReader(str(pdf))
    fonts = []
    for page in reader.pages:
        resources = page.get("/Resources", {})
        if hasattr(resources, "get_object"):
            resources = resources.get_object()
        entries = resources.get("/Font", {})
        if hasattr(entries, "get_object"):
            entries = entries.get_object()
        for key, entry in entries.items():
            obj = entry.get_object()
            descendants = obj.get("/DescendantFonts", [obj])
            embedded = True
            for font in descendants:
                font = font.get_object() if hasattr(font, "get_object") else font
                desc = font.get("/FontDescriptor")
                desc = desc.get_object() if desc is not None else {}
                embedded = embedded and any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))
            fonts.append({"resource": key, "name": str(obj.get("/BaseFont", "")), "embedded": embedded})
    return reader, fonts


def inspect_exports(svg, pdf, png, dpi, width_in, height_in):
    from PIL import Image
    root = parse_svg(svg).getroot()
    reader, fonts = pdf_fonts(pdf)
    texts = root.xpath("//s:text", namespaces=NS)
    ids = root.xpath("//@id")
    with Image.open(png) as img:
        pixels, mode, stored_dpi = list(img.size), img.mode, list(img.info.get("dpi", []))
    expected = [round(width_in*dpi), round(height_in*dpi)]
    pdf_size = [float(reader.pages[0].mediabox.width), float(reader.pages[0].mediabox.height)]
    report = {
        "files": {Path(p).name: {"sha256": sha(p), "bytes": Path(p).stat().st_size} for p in (svg, pdf, png)},
        "svg": {"editable_text_nodes": len(texts), "ids": len(ids), "unique_ids": len(ids)==len(set(ids)),
                "raster_images": len(root.xpath("//s:image", namespaces=NS)), "font_embedding": "not_embedded; install recorded compatible fonts"},
        "png": {"pixels": pixels, "expected_pixels": expected, "mode": mode, "dpi": stored_dpi,
                "pixel_size_ok": all(abs(a-b)<=1 for a,b in zip(pixels,expected)),
                "dpi_ok": len(stored_dpi)==2 and all(abs(d-dpi)<0.1 for d in stored_dpi)},
        "pdf": {"pages": len(reader.pages), "size_pt": pdf_size, "fonts": fonts,
                "dimensions_ok": all(abs(a-b*72)<0.1 for a,b in zip(pdf_size,[width_in,height_in])),
                "all_fonts_embedded": bool(fonts) and all(f["embedded"] for f in fonts),
                "extracted_text": "\n".join(p.extract_text() or "" for p in reader.pages)},
        "color": {"declared": "RGB/RGBA", "cmyk_verified": False, "icc_profile_verified": False},
        "visual_review": "pending_agent_inspection", "software": versions()
    }
    return report


def render(svg, out, dpi=300, transparent=False):
    import cairosvg
    from PIL import Image
    svg, out = Path(svg).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = parse_svg(svg).getroot()
    width_in, height_in = inches(root.get("width")), inches(root.get("height"))
    if not (0 < width_in <= 100 and 0 < height_in <= 100 and 36 <= dpi <= 2400):
        raise ValueError("Invalid physical dimensions or DPI")
    # External references and script execution are not part of figure delivery.
    for node in root.iter():
        if not isinstance(node.tag, str):
            continue
        if etree.QName(node).localname in ("script", "foreignObject"):
            raise ValueError("Unsupported active SVG content")
        for key, value in node.attrib.items():
            if etree.QName(key).localname == "href" and not value.startswith(("#", "data:image/")):
                raise ValueError("External SVG href must be made local/self-contained before export")
    target = out / "figure.svg"
    if svg != target:
        shutil.copyfile(svg, target)
    pdf, png = out / "figure.pdf", out / "figure.png"
    cairosvg.svg2pdf(url=str(target), write_to=str(pdf), background_color=None if transparent else "white")
    cairosvg.svg2png(url=str(target), write_to=str(png), output_width=round(width_in*dpi),
                    output_height=round(height_in*dpi), background_color=None if transparent else "white")
    with Image.open(png) as img:
        img.load()
        img.save(png, dpi=(dpi,dpi))
    report = inspect_exports(target,pdf,png,dpi,width_in,height_in)
    # Render the PDF itself where Poppler is available; do not substitute the SVG preview.
    if shutil.which("pdftoppm"):
        proc = subprocess.run(["pdftoppm","-f","1","-singlefile","-scale-to","1600","-png",str(pdf),str(out/"pdf-preview")],
                              capture_output=True, text=True, timeout=90)
        report["pdf"]["preview"] = "pdf-preview.png" if proc.returncode==0 else None
        report["pdf"]["render_error"] = proc.stderr.strip() or None
    else:
        report["pdf"]["preview"] = None
        report["pdf"]["render_error"] = "pdftoppm unavailable; inspect with another actual PDF renderer"
    dump(out/"export-checks.json",report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg")
    parser.add_argument("--out",required=True)
    parser.add_argument("--dpi",type=int,default=300)
    parser.add_argument("--transparent",action="store_true")
    args = parser.parse_args()
    try:
        result = render(args.svg,args.out,args.dpi,args.transparent)
        print(f"Exported SVG/PDF/PNG to {args.out}; visual inspection still required")
        if not result["png"]["pixel_size_ok"] or not result["pdf"]["dimensions_ok"]:
            return 2
        return 0
    except Exception as exc:
        dump(Path(args.out)/"export-failure.json",{"status":"failed","error":str(exc)})
        print(str(exc),file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
