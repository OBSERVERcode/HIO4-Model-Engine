"""Lossless XLSX exchange for the project contract (standard library only)."""
from __future__ import annotations

import copy
import tempfile
import unicodedata
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from hio4_core import COLLECTIONS, IDS, SCHEMA_VERSION, calculate_numbers, new_uid, save, validate

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
SHEETS = {"ProjectInfo": "project", "Sources": "sources", "Countries": "countries", "Routes": "routes",
          "Families": "families", "Appearances": "appearances", "Resources": "resources",
          "Attachments": "attachments", "Icons": "icons", "Models": "models", "Deployments": "deployments"}
PREFERRED = {
    "Models": ("model_uid", "family_uid", "enabled", "numbering_member", "is_base", "name_zh", "name_en", "symbol_slug", "route_uid", "appearance_uid", "historical_year", "year_evidence", "manual_order", "computed_id", "visual_level", "alias"),
    "Families": ("family_uid", "country_uid", "major_class", "subrange", "name_zh", "name_en", "first_service_year", "year_evidence", "sort_mode", "manual_order"),
}
DERIVED = {"computed_id", "visual_level", "alias"}


def _column(index: int) -> str:
    result = ""
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def _xml_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list, bool, int, float)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return escape(str(value), {'"': '&quot;'})


def _sheet_xml(rows: list[dict], title: str) -> bytes:
    keys = list(PREFERRED.get(title, ()))
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    if not keys:
        keys = ["empty"]
    body = []
    for number, values in enumerate([dict(zip(keys, keys)), *rows], 1):
        cells = []
        for position, key in enumerate(keys, 1):
            value = values.get(key)
            if isinstance(value,str) and not key in DERIVED:
                # A numeric-looking name or recorded year must survive re-import as text.
                if _decode(value)!=value:value=json.dumps(value,ensure_ascii=False)
            if value is None or value == "":
                continue
            cells.append(f'<c r="{_column(position)}{number}" t="inlineStr"><is><t xml:space="preserve">{_xml_text(value)}</t></is></c>')
        body.append(f'<row r="{number}">{"".join(cells)}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<worksheet xmlns="{MAIN}"><sheetData>{"".join(body)}</sheetData></worksheet>').encode()


