"""Shared I/O and explicit validation for source-linked figures. No statistical inference."""
from pathlib import Path
import csv
import hashlib
import importlib.metadata
import json
import math
import re
import shutil


def snapshot_attachments(spec,base,out):
    """Copy explicitly supplied papers, workorders and analysis evidence, without executing them."""
    out=Path(out);records=[];ids=set()
    for item in spec.get('attachments',[]):
        key=identifier(item['id'])
        if key in ids or not item.get('role') or not item.get('locator'):
            raise ValueError('Attachments need unique id, role and locator')
        ids.add(key);src=Path(item['path'])
        if not src.is_absolute():src=Path(base)/src
        src=src.resolve();target=out/'evidence'/(key+src.suffix)
        target.parent.mkdir(parents=True,exist_ok=True)
        if src!=target:shutil.copyfile(src,target)
        item['path']=target.relative_to(out).as_posix()
        records.append({'id':key,'snapshot':item['path'],'sha256':sha(target),'role':item['role'],'locator':item['locator']})
    dump(out/'evidence-manifest.json',records)
    return records


def audit_attachments(out,spec,records):
    errors=[];out=Path(out).resolve()
    expected={a['id']:a for a in spec.get('attachments',[])}
    if set(expected)!={r['id'] for r in records} or len(records)!=len(expected):
        errors.append('Attachment coverage mismatch')
    for record in records:
        item=expected.get(record['id'],{})
        path=(out/record['snapshot']).resolve()
        if not path.is_relative_to(out) or not path.is_file() or sha(path)!=record['sha256']:
            errors.append('Missing/changed attachment: '+record['id'])
        if item.get('path')!=record['snapshot'] or item.get('role')!=record['role'] or item.get('locator')!=record['locator']:
            errors.append('Attachment metadata mismatch: '+record['id'])
    return errors


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def number(value, context):
    if value is None or isinstance(value, bool) or str(value).strip() == "":
        raise ValueError(f"Missing/invalid numerical value: {context}")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Not a number: {context}: {value!r}") from None
    if not math.isfinite(result):
        raise ValueError(f"Nonfinite value: {context}")
    return result


def identifier(value):
    value = str(value)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", value):
        raise ValueError(f"ID must start with a letter and use letters/digits/._-: {value!r}")
    return value


def read_table(path, source):
    """Rows are numbered by original record, not by filtered/sorted output order."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        with path.open(encoding=source.get("encoding", "utf-8-sig"), newline="") as stream:
            reader = csv.reader(stream, delimiter=source.get("delimiter", "\t" if suffix == ".tsv" else ","))
            header = next(reader, [])
            records = list(reader)
        # Blank records are invalid rather than silently disappearing.
        if any(len(row) != len(header) for row in records):
            raise ValueError(f"Ragged/blank table record in {path.name}")
    elif suffix == ".xlsx":
        from openpyxl import load_workbook
        workbook = load_workbook(path, data_only=True, read_only=True)
        sheet = source.get("sheet")
        if sheet is None and len(workbook.sheetnames) != 1:
            raise ValueError("XLSX with multiple sheets requires an explicit sheet")
        sheet = sheet or workbook.sheetnames[0]
        rows = list(workbook[sheet].values)
        header, records = list(rows[0]) if rows else [], [list(row) for row in rows[1:]]
        workbook.close()
    elif suffix == ".json":
        records_json = read_json(path)
        if "key" in source:
            records_json = records_json[source["key"]]
        if not isinstance(records_json, list) or not records_json or not all(isinstance(r, dict) for r in records_json):
            raise ValueError("JSON table must be a nonempty list of row objects")
        header = list(records_json[0])
        if any(set(row) != set(header) for row in records_json):
            raise ValueError("JSON rows have inconsistent fields")
        records = [[row[k] for k in header] for row in records_json]
    else:
        raise ValueError(f"Unsupported table extension {suffix}; convert with documented source locators first")
    if not header or any(h is None or str(h).strip() == "" for h in header):
        raise ValueError(f"Missing table headers: {path.name}")
    header = [str(h) for h in header]
    if len(set(header)) != len(header):
        raise ValueError(f"Duplicate column names: {path.name}")
    if not records:
        raise ValueError(f"Empty table: {path.name}")
    result = []
    for i, row in enumerate(records):
        clean = {}
        for key, value in zip(header, row):
            if hasattr(value, "isoformat"):
                value = value.isoformat()
            clean[key] = value
        result.append({"record": i + 1, "table_row": i + 2, "values": clean})
    return result


def versions():
    result = {}
    for name in ("matplotlib", "numpy", "CairoSVG", "lxml", "Pillow", "fonttools", "pypdf", "openpyxl"):
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def font_for(text, requested=None):
    from matplotlib import font_manager, ft2font
    needed = {ord(c) for c in text if not c.isspace()}
    families = [requested] if requested else []
    families += ["DejaVu Sans", "Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Sans", "Arial Unicode MS"]
    seen = set()
    best = None
    for family in families:
        if not family:
            continue
        try:
            path = font_manager.findfont(font_manager.FontProperties(family=family), fallback_to_default=False)
        except ValueError:
            continue
        if path in seen:
            continue
        seen.add(path)
        face = ft2font.FT2Font(path)
        missing = sorted(needed - set(face.get_charmap()))
        info = {"family": face.family_name, "path": path, "sha256": sha(path), "missing_codepoints": missing,
                "requested": requested, "fallback": bool(requested and family != requested)}
        if best is None or len(missing) < len(best["missing_codepoints"]):
            best = info
        if not missing:
            break
    if best is None:
        raise ValueError("No usable font found")
    return best
