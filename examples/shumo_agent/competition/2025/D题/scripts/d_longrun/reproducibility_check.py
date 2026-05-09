"""
Round 82 — Pipeline Reproducibility Verification

1. Run full pipeline from scratch
2. Compare all outputs with reference values
3. Run verification.py to confirm 78/78 pass
"""
import os, sys, json, numpy as np

BASE = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\D题'
OUTPUT_DIR = BASE + r'\outputs\d_longrun'
SCRIPTS_DIR = BASE + r'\scripts\d_longrun'

results = {
    'round': 82,
    'timestamp': __import__('datetime').datetime.now().isoformat(),
    'checks': [],
    'summary': {'passed': 0, 'failed': 0, 'total': 0}
}

passed = 0
total = 0

def check(name, condition, detail=''):
    global passed, total
    total += 1
    if condition:
        passed += 1
        results['checks'].append({'name': name, 'status': 'PASS', 'detail': detail})
        print(f'  [PASS] {name}')
    else:
        results['checks'].append({'name': name, 'status': 'FAIL', 'detail': detail})
        print(f'  [FAIL] {name}: {detail}')

# === Step 1: Save reference values before pipeline run ===
print('=== Step 1: Reading Reference Values ===')
ref = {}
for mid in [1, 2]:
    json_path = os.path.join(OUTPUT_DIR, f'q1_result1-{mid}_data.json')
    if os.path.exists(json_path):
        with open(json_path) as f:
            ref[mid] = json.load(f)
        print(f'  Reference M{mid}: max={ref[mid]["max_arrival_time"]}, mean={ref[mid]["mean_arrival_time"]}')

# Also read pipeline_results_alpha1.00.json
ref_pipeline = {}
pipeline_ref_path = os.path.join(OUTPUT_DIR, 'pipeline_results_alpha1.00.json')
if os.path.exists(pipeline_ref_path):
    with open(pipeline_ref_path) as f:
        ref_pipeline = json.load(f)
    print(f'  Reference pipeline results loaded (alpha={ref_pipeline.get("gravity_strength")})')

# === Step 2: Run pipeline ===
print('\n=== Step 2: Running Pipeline ===')
sys.path.insert(0, SCRIPTS_DIR)

# Import and run the pipeline
from run_pipeline import (
    should_use_gravity, run_q1, run_q2, run_q3, run_q4,
    Q1_SOURCES, Q3_SOURCES, Q3_B_DELAY, WORKERS, EXIT_COORDS,
)

import importlib
import run_pipeline
importlib.reload(run_pipeline)

gravity_strength = 1.0

for mid in [1, 2]:
    use_gravity = should_use_gravity(mid)
    print(f'\n--- Mine {mid} (gravity={use_gravity}) ---')

    # Run Q1
    nt_q1, tt_q1, max_time_q1, mean_time_q1 = run_q1(mid, use_gravity, gravity_strength)
    check(f'M{mid} Q1 runs successfully', max_time_q1 > 0, f'max={max_time_q1:.2f}')

    # Run Q2
    q2_results = run_q2(mid, nt_q1, tt_q1)
    check(f'M{mid} Q2 runs successfully', len(q2_results) == 3, f'workers={len(q2_results)}')
    for r in q2_results:
        check(f'M{mid} Q2 Worker {r["worker"]} safe', r['safe'], f'time={r["escape_time"]}')

    # Run Q3 (returns 6 values since Round 84: added written_count, written_mean)
    nt_q3, tt_q3, max_time_q3, mean_time_q3, q3_written_count, q3_written_mean = \
        run_q3(mid, use_gravity, gravity_strength)
    check(f'M{mid} Q3 runs successfully', max_time_q3 > 0, f'max={max_time_q3:.2f}')

    # Run Q4
    q4_results = run_q4(mid, nt_q3, tt_q3)
    check(f'M{mid} Q4 runs successfully', len(q4_results) == 3, f'workers={len(q4_results)}')
    for r in q4_results:
        check(f'M{mid} Q4 Worker {r["worker"]} safe', r['safe'], f'time={r["escape_time"]}')

    # Compare Q1 with reference
    if mid in ref:
        new_max = round(max_time_q1, 2)
        ref_max = ref[mid]['max_arrival_time']
        check(f'M{mid} Q1 max matches reference', abs(new_max - ref_max) < 0.02,
              f'new={new_max}, ref={ref_max}')

        new_mean = round(mean_time_q1, 2)
        ref_mean = ref[mid]['mean_arrival_time']
        check(f'M{mid} Q1 mean matches reference', abs(new_mean - ref_mean) < 0.02,
              f'new={new_mean}, ref={ref_mean}')

    # Compare Q3 with reference from pipeline JSON
    mp_key = f'mine{mid}_q3'
    if mp_key in ref_pipeline:
        new_max_q3 = round(max_time_q3, 2)
        ref_max_q3 = ref_pipeline[mp_key]['max_arrival_min']
        check(f'M{mid} Q3 max matches reference', abs(new_max_q3 - ref_max_q3) < 0.02,
              f'new={new_max_q3}, ref={ref_max_q3}')

# === Step 3: Run verification ===
print('\n=== Step 3: Running Verification ===')
import verification
v_results = verification.run_all_verifications(round_num=82)

v_passed = v_results['summary']['passed']
v_failed = v_results['summary']['failed']
v_total = v_results['summary']['total']
check(f'Verification_R82_all_passed', v_failed == 0, f'passed={v_passed}/{v_total}')
check(f'Verification_R82_full_count', v_total >= 78, f'total={v_total}')

# === Summary ===
print(f'\n{"="*50}')
print(f'REPRODUCIBILITY CHECK SUMMARY')
print(f'{"="*50}')
results['summary']['passed'] = passed
results['summary']['failed'] = total - passed
results['summary']['total'] = total
print(f'Passed: {passed}/{total}')
print(f'Failed: {total - passed}/{total}')

if total - passed > 0:
    print(f'\nFailed checks:')
    for c in results['checks']:
        if c['status'] == 'FAIL':
            print(f'  [FAIL] {c["name"]}: {c["detail"]}')

# Save report
report_path = os.path.join(OUTPUT_DIR, 'reproducibility_round_082.json')
with open(report_path, 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print(f'\nReport saved: {report_path}')