def export_xlsx(state: dict, path: Path) -> None:
    numbers = calculate_numbers(state)
    tabs = {}
    for title, key in SHEETS.items():
        if key == "project":
            row = copy.deepcopy(state["project"])
            # Gallery paths belong to the local publishing workspace.
            if isinstance(row.get("workshop"), dict):
                row["workshop"].pop("gallery", None)
            row["export_revision"] = row["revision"]
            tabs[title] = [row]
        else:
            tabs[title] = copy.deepcopy(state[key])
    from hio4_numbering import ranges
    tabs['ProjectInfo'][0].pop('numbering_plan',None)
    tabs['NumberingPlan']=[{'major':major,'series_key':key,'order':index,'family_limit':(high-low+1)//10,'computed_start':low,'computed_end':high} for major,groups in ranges(state).items() for index,(key,(low,high)) in enumerate(groups.items())]
    routes = {r["route_uid"]: r for r in state["routes"]}
    for row in tabs["Models"]:
        ident = numbers.get(row["model_uid"], "")
        row["computed_id"] = ident
        technical = row.get("technical_ident") or ident
        row["visual_level"] = technical[1:] if technical else ""
        route = routes.get(row.get("route_uid"), {})
        row["alias"] = (f'{route.get("sprite", "")}_{technical[1:]}_entity'
                        if ident and route.get("kind") == "auxiliary" else "")
        rec=row.get('registration_record')
        if rec:
            row['visual_level']=rec.get('视觉等级','')
            row['alias']=rec.get('新别名','')
    # A single JSON registry can exceed Excel's cell length limit.
    registry=tabs['ProjectInfo'][0].pop('technical_registry',None)
    if registry is not None:
        tabs['TechnicalRegistry']=[{'model_uid':k,'entry':v} for k,v in sorted(registry.items())]
    _save_book(path,tabs)


def export_report(state,path,kind,language):
    from hio4_reports import report_tabs
    if kind not in ('routes','classification'):raise ValueError('Unknown report type')
    tabs=report_tabs(state,kind,language)
    _save_book(path,tabs,True)
    return {name:len(rows)-1 for name,rows in tabs.items()}


def _save_book(path,tabs,report=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as handle:
        temp=Path(handle.name)
    try:
        _write_book(temp,tabs,report)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _report_xml(rows):
    keys=rows[0]
    def width(s):
        return sum(2 if unicodedata.east_asian_width(c) in ('W','F') else 1 for c in str(s or ''))
    cols=''.join(f'<col min="{i+1}" max="{i+1}" width="{min(58,max(12,max(width(r[i]) for r in rows)+5))}" customWidth="1"/>' for i in range(len(keys)))
    body=[]
    for n,row in enumerate(rows,1):
        cells=[]
        for i,v in enumerate(row,1):
            if v is None or v=='':continue
            ref=f'{_column(i)}{n}'
            style=1 if n==1 else 2+n%2
            if type(v) in (int,float):
                cells.append(f'<c r="{ref}" s="{style}"><v>{v}</v></c>')
            else:
                cells.append(f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{_xml_text(v)}</t></is></c>')
        body.append(f'<row r="{n}" ht="{26 if n==1 else 20}" customHeight="1">{"".join(cells)}</row>')
    ref=f'A1:{_column(len(keys))}{len(rows)}'
    return (f'<worksheet xmlns="{MAIN}"><dimension ref="{ref}"/><sheetViews><sheetView workbookViewId="0" showGridLines="0">'
            '<pane xSplit="2" ySplit="1" topLeftCell="C2" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{cols}</cols><sheetData>{"".join(body)}</sheetData><autoFilter ref="{ref}"/></worksheet>').encode()


def knowledge_workbook(designations):
    """Export the unfiltered designation snapshot without writing to the project."""
    from io import BytesIO
    columns = [
        ('country', '国家或地区'), ('full', '名称'), ('year', '参考年份'),
        ('year_kind', '年份口径'), ('update_batch', '更新批次'), ('parent', '所属系列'),
        ('short', '简称'), ('year_basis', '年份依据'), ('year_status', '年份状态'),
        ('status', '名称状态'), ('source', '资料来源'), ('url', '型号来源'), ('year_source', '年份来源'),
    ]
    rows = [['型号'] + [label for _, label in columns]]
    for key, record in designations.items():
        rows.append([key] + [record.get(field, '') for field, _ in columns])
    stream = BytesIO()
    _write_book(stream, {'型号与年份': rows}, True)
    return stream.getvalue()


def _write_book(path,tabs,report):
    names = list(tabs)
    workbook = ''.join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i, name in enumerate(names, 1))
    relationships = ''.join(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(names) + 1))
    overrides = ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(names) + 1))
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as book:
        if report:
            relationships+=f'<Relationship Id="rId{len(tabs)+1}" Type="{REL}/styles" Target="styles.xml"/>'
            overrides+='<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            book.writestr('xl/styles.xml',f"""<styleSheet xmlns="{MAIN}">
