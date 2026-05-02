"""
方案B灵敏度分析
对Q2/Q4/Q5最优参数进行±5%/±20%扰动，分析遮蔽时长变化
"""
import sys, os, json, math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_models import (
    evaluate_config, generate_target_points,
    DRONE_POSITIONS, MISSILE_POSITIONS
)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)

PERTURBATIONS = [-20, -15, -10, -5, -2, -1, 0, 1, 2, 5, 10, 15, 20]


def analyze_single(drone_id, missile_id, params, label, dt=0.1):
    """Single drone-missile sensitivity analysis"""
    drone_pos = DRONE_POSITIONS[drone_id]
    missile_pos = MISSILE_POSITIONS[missile_id]
    target_points = generate_target_points(16)

    angle = params['angle']
    speed = params['speed']
    deploy = params['deploy']
    burst = params['burst']

    # Compute baseline
    base_shield, base_drop, base_burst = evaluate_config(
        angle, speed, deploy, burst,
        drone_pos, missile_pos, target_points,
        kinematic_scheme='B', occlusion_scheme='A', dt=dt
    )
    print(f"\n{'='*70}")
    print(f"{label}: {drone_id} -> {missile_id}")
    print(f"  基准: 角度={angle}°, 速度={speed}m/s, 投放={deploy}s, 起爆={burst}s")
    print(f"  基准遮蔽: {base_shield:.3f}s")
    print(f"  起爆点: ({base_burst[0]:.1f}, {base_burst[1]:.1f}, {base_burst[2]:.1f})")

    param_configs = [
        ('angle', '飞行方向角 (°)', angle),
        ('speed', '飞行速度 (m/s)', speed),
        ('deploy', '投放延时 (s)', deploy),
        ('burst', '起爆延时 (s)', burst),
    ]

    results = []
    for key, label_p, base_val in param_configs:
        print(f"\n--- {label_p} ---")
        row = {'parameter': label_p, 'nominal': base_val, 'base_shielding': round(base_shield, 3)}
        perturbations = []

        for pct in PERTURBATIONS:
            perturbed_val = base_val * (1 + pct / 100.0)

            # Clamp
            if key == 'angle':
                perturbed_val = perturbed_val % 360
            elif key == 'speed':
                perturbed_val = max(70, min(140, perturbed_val))
            elif key == 'deploy':
                perturbed_val = max(0.0, min(30, perturbed_val))
            elif key == 'burst':
                perturbed_val = max(0.5, min(20, perturbed_val))

            kw = dict(angle=angle, speed=speed, deploy=deploy, burst=burst)
            kw[key] = perturbed_val

            shield, _, _ = evaluate_config(
                kw['angle'], kw['speed'], kw['deploy'], kw['burst'],
                drone_pos, missile_pos, target_points,
                kinematic_scheme='B', occlusion_scheme='A', dt=dt
            )

            perturbations.append({
                'perturbation_pct': round(pct, 1),
                'param_value': round(perturbed_val, 2),
                'shielding_s': round(shield, 3),
                'delta_s': round(shield - base_shield, 3),
            })
            print(f"  {pct:+5.1f}% (={perturbed_val:.2f}): {shield:.3f}s ({shield - base_shield:+.3f}s)")

        row['perturbations'] = perturbations
        results.append(row)

    return results, round(base_shield, 3)


def analyze_q2():
    """Q2: FY1 -> M1"""
    params = {'angle': 178.0, 'speed': 87.0, 'deploy': 0.0, 'burst': 2.62}
    return analyze_single('FY1', 'M1', params, 'Q2')


def analyze_q4():
    """Q4: FY1 + FY2 + FY3 all -> M1"""
    configs = [
        ('FY1', {'angle': 178.0, 'speed': 87.0, 'deploy': 0.0, 'burst': 2.62}),
        ('FY2', {'angle': 260.0, 'speed': 80.0, 'deploy': 11.0, 'burst': 6.5}),
        ('FY3', {'angle': 95.0, 'speed': 140.0, 'deploy': 17.5, 'burst': 4.75}),
    ]
    all_results = {}
    total_base = 0.0
    for drone_id, params in configs:
        res, base = analyze_single(drone_id, 'M1', params, f'Q4 {drone_id}')
        all_results[drone_id] = {'results': res, 'base_shielding': base}
        total_base += base
    all_results['_total_base'] = round(total_base, 2)
    print(f"\n  Q4 合计: {total_base:.2f}s")
    return all_results


