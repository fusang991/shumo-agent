"""
xlsx 写入工具（不使用 openpyxl）
使用 zipfile + XML 模板生成标准 xlsx 文件
"""

import zipfile
import os
import shutil
import tempfile
from xml.sax.saxutils import escape

NL = chr(10)


def _write_shared_strings(strings, path):
    """写 sharedStrings.xml"""
    items = []
    for s in strings:
        items.append(f'<si><t>{escape(str(s))}</t></si>')
    joined_items = "".join(items)
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    xml = f'{head}{NL}<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(strings)}">{joined_items}</sst>'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(xml)


def _write_styles(path):
    """写 styles.xml（基本样式）"""
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    body = f'<styleSheet {ns}>' \
           f'<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>' \
           f'<fills count="2"><fill><patternFill patternType="none"/></fill>' \
           f'<fill><patternFill patternType="gray125"/></fill></fills>' \
           f'<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' \
           f'<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' \
           f'<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellXfs></styleSheet>'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(head + NL + body)


def _write_sheet_xml(headers, rows, path):
    """写 sheet xml"""
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'

    all_strings = headers + [str(v) for row in rows for v in row]
    seen = {}
    string_index = []
    for s in all_strings:
        if s not in seen:
            seen[s] = len(string_index)
            string_index.append(s)

    ss_dir = os.path.dirname(path)
    _write_shared_strings(string_index, os.path.join(ss_dir, 'sharedStrings.xml'))
    _write_styles(os.path.join(ss_dir, 'styles.xml'))

    col_letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'

    def col_letter(i):
        if i < 26:
            return col_letters[i]
        return col_letters[i // 26 - 1] + col_letters[i % 26]

    row_xmls = []

    # Header row
    cells = []
    for i, h in enumerate(headers):
        si = seen[h]
        cells.append(f'<c r="{col_letter(i)}1" t="s"><v>{si}</v></c>')
    row_xmls.append(f'<row r="1">{NL.join(cells)}</row>')

    # Data rows
    for ri, row_data in enumerate(rows, 2):
        cells = []
        for ci, val in enumerate(row_data):
            ref = f'{col_letter(ci)}{ri}'
            sval = str(val) if val is not None else ''
            si = seen[sval]
            cells.append(f'<c r="{ref}" t="s"><v>{si}</v></c>')
        row_xmls.append(f'<row r="{ri}">{NL.join(cells)}</row>')

    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    sheet_xml = f'{head}{NL}<worksheet {ns}><sheetData>{"".join(row_xmls)}</sheetData></worksheet>'

    with open(path, 'w', encoding='utf-8') as f:
        f.write(sheet_xml)


def write_xlsx(filepath, headers, rows):
    """
    生成标准 xlsx 文件。
    """
    temp_dir = tempfile.mkdtemp()

    try:
        xl_dir = os.path.join(temp_dir, 'xl')
        worksheets_dir = os.path.join(xl_dir, 'worksheets')
        os.makedirs(worksheets_dir)

        sheet_path = os.path.join(worksheets_dir, 'sheet1.xml')
        _write_sheet_xml(headers, rows, sheet_path)

        # [Content_Types].xml
        ct = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
            '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
            '  <Default Extension="xml" ContentType="application/xml"/>',
            '  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
            '  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>',
            '  <Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
            '  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
            '</Types>',
        ]
        with open(os.path.join(temp_dir, '[Content_Types].xml'), 'w', encoding='utf-8') as f:
            f.write(NL.join(ct))

        # _rels/.rels
        rels = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
            '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>',
            '</Relationships>',
        ]
        rels_dir = os.path.join(temp_dir, '_rels')
        os.makedirs(rels_dir)
        with open(os.path.join(rels_dir, '.rels'), 'w', encoding='utf-8') as f:
            f.write(NL.join(rels))

        # xl/workbook.xml
        wb = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
            '  <sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>',
            '</workbook>',
        ]
        with open(os.path.join(xl_dir, 'workbook.xml'), 'w', encoding='utf-8') as f:
            f.write(NL.join(wb))

        # xl/_rels/workbook.xml.rels
        wb_rels = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
            '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>',
            '  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>',
            '  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '</Relationships>',
        ]
        wb_rels_dir = os.path.join(xl_dir, '_rels')
        os.makedirs(wb_rels_dir)
        with open(os.path.join(wb_rels_dir, '.rels'), 'w', encoding='utf-8') as f:
            f.write(NL.join(wb_rels))

        # 打包成 zip
        with zipfile.ZipFile(filepath, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(temp_dir):
                for fn in files:
                    full_path = os.path.join(root, fn)
                    arcname = os.path.relpath(full_path, temp_dir)
                    zf.write(full_path, arcname)

    finally:
        shutil.rmtree(temp_dir)


# ========== A题专用写入函数 ==========

def write_result1_xlsx(filepath, rows):
    headers = [
        '无人机运动方向', '无人机运动速度 (m/s)', '烟幕干扰弹编号',
        '烟幕干扰弹投放点的x坐标 (m)', '烟幕干扰弹投放点的y坐标 (m)', '烟幕干扰弹投放点的z坐标 (m)',
        '烟幕干扰弹起爆点的x坐标 (m)', '烟幕干扰弹起爆点的y坐标 (m)', '烟幕干扰弹起爆点的z坐标 (m)',
        '有效干扰时长 (s)'
    ]
    formatted = [[str(x) for x in row] for row in rows]
    formatted.append(['注：以x轴为正向，逆时针方向为正，取值0~360（度）。',
                      '', '', '', '', '', '', '', '', ''])
    write_xlsx(filepath, headers, formatted)


def write_result2_xlsx(filepath, rows):
    headers = [
        '无人机编号', '无人机运动方向', '无人机运动速度 (m/s)',
        '烟幕干扰弹投放点的x坐标 (m)', '烟幕干扰弹投放点的y坐标 (m)', '烟幕干扰弹投放点的z坐标 (m)',
        '烟幕干扰弹起爆点的x坐标 (m)', '烟幕干扰弹起爆点的y坐标 (m)', '烟幕干扰弹起爆点的z坐标 (m)',
        '有效干扰时长 (s)'
    ]
    formatted = [[str(x) for x in row] for row in rows]
    formatted.append(['', '注：以x轴为正向，逆时针方向为正，取值0~360（度）。',
                      '', '', '', '', '', '', '', ''])
    write_xlsx(filepath, headers, formatted)


def write_result3_xlsx(filepath, rows):
    headers = [
        '无人机编号', '无人机运动方向', '无人机运动速度 (m/s)', '烟幕干扰弹编号',
        '烟幕干扰弹投放点的x坐标 (m)', '烟幕干扰弹投放点的y坐标 (m)', '烟幕干扰弹投放点的z坐标 (m)',
        '烟幕干扰弹起爆点的x坐标 (m)', '烟幕干扰弹起爆点的y坐标 (m)', '烟幕干扰弹起爆点的z坐标 (m)',
        '有效干扰时长 (s)', '干扰的导弹编号'
    ]
    formatted = [[str(x) for x in row] for row in rows]
    formatted.append(['注：以x轴为正向，逆时针方向为正，取值0~360（度）。',
                      '', '', '', '', '', '', '', '', '', '', ''])
    write_xlsx(filepath, headers, formatted)