<fonts count="2"><font><sz val="10"/><name val="Calibri"/><color rgb="FF16344B"/></font><font><b/><sz val="11"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font></fonts>
<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF144B63"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFEAF4F6"/></patternFill></fill></fills>
<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" borderId="0" fillId="0"/></cellStyleXfs>
<cellXfs count="4"><xf xfId="0" fontId="0" fillId="0" borderId="0" numFmtId="0"/><xf xfId="0" fontId="1" fillId="2" borderId="0" numFmtId="0" applyFont="1" applyFill="1"/><xf xfId="0" fontId="0" fillId="0" borderId="0" numFmtId="0"/><xf xfId="0" fontId="0" fillId="3" borderId="0" numFmtId="0" applyFill="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>""")
        book.writestr("[Content_Types].xml", f'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>{overrides}</Types>')
        book.writestr("_rels/.rels", f'<?xml version="1.0"?><Relationships xmlns="{PKG}"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        book.writestr("xl/workbook.xml", f'<?xml version="1.0"?><workbook xmlns="{MAIN}" xmlns:r="{REL}"><sheets>{workbook}</sheets></workbook>')
        book.writestr("xl/_rels/workbook.xml.rels", f'<?xml version="1.0"?><Relationships xmlns="{PKG}">{relationships}</Relationships>')
        for i, title in enumerate(names, 1):
            book.writestr(f"xl/worksheets/sheet{i}.xml", _report_xml(tabs[title]) if report else _sheet_xml(tabs[title], title))


def read_xlsx(path: Path) -> dict[str, list[dict[str, str]]]:
    with zipfile.ZipFile(path) as book:
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            root = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(si.itertext()) for si in root.findall(f"{{{MAIN}}}si")]
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels.findall(f"{{{PKG}}}Relationship")}
        result = {}
        for sheet in workbook.findall(f".//{{{MAIN}}}sheet"):
            target = targets[sheet.get(f"{{{REL}}}id")]
            filename = target.lstrip("/") if target.startswith("/") else "xl/" + target
            root = ET.fromstring(book.read(filename))
            records = []
            for row in root.findall(f".//{{{MAIN}}}sheetData/{{{MAIN}}}row"):
                cells = {}
                for cell in row.findall(f"{{{MAIN}}}c"):
                    column = re.match(r"[A-Z]+", cell.get("r", ""))
                    if not column:
                        continue
                    value = cell.find(f"{{{MAIN}}}v")
                    inline = cell.find(f"{{{MAIN}}}is")
                    if cell.get("t") == "s" and value is not None:
                        text = shared[int(value.text)]
                    elif inline is not None:
                        text = "".join(inline.itertext())
                    else:
                        text = value.text if value is not None and value.text else ""
                    cells[column.group()] = text
                records.append(cells)
            if records:
                headers = records[0]
                result[sheet.get("name")] = [{header: cells.get(column, "") for column, header in headers.items() if header}
                                                   for cells in records[1:] if cells]
            else:
                result[sheet.get("name")] = []
        return result