def analyze_q5():
    """Q5 key pairs"""
    configs = [
        ('FY1', 'M1', {'angle': 178.0, 'speed': 87.0, 'deploy': 0.0, 'burst': 2.62}),
        ('FY3', 'M1', {'angle': 100.0, 'speed': 131.0, 'deploy': 19.0, 'burst': 5.0}),
        ('FY2', 'M2', {'angle': 225.0, 'speed': 102.0, 'deploy': 8.0, 'burst': 6.0}),
        ('FY5', 'M2', {'angle': 130.0, 'speed': 140.0, 'deploy': 18.0, 'burst': 4.0}),
    ]
    all_results = {}
    total_base = 0.0
    for drone_id, missile_id, params in configs:
        label = f'Q5 {drone_id}->{missile_id}'
        res, base = analyze_single(drone_id, missile_id, params, label)
        key = f'{drone_id}_{missile_id}'
        all_results[key] = {'results': res, 'base_shielding': base}
        total_base += base
    all_results['_total_base'] = round(total_base, 2)
    print(f"\n  Q5 有效合计: {total_base:.2f}s (M1: FY1+FY3={all_results.get('FY1_M1',{}).get('base_shielding',0)}+{all_results.get('FY3_M1',{}).get('base_shielding',0)}, M2: FY2+FY5={all_results.get('FY2_M2',{}).get('base_shielding',0)}+{all_results.get('FY5_M2',{}).get('base_shielding',0)})")
    return all_results


def _extract_rows(data, prefix=''):
    """Recursively extract perturbation rows from nested results"""
    rows = []
    if isinstance(data, dict):
        if 'results' in data:
            # Direct result entry (Q2 style)
            for row in data['results']:
                rows.append((prefix, row))
        else:
            for k, v in data.items():
                if k.startswith('_'):
                    continue
                rows.extend(_extract_rows(v, f'{prefix} {k}' if prefix else k))
    return rows


def summarize(all_results):
    """Generate summary table"""
    print("\n\n" + "=" * 70)
    print("灵敏度分析汇总")
    print("=" * 70)

    summary = []
    for scenario_key, scenario_data in all_results.items():
        if scenario_key.startswith('_'):
            continue
        for row in _extract_rows(scenario_data):
            label = row[0]
            data = row[1]
            base = data['base_shielding']
            deltas = [(p['perturbation_pct'], p['delta_s']) for p in data['perturbations']
                      if abs(p['perturbation_pct']) >= 2]

            if not deltas:
                continue
            max_neg = min(deltas, key=lambda x: x[1])
            max_pos = max(deltas, key=lambda x: x[1])
            summary.append({
                'scenario': label,
                'parameter': data['parameter'],
                'nominal': data['nominal'],
                'base_shielding_s': base,
                'worst_delta_s': round(max_neg[1], 3),
                'best_delta_s': round(max_pos[1], 3),
                'sensitivity_range': f"{max_neg[0]:+.0f}% -> {max_neg[1]:+.3f}s, {max_pos[0]:+.0f}% -> {max_pos[1]:+.3f}s",
            })

    print(f"\n{'场景':<25} {'参数':<20} {'基准值':<10} {'基准遮蔽':<10} {'灵敏度范围'}")
    print("-" * 95)
    for s in summary:
        print(f"{s['scenario']:<25} {s['parameter']:<20} {s['nominal']:<10} {s['base_shielding_s']:<10} {s['sensitivity_range']}")

    return summary


def main():
    print("=" * 70)
    print("方案B 灵敏度分析 (±5%/±20% 参数扰动)")
    print("=" * 70)

    full_results = {}

    print("\n\n--- Q2 灵敏度分析 ---")
    q2_results, q2_base = analyze_q2()
    full_results['Q2_FY1_M1'] = {'results': q2_results, 'base_shielding': q2_base}

    print("\n\n--- Q4 灵敏度分析 ---")
    q4_results = analyze_q4()
    full_results['Q4'] = q4_results

    print("\n\n--- Q5 灵敏度分析 ---")
    q5_results = analyze_q5()
    full_results['Q5'] = q5_results

    summary = summarize(full_results)

    # Save
    output = {
        'full_results': full_results,
        'summary': summary,
        '_note': 'All results under scheme B (继承水平速度) with occlusion scheme A (任意采样点)',
        '_perturbations_tested': PERTURBATIONS,
    }

    out_path = os.path.join(OUTPUT_DIR, 'sensitivity_analysis_schemeB.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {out_path}")


if __name__ == '__main__':
    main()
