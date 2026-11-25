"""Create standalone Excel scenario-result snapshots with only Python stdlib.

Produces a valid multi-sheet OOXML .xlsx export; values are fixed model outputs,
not a recalculating or scientifically validated financial planning model.
"""
from __future__ import annotations

from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
import re

from src.dashboard_reporting import scenario_rows, scenario_channel_rows, scenario_plans

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def _column_letter(number):
    label = ""
    while number:
        number, rem = divmod(number - 1, 26)
        label = chr(65 + rem) + label
    return label


def _xml(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _worksheet(rows):
    root = ET.Element("worksheet", {"xmlns": NS})
    views = ET.SubElement(root, "sheetViews")
    view = ET.SubElement(views, "sheetView", {"workbookViewId": "0"})
    ET.SubElement(view, "pane", {"ySplit": "1", "topLeftCell": "A2", "activePane": "bottomLeft", "state": "frozen"})
    if rows:
        cols = ET.SubElement(root, "cols")
        for i, header in enumerate(rows[0], start=1):
            width = min(36, max(13, len(str(header)) + 3))
            ET.SubElement(cols, "col", {"min": str(i), "max": str(i), "width": str(width), "customWidth": "1"})
    sheet_data = ET.SubElement(root, "sheetData")
    for ri, row in enumerate(rows, start=1):
        row_el = ET.SubElement(sheet_data, "row", {"r": str(ri)})
        for ci, value in enumerate(row, start=1):
            ref = f"{_column_letter(ci)}{ri}"
            if value is None:
                continue
            numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
            style = "1" if ri == 1 else ("2" if numeric and ("EUR" in str(rows[0][ci-1]) or "(€)" in str(rows[0][ci-1])) else ("3" if numeric else "0"))
            cell = ET.SubElement(row_el, "c", {"r": ref, "s": style})
            if numeric:
                ET.SubElement(cell, "v").text = str(value)
            else:
                cell.set("t", "inlineStr")
                is_el = ET.SubElement(cell, "is")
                ET.SubElement(is_el, "t").text = str(value)
    return _xml(root)


def _styles():
    root = ET.Element("styleSheet", {"xmlns": NS})
    nums = ET.SubElement(root, "numFmts", {"count": "1"})
    ET.SubElement(nums, "numFmt", {"numFmtId": "164", "formatCode": '#,##0.00 "EUR";[Red](#,##0.00 "EUR");–'})
    fonts = ET.SubElement(root, "fonts", {"count": "2"})
    f1 = ET.SubElement(fonts, "font")
    ET.SubElement(f1, "sz", {"val": "10"})
    ET.SubElement(f1, "name", {"val": "Aptos"})
    f2 = ET.SubElement(fonts, "font")
    ET.SubElement(f2, "b")
    ET.SubElement(f2, "color", {"rgb": "FFFFFFFF"})
    ET.SubElement(f2, "sz", {"val": "10"})
    ET.SubElement(f2, "name", {"val": "Aptos"})
    fills = ET.SubElement(root, "fills", {"count": "3"})
    ET.SubElement(fills, "fill").append(ET.Element("patternFill", {"patternType": "none"}))
    ET.SubElement(fills, "fill").append(ET.Element("patternFill", {"patternType": "gray125"}))
    fill = ET.SubElement(fills, "fill")
    pat = ET.SubElement(fill, "patternFill", {"patternType": "solid"})
    ET.SubElement(pat, "fgColor", {"rgb": "FF17365D"})
    ET.SubElement(pat, "bgColor", {"indexed": "64"})
    borders = ET.SubElement(root, "borders", {"count": "1"})
    border = ET.SubElement(borders, "border")
    for part in ("left", "right", "top", "bottom", "diagonal"):
        ET.SubElement(border, part)
    styles = ET.SubElement(root, "cellStyleXfs", {"count": "1"})
    ET.SubElement(styles, "xf", {"numFmtId": "0", "fontId": "0", "fillId": "0", "borderId": "0"})
    xs = ET.SubElement(root, "cellXfs", {"count": "4"})
    ET.SubElement(xs, "xf", {"numFmtId": "0", "fontId": "0", "fillId": "0", "borderId": "0", "xfId": "0"})
    ET.SubElement(xs, "xf", {"numFmtId": "0", "fontId": "1", "fillId": "2", "borderId": "0", "xfId": "0", "applyFill": "1", "applyFont": "1"})
    ET.SubElement(xs, "xf", {"numFmtId": "164", "fontId": "0", "fillId": "0", "borderId": "0", "xfId": "0", "applyNumberFormat": "1"})
    ET.SubElement(xs, "xf", {"numFmtId": "2", "fontId": "0", "fillId": "0", "borderId": "0", "xfId": "0", "applyNumberFormat": "1"})
    ET.SubElement(root, "cellStyles", {"count": "1"}).append(ET.Element("cellStyle", {"name": "Normal", "xfId": "0", "builtinId": "0"}))
    return _xml(root)


def _row_table(dict_rows):
    if not dict_rows:
        return [["No data"]]
    headers = list(dict_rows[0])
    return [headers] + [[r.get(col) for col in headers] for r in dict_rows]


def scenario_excel_bytes(bundle):
    summary = scenario_rows(bundle)
    all_channel = []
    for (plan_id, label, _), totals in zip(scenario_plans(bundle), summary):
        for row in scenario_channel_rows(bundle, plan_id):
            all_channel.append({"Scenario": label, "Plan": totals["Plan"], **row})
    manual = []
    for scenario in bundle["manual_scenarios"]:
        for channel, value in scenario["allocations"].items():
            manual.append({"Scenario": scenario["name"], "Channel": channel, "Input EUR": float(value)})
    meta = [
        {"Field": "Report", "Value": "Marketing Performance Agent — Flavie scenario export"},
        {"Field": "Budget EUR", "Value": float(bundle["requested_additional_budget_eur"])},
        {"Field": "Objective", "Value": bundle["objective"]},
        {"Field": "Planning period", "Value": "30-day representative historical context"},
        {"Field": "Eligible channels", "Value": ", ".join(bundle["eligible_channels"])},
        *[{"Field": "Limitation", "Value": s} for s in bundle["limitations"]],
        {"Field": "Source", "Value": "Reproducible synthetic dataset; src.budget_comparison"},
    ]
    sheets = [("Scenario Summary", _row_table(summary)),
              ("Channel Results", _row_table(all_channel)),
              ("Manual Inputs", _row_table(manual)),
              ("Assumptions", _row_table(meta))]
    workbook = ET.Element("workbook", {"xmlns": NS, "xmlns:r": REL})
    sheets_element = ET.SubElement(workbook, "sheets")
    workbook_rels = ET.Element("Relationships", {"xmlns": PKG})
    for i, (name, _) in enumerate(sheets, start=1):
        ET.SubElement(sheets_element, "sheet", {"name": name, "sheetId": str(i), f"{{{REL}}}id": f"rId{i}"})
        ET.SubElement(workbook_rels, "Relationship", {"Id": f"rId{i}",
            "Type": REL + "/worksheet", "Target": f"worksheets/sheet{i}.xml"})
    ET.SubElement(workbook_rels, "Relationship", {"Id": f"rId{len(sheets)+1}",
        "Type": REL + "/styles", "Target": "styles.xml"})
    content_types = ET.Element("Types", {"xmlns": CT})
    ET.SubElement(content_types, "Default", {"Extension": "rels", "ContentType": "application/vnd.openxmlformats-package.relationships+xml"})
    ET.SubElement(content_types, "Default", {"Extension": "xml", "ContentType": "application/xml"})
    ET.SubElement(content_types, "Override", {"PartName": "/xl/workbook.xml", "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"})
    ET.SubElement(content_types, "Override", {"PartName": "/xl/styles.xml", "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"})
    for i in range(1, len(sheets)+1):
        ET.SubElement(content_types, "Override", {"PartName": f"/xl/worksheets/sheet{i}.xml", "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"})
    rel_root = ET.Element("Relationships", {"xmlns": PKG})
    ET.SubElement(rel_root, "Relationship", {"Id": "rId1", "Type": REL + "/officeDocument", "Target": "xl/workbook.xml"})
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _xml(content_types))
        z.writestr("_rels/.rels", _xml(rel_root))
        z.writestr("xl/workbook.xml", _xml(workbook))
        z.writestr("xl/_rels/workbook.xml.rels", _xml(workbook_rels))
        z.writestr("xl/styles.xml", _styles())
        for i, (_, rows) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _worksheet(rows))
    return output.getvalue()
