"""
Round 81 — Deep Submission Readiness Audit
Systematically checks all output files, xlsx/JSON/paper consistency.
"""
import os, json, sys, numpy as np

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = BASE + r'\outputs\d_longrun'
PAPER_DIR = BASE + r'\paper\d_longrun'

import openpyxl

results = {
    'round': 81,
    'timestamp': __import__('datetime').datetime.now().isoformat(),
    'checks': [],
    'summary': {'passed': 0, 'failed': 0, 'total': 0, 'warnings': 0}
}

errors = []
warnings_list = []
passed = 0
total = 0

def check(name, condition, detail=''):
    global passed, total
    total += 1
    status = 'PASS' if condition else 'FAIL'
    results['checks'].append({'name': name, 'status': status, 'detail': detail})
    if condition:
        passed += 1
        print(f'  [PASS] {name}')
    else:
        errors.append((name, detail))
        print(f'  [FAIL] {name}: {detail}')

def warn(name, detail):
    warnings_list.append((name, detail))
    results['summary']['warnings'] += 1
    print(f'  [WARN] {name}: {detail}')

# === 1. File existence ===
print('=== 1. File Existence ===')
expected_files = []
for m in [1, 2]:
    expected_files += [
        f'q1_result1-{m}_output.xlsx',
        f'q2_result2-{m}_output.xlsx',
        f'q3_result3-{m}_output.xlsx',
        f'q4_result4-{m}_output.xlsx',
        f'q1_result1-{m}_data.json',
    ]
for fname in expected_files:
    fpath = os.path.join(OUTPUT_DIR, fname)
    exists = os.path.exists(fpath)
    size = os.path.getsize(fpath) if exists else 0
    check(f'File exists: {fname}', exists and size > 100, f'size={size}')

# === 2. xlsx structure: Q1/Q3 water flow ===
print('\n=== 2. xlsx Structure: Q1/Q3 Water Flow ===')
for prefix, label in [('q1_result1', 'Q1'), ('q3_result3', 'Q3')]:
    for mid in [1, 2]:
        fpath = os.path.join(OUTPUT_DIR, f'{prefix}-{mid}_output.xlsx')
        if not os.path.exists(fpath):
            check(f'{label} M{mid} xlsx exists', False, 'file not found')
            continue
        try:
            wb = openpyxl.load_workbook(fpath, data_only=True)
            has_node = '端点水流到达时刻' in wb.sheetnames
            has_tunnel = '巷道水流充满时刻' in wb.sheetnames
            check(f'{label} M{mid}: node arrival sheet', has_node)
            check(f'{label} M{mid}: tunnel fill sheet', has_tunnel)

            if has_node:
                ws = wb['端点水流到达时刻']
                rows = list(ws.iter_rows(min_row=3, values_only=True))
                data_rows = [(r[0], r[1]) for r in rows if r[0] and r[1] is not None]
                check(f'{label} M{mid}: node data rows > 0', len(data_rows) > 0, f'count={len(data_rows)}')
                if data_rows:
                    times = [float(t) for _, t in data_rows]
                    check(f'{label} M{mid}: max_time > 0', max(times) > 0, f'max={max(times):.2f}')

            if has_tunnel:
                ws2 = wb['巷道水流充满时刻']
                rows2 = list(ws2.iter_rows(min_row=3, values_only=True))
                tunnel_rows = [(r[0], r[1]) for r in rows2 if r[0] and r[1] is not None]
                check(f'{label} M{mid}: tunnel data rows > 0', len(tunnel_rows) > 0, f'count={len(tunnel_rows)}')
            wb.close()
        except Exception as e:
            check(f'{label} M{mid}: read success', False, str(e))

# === 3. xlsx structure: Q2/Q4 escape ===
print('\n=== 3. xlsx Structure: Q2/Q4 Escape ===')
for prefix, label in [('q2_result2', 'Q2'), ('q4_result4', 'Q4')]:
    for mid in [1, 2]:
        fpath = os.path.join(OUTPUT_DIR, f'{prefix}-{mid}_output.xlsx')
        if not os.path.exists(fpath):
            check(f'{label} M{mid} xlsx exists', False, 'file not found')
            continue
        try:
            wb = openpyxl.load_workbook(fpath, data_only=True)
            for wi in range(1, 4):
                sn = f'工人{wi}逃生路径'
                has_sheet = sn in wb.sheetnames
                check(f'{label} M{mid}: sheet {sn}', has_sheet)
                if has_sheet:
                    ws = wb[sn]
                    rows = list(ws.iter_rows(values_only=True))
                    has_exit = any(row[0] == '最后' and row[1] is not None for row in rows)
                    check(f'{label} M{mid}: {sn} exit reached', has_exit)
            wb.close()
        except Exception as e:
            check(f'{label} M{mid}: read success', False, str(e))