def _decode(value: str):
    if value == "":
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def preview_import(current: dict, path: Path) -> tuple[dict, dict]:
    sheets = read_xlsx(path)
    if set(sheets) & {'模型链路','Model routes','分类','Classification'}:
        raise ValueError('只读报表不能回导，请使用维护数据表 / Import the maintenance workbook instead.')
    if set(SHEETS) - set(sheets):
        raise ValueError("完整项目表缺少工作表: " + ", ".join(sorted(set(SHEETS) - set(sheets))))
    if len(sheets["ProjectInfo"]) != 1:
        raise ValueError("ProjectInfo 必须恰有一行")
    # Blank cells mean "leave unchanged", including ProjectInfo. Explicit null clears.
    info = {k: _decode(v) for k, v in sheets["ProjectInfo"][0].items() if v != ""}
    if info.get("schema_version") != SCHEMA_VERSION or info.get("project_uid") != current["project"]["project_uid"]:
        raise ValueError("项目身份或 schema_version 不匹配")
    if info.get("export_revision") != current["project"]["revision"]:
        raise ValueError("导出修订已过期，先重新导出并合并冲突")
    if 'TechnicalRegistry' in sheets:
        original=current['project'].get('technical_registry',{})
        recorded={r['model_uid']:_decode(r['entry']) for r in sheets['TechnicalRegistry']}
        if recorded!=original:raise ValueError('TechnicalRegistry 为只读编号记录')
    draft = copy.deepcopy(current)
    counts = {"new": 0, "changed": 0, "deleted": 0, "unchanged": 0}
    if 'NumberingPlan' in sheets:
        plan={};seen=set()
        for row in sorted(sheets['NumberingPlan'],key=lambda r:(r.get('major',''),int(r.get('order','0')))):
            major=row.get('major','');key=row.get('series_key','')
            if not major or not key or (major,key) in seen:raise ValueError('NumberingPlan 类别/系列为空或重复')
            seen.add((major,key));plan.setdefault(major,[]).append({'key':key,'capacity':int(row['family_limit'])})
        from hio4_numbering import ranges
        original=ranges(current)
        # Keep implicit defaults implicit on a no-op re-import.
        effective={major:[dict(key=k,capacity=(hi-lo+1)//10) for k,(lo,hi) in group.items()]
                   for major,group in original.items()}
        if plan!=effective:
            info['numbering_plan']={k:v for k,v in plan.items() if k in current['project'].get('numbering_plan',{}) or effective.get(k)!=v}

    for title, collection in SHEETS.items():
        if collection == "project":
            for key, value in info.items():
                if key not in ("export_revision", "revision"):
                    if key == "workshop" and isinstance(value, dict) and "gallery" not in value:
                        original = current["project"].get("workshop") or {}
                        if "gallery" in original:
                            value["gallery"] = copy.deepcopy(original["gallery"])
                    draft["project"][key] = value
            continue
        id_field = IDS[collection]
        known = {r[id_field]: r for r in draft[collection]}
        seen = set()
        for raw in sheets[title]:
            row = {k: _decode(v) for k, v in raw.items() if k not in DERIVED and v != ""}
            ident = row.get(id_field)
            if ident in seen:
                raise ValueError(f"{title}: 同批重复 UUID {ident}")
            if not ident:
                ident = new_uid()
                row[id_field] = ident
            seen.add(ident)
            operation = row.pop("operation", None)
            if operation == "delete":
                if ident in known:
                    known[ident]["deleted"] = True
                    known[ident]["enabled"] = False
                    counts["deleted"] += 1
                continue
            if ident in known:
                merged = {**known[ident], **row}
                if merged != known[ident]:
                    known[ident].update(row)
                    counts["changed"] += 1
                else:
                    counts["unchanged"] += 1
            else:
                draft[collection].append(row)
                counts["new"] += 1
        # Missing rows intentionally remain in the database.
    errors = validate(draft)
    if errors:
        raise ValueError("\n".join(errors))
    actual_numbers = calculate_numbers(draft)
    previous_numbers = calculate_numbers(current)
    routes = {r["route_uid"]: r for r in draft["routes"]}
    models = {m["model_uid"]: m for m in draft["models"]}
    for raw in sheets["Models"]:
        ident = raw.get("model_uid")
        expected = actual_numbers.get(ident, "")
        if raw.get("computed_id") and raw["computed_id"] not in (expected,previous_numbers.get(ident,"")):
            raise ValueError(f"Models {ident}: computed_id 是只读预览，预期 {expected}")
        model = models.get(ident, {})
        technical = model.get("technical_ident") or expected
        rec=model.get('registration_record') or {}
        if raw.get('visual_level') and raw['visual_level'] not in (technical[1:],str(rec.get('视觉等级',''))):
            raise ValueError(f"Models {ident}: visual_level 是只读预览")
        model = models.get(ident, {})
        route = routes.get(model.get("route_uid"), {})
        alias = f'{route.get("sprite", "")}_{technical[1:]}_entity' if expected and route.get("kind") == "auxiliary" else ""
        if raw.get("alias") and raw['alias'] not in (alias,rec.get('新别名','')):
            raise ValueError(f"Models {ident}: alias 是只读预览，预期 {alias}")
    return draft, counts


def import_xlsx(db, path: Path) -> dict:
    from hio4_core import load
    current = load(db)
    draft, counts = preview_import(current, path)
    if counts["new"] or counts["changed"] or counts["deleted"] or draft["project"] != current["project"]:
        save(db, draft, "xlsx_import", current["project"]["revision"])
    return counts