# === 4. JSON vs xlsx consistency ===
print('\n=== 4. JSON vs xlsx Consistency ===')
for mid in [1, 2]:
    json_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_data.json')
    xlsx_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_output.xlsx')

    if os.path.exists(json_path) and os.path.exists(xlsx_path):
        with open(json_path) as f:
            data = json.load(f)

        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
        ws = wb['端点水流到达时刻']
        times = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] and row[1] is not None:
                try:
                    times.append(float(row[1]))
                except (ValueError, TypeError):
                    pass
        wb.close()

        if times:
            # Use min_row=3 to skip header
            wb2 = openpyxl.load_workbook(xlsx_path, data_only=True)
            ws2 = wb2['端点水流到达时刻']
            times2 = []
            for row in ws2.iter_rows(min_row=3, values_only=True):
                if row[0] and row[1] is not None:
                    try:
                        times2.append(float(row[1]))
                    except (ValueError, TypeError):
                        pass
            wb2.close()
            if times2:
                xlsx_max = round(max(times2), 2)
                xlsx_mean = round(float(np.mean(times2)), 2)
                json_max = round(data['max_arrival_time'], 2)
                json_mean = round(data['mean_arrival_time'], 2)

                check(f'JSON-xlsx max consistent M{mid}', abs(xlsx_max - json_max) < 0.02,
                      f'xlsx_max={xlsx_max}, json_max={json_max}')
                check(f'JSON-xlsx mean consistent M{mid}', abs(xlsx_mean - json_mean) < 0.02,
                      f'xlsx_mean={xlsx_mean}, json_mean={json_mean}')
        check(f'Q1 M{mid} data has source_node', 'source_node' in data, f'source={data.get("source_node")}')
        check(f'Q1 M{mid} data has use_gravity', 'use_gravity' in data)

# === 5. Paper key values ===
print('\n=== 5. Paper Key Values ===')
paper_tex = os.path.join(PAPER_DIR, 'main.tex')
paper_pdf = os.path.join(PAPER_DIR, 'main.pdf')

check('Paper TEX exists', os.path.exists(paper_tex))
check('Paper PDF exists', os.path.exists(paper_pdf))

if os.path.exists(paper_tex):
    # Read main.tex and all section files
    tex_parts = []
    with open(paper_tex, 'r', encoding='utf-8') as f:
        tex_parts.append(f.read())

    sections_dir = os.path.join(PAPER_DIR, 'sections')
    if os.path.exists(sections_dir):
        for fname in sorted(os.listdir(sections_dir)):
            if fname.endswith('.tex'):
                fpath = os.path.join(sections_dir, fname)
                with open(fpath, 'r', encoding='utf-8') as f:
                    tex_parts.append(f.read())

    full_tex = '\n'.join(tex_parts)
    assert len(full_tex) > 5000, f'Full tex too short: {len(full_tex)}'
    check('Paper has sections', '\\section{' in full_tex, f'length={len(full_tex)}')
    check('Paper has equations', '\\begin{equation}' in full_tex)
    check('Paper has figures', '\\begin{figure}' in full_tex)
    check('Paper has tables', '\\begin{tabular}' in full_tex)

    # Key values
    key_vals = [
        ('3117.51', 'Q1 M1 max arrival'),
        ('4048.50', 'Q1 M2 max arrival'),
        ('29.9', 'Gravity effect %'),
        ('71.53', 'M2 max Z'),
        ('14', 'Safety factor M2'),
        ('33', 'Safety factor M1'),
    ]
    for val, desc in key_vals:
        check(f'Paper has {desc}={val}', val in full_tex, f'value={val}')

# === Summary ===
print(f'\n{"="*50}')
print(f'AUDIT SUMMARY')
print(f'{"="*50}')
results['summary']['passed'] = passed
results['summary']['failed'] = len(errors)
results['summary']['total'] = total
print(f'Passed: {passed}/{total}')
print(f'Failed: {len(errors)}/{total}')
print(f'Warnings: {len(warnings_list)}')

if errors:
    print(f'\nFailed checks:')
    for name, detail in errors:
        print(f'  [FAIL] {name}: {detail}')

# Save
report_path = os.path.join(OUTPUT_DIR, 'audit_round_081.json')
with open(report_path, 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print(f'\nAudit saved: {report_path}')
