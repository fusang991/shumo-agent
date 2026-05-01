"""
灵敏度分析脚本
对Q2-Q5关键参数进行±10%扰动，分析有效遮蔽时长的变化
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from solve_q2_fast import (evaluate, generate_target_points, DRONE_POSITIONS,
                            MISSILE_POSITIONS, direction_vector, MISSILE_SPEED,
                            SMOKE_RADIUS, SMOKE_DURATION, SMOKE_SINK, G,
                            DECOY_ORIGIN)


def analyze_q2():
    """Q2单参数灵敏度分析 (FY1 -> M1)"""
    print("=" * 70)
    print("Q2 灵敏度分析: FY1 -> M1")
    print("基准参数: 角度=174°, 速度=130 m/s, 投放=0.5s, 起爆=2.0s")
    print("基准结果: 4.85s")
    print("=" * 70)

    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(16)

    base = {'angle': 174, 'speed': 130, 'deploy': 0.5, 'burst': 2.0}
    base_shield, _, _ = evaluate(
        base['angle'], base['speed'], base['deploy'], base['burst'],
        drone_pos, missile_pos, target_points, dt=0.1
    )

    params = [
        ('angle', '飞行方向角 (°)', base['angle'], 174),
        ('speed', '飞行速度 (m/s)', base['speed'], 130),
        ('deploy', '投放延时 (s)', base['deploy'], 0.5),
        ('burst', '起爆延时 (s)', base['burst'], 2.0),
    ]

    results = []
    for key, label, base_val, nominal in params:
        print(f"\n--- {label} ---")
        row = {'parameter': label, 'nominal': nominal, 'base_shielding': round(base_shield, 3)}
        perturbations = []

        for pct in [-20, -15, -10, -5, -2, -1, 0, 1, 2, 5, 10, 15, 20]:
            perturbed_val = base_val * (1 + pct / 100.0)
            if key == 'angle':
                perturbed_val = max(0, min(360, perturbed_val))
            elif key == 'speed':
                perturbed_val = max(70, min(140, perturbed_val))
            elif key == 'deploy':
                perturbed_val = max(0.1, perturbed_val)
            elif key == 'burst':
                perturbed_val = max(1.0, min(20, perturbed_val))

            kw = base.copy()
            kw[key] = perturbed_val
            shield, _, _ = evaluate(
                kw['angle'], kw['speed'], kw['deploy'], kw['burst'],
                drone_pos, missile_pos, target_points, dt=0.1
            )

            actual_pct = (perturbed_val - base_val) / base_val * 100
            perturbations.append({
                'perturbation_pct': round(actual_pct, 1),
                'param_value': round(perturbed_val, 2),
                'shielding_s': round(shield, 3),
                'delta_s': round(shield - base_shield, 3),
            })
            print(f"  {actual_pct:+5.1f}% (={perturbed_val:.2f}): {shield:.3f}s ({shield - base_shield:+.3f}s)")

        row['perturbations'] = perturbations
        results.append(row)

    return results


def analyze_q5_pair(drone_id, missile_id, params, label):
    """Q5中特定无人机-导弹对的灵敏度分析"""
    print(f"\n{'=' * 70}")
    print(f"Q5 灵敏度分析: {drone_id} -> {missile_id} ({label})")
    base_str = ", ".join(f"{k}={v}" for k, v in params.items())
    print(f"基准参数: {base_str}")
    print("=" * 70)

    drone_pos = DRONE_POSITIONS[drone_id]
    missile_pos = MISSILE_POSITIONS[missile_id]
    target_points = generate_target_points(16)

    results = []
    for key, label_p in [
        ('angle', f'{drone_id}飞行方向角 (°)'),
        ('speed', f'{drone_id}飞行速度 (m/s)'),
        ('fly_time', f'{drone_id}飞行时间 (s)'),
        ('burst', f'{drone_id}起爆延时 (s)'),
    ]:
        if key == 'fly_time':
            continue  # will handle separately

        base_val = params[key]
        print(f"\n--- {label_p} ---")

        row_p = {'parameter': label_p, 'nominal': base_val}
        perturbations = []

        for pct in [-20, -15, -10, -5, -2, 0, 2, 5, 10, 15, 20]:
            perturbed_val = base_val * (1 + pct / 100.0)
            if key == 'angle':
                perturbed_val = perturbed_val % 360
            elif key == 'speed':
                perturbed_val = max(70, min(140, perturbed_val))
            elif key == 'burst':
                perturbed_val = max(1.0, min(15, perturbed_val))

            # Evaluate
            if 'fly_time' in params:
                # Has pre-flight time - the drone flies first, then deploys
                fly_t = params['fly_time']
                # Deploy happens after fly_time of flight
                angle = params['angle']
                speed = params['speed']
                deploy_val = params['deploy']
                burst_val = params['burst']

                if key == 'angle':
                    angle = perturbed_val
                elif key == 'speed':
                    speed = perturbed_val
                elif key == 'burst':
                    burst_val = perturbed_val

                # Drone initial position + pre-flight displacement
                direction = direction_vector(angle)
                flight_offset = direction * speed * fly_t
                adjusted_drone_pos = drone_pos.copy()
                adjusted_drone_pos[:2] += flight_offset[:2]

                shield, _, _ = evaluate(
                    angle, speed, deploy_val, burst_val,
                    adjusted_drone_pos, missile_pos, target_points, dt=0.1
                )
            else:
                kwargs = params.copy()
                if key in kwargs:
                    kwargs[key] = perturbed_val
                shield, _, _ = evaluate(
                    kwargs.get('angle', params['angle']),
                    kwargs.get('speed', params['speed']),
                    kwargs.get('deploy', params['deploy']),
                    kwargs.get('burst', params['burst']),
                    drone_pos, missile_pos, target_points, dt=0.1
                )

            actual_pct = 0
            if base_val != 0:
                actual_pct = (perturbed_val - base_val) / base_val * 100

            perturbations.append({
                'perturbation_pct': round(actual_pct, 1),
                'param_value': round(perturbed_val, 2),
                'shielding_s': round(shield, 3),
            })
            print(f"  {actual_pct:+5.1f}% (={perturbed_val:.2f}): {shield:.3f}s")

        row_p['perturbations'] = perturbations
        results.append(row_p)

    return results


def analyze_q5():
    """Q5全场景灵敏度"""
    # FY2 -> M2: fly 9s at 240°, 130m/s, deploy 0.5s, burst 5.0s
    # FY3 -> M3: fly 22s at 90°, 130m/s, deploy 0.5s, burst 3.0s

    all_results = {}

    # FY2 -> M2 with pre-flight
    fy2_params = {'angle': 240, 'speed': 130, 'fly_time': 9.0,
                  'deploy': 0.5, 'burst': 5.0}
    fy2_results = []

    drone_pos = DRONE_POSITIONS['FY2']
    missile_pos = MISSILE_POSITIONS['M2']
    target_points = generate_target_points(16)

    print(f"\n{'=' * 70}")
    print("Q5 FY2 -> M2 灵敏度分析")
    print("基准: 飞行9s@240° + 投放0.5s + 起爆5.0s")
    print("=" * 70)

    base_shield_fy2 = None
    for pct in [0]:
        angle, speed = 240, 130
        direction = direction_vector(angle)
        flight_offset = direction * speed * 9.0
        adj_pos = drone_pos.copy()
        adj_pos[:2] += flight_offset[:2]
        base_shield_fy2, _, _ = evaluate(angle, speed, 0.5, 5.0,
                                          adj_pos, missile_pos,
                                          target_points, dt=0.1)
    print(f"基准遮蔽: {base_shield_fy2:.3f}s")

    for key, label_p in [
        ('angle', 'FY2飞行方向角 (°)'),
        ('speed', 'FY2飞行速度 (m/s)'),
        ('fly_time', 'FY2飞行时间 (s)'),
        ('burst', 'FY2起爆延时 (s)'),
    ]:
        base_val = {'angle': 240, 'speed': 130, 'fly_time': 9.0, 'burst': 5.0}[key]
        print(f"\n--- {label_p} ---")
        fy2_row = {'parameter': label_p, 'nominal': base_val, 'base_shielding': round(base_shield_fy2, 3)}
        perturbations = []

        for pct in [-20, -15, -10, -5, -2, 0, 2, 5, 10, 15, 20]:
            perturbed_val = base_val * (1 + pct / 100.0)
            if key == 'angle':
                perturbed_val = perturbed_val % 360
            elif key == 'speed':
                perturbed_val = max(70, min(140, perturbed_val))
            elif key == 'burst':
                perturbed_val = max(1.0, min(15, perturbed_val))
            elif key == 'fly_time':
                perturbed_val = max(0, perturbed_val)

            angle = 240 if key != 'angle' else perturbed_val
            speed = 130 if key != 'speed' else perturbed_val
            fly_t = 9.0 if key != 'fly_time' else perturbed_val
            burst = 5.0 if key != 'burst' else perturbed_val

            direction = direction_vector(angle)
            flight_offset = direction * speed * fly_t
            adj_pos = drone_pos.copy()
            adj_pos[:2] += flight_offset[:2]

            shield, _, _ = evaluate(angle, speed, 0.5, burst,
                                    adj_pos, missile_pos,
                                    target_points, dt=0.1)
            actual_pct = 0 if base_val == 0 else (perturbed_val - base_val) / base_val * 100
            perturbations.append({
                'perturbation_pct': round(actual_pct, 1),
                'param_value': round(perturbed_val, 2),
                'shielding_s': round(shield, 3),
                'delta_s': round(shield - base_shield_fy2, 3),
            })
            print(f"  {actual_pct:+5.1f}% (={perturbed_val:.2f}): {shield:.3f}s ({shield - base_shield_fy2:+.3f}s)")

        fy2_row['perturbations'] = perturbations
        fy2_results.append(fy2_row)

    all_results['FY2_M2'] = fy2_results

    # FY3 -> M3
    fy3_params = {'angle': 90, 'speed': 130, 'fly_time': 22.0,
                  'deploy': 0.5, 'burst': 3.0}
    fy3_results = []

    drone_pos = DRONE_POSITIONS['FY3']
    missile_pos = MISSILE_POSITIONS['M3']
    target_points = generate_target_points(16)

    print(f"\n{'=' * 70}")
    print("Q5 FY3 -> M3 灵敏度分析")
    print("基准: 飞行22s@90° + 投放0.5s + 起爆3.0s")
    print("=" * 70)

    base_shield_fy3 = None
    angle, speed = 90, 130
    direction = direction_vector(angle)
    flight_offset = direction * speed * 22.0
    adj_pos = drone_pos.copy()
    adj_pos[:2] += flight_offset[:2]
    base_shield_fy3, _, _ = evaluate(angle, speed, 0.5, 3.0,
                                      adj_pos, missile_pos,
                                      target_points, dt=0.1)
    print(f"基准遮蔽: {base_shield_fy3:.3f}s")

    for key, label_p in [
        ('angle', 'FY3飞行方向角 (°)'),
        ('speed', 'FY3飞行速度 (m/s)'),
        ('fly_time', 'FY3飞行时间 (s)'),
        ('burst', 'FY3起爆延时 (s)'),
    ]:
        base_val = {'angle': 90, 'speed': 130, 'fly_time': 22.0, 'burst': 3.0}[key]
        print(f"\n--- {label_p} ---")
        fy3_row = {'parameter': label_p, 'nominal': base_val, 'base_shielding': round(base_shield_fy3, 3)}
        perturbations = []

        for pct in [-20, -15, -10, -5, -2, 0, 2, 5, 10, 15, 20]:
            perturbed_val = base_val * (1 + pct / 100.0)
            if key == 'angle':
                perturbed_val = perturbed_val % 360
            elif key == 'speed':
                perturbed_val = max(70, min(140, perturbed_val))
            elif key == 'burst':
                perturbed_val = max(1.0, min(15, perturbed_val))
            elif key == 'fly_time':
                perturbed_val = max(0, perturbed_val)

            angle = 90 if key != 'angle' else perturbed_val
            speed = 130 if key != 'speed' else perturbed_val
            fly_t = 22.0 if key != 'fly_time' else perturbed_val
            burst = 3.0 if key != 'burst' else perturbed_val

            direction = direction_vector(angle)
            flight_offset = direction * speed * fly_t
            adj_pos = drone_pos.copy()
            adj_pos[:2] += flight_offset[:2]

            shield, _, _ = evaluate(angle, speed, 0.5, burst,
                                    adj_pos, missile_pos,
                                    target_points, dt=0.1)
            actual_pct = 0 if base_val == 0 else (perturbed_val - base_val) / base_val * 100
            perturbations.append({
                'perturbation_pct': round(actual_pct, 1),
                'param_value': round(perturbed_val, 2),
                'shielding_s': round(shield, 3),
                'delta_s': round(shield - base_shield_fy3, 3),
            })
            print(f"  {actual_pct:+5.1f}% (={perturbed_val:.2f}): {shield:.3f}s ({shield - base_shield_fy3:+.3f}s)")

        fy3_row['perturbations'] = perturbations
        fy3_results.append(fy3_row)

    all_results['FY3_M3'] = fy3_results

    return all_results


def summarize_sensitivity(results_q2, results_q5):
    """生成灵敏度汇总表"""
    print("\n\n" + "=" * 70)
    print("灵敏度分析汇总")
    print("=" * 70)

    summary = []

    for scenario_results, scenario_label in [
        (results_q2, 'Q2 FY1→M1'),
    ]:
        for row in scenario_results:
            param = row['parameter']
            base = row['base_shielding']
            deltas = []
            for p in row['perturbations']:
                if abs(p['perturbation_pct']) < 1:
                    continue  # skip near-zero
                deltas.append((p['perturbation_pct'], p['delta_s']))

            max_neg = min(deltas, key=lambda x: x[1])
            max_pos = max(deltas, key=lambda x: x[1])
            summary.append({
                'scenario': scenario_label,
                'parameter': param,
                'nominal': row['nominal'],
                'base_shielding_s': base,
                'max_sensitivity': f"{max_neg[0]:+.0f}% -> {max_neg[1]:+.3f}s, "
                                   f"{max_pos[0]:+.0f}% -> {max_pos[1]:+.3f}s",
            })

    for scenario_label in ['FY2_M2', 'FY3_M3']:
        for row in results_q5[scenario_label]:
            param = row['parameter']
            base = row['base_shielding']
            deltas = []
            for p in row['perturbations']:
                if abs(p['perturbation_pct']) < 1:
                    continue
                deltas.append((p['perturbation_pct'], p['delta_s']))

            if not deltas:
                continue
            max_neg = min(deltas, key=lambda x: x[1])
            max_pos = max(deltas, key=lambda x: x[1])
            summary.append({
                'scenario': f'Q5 {scenario_label}',
                'parameter': param,
                'nominal': row['nominal'],
                'base_shielding_s': base,
                'max_sensitivity': f"{max_neg[0]:+.0f}% -> {max_neg[1]:+.3f}s, "
                                   f"{max_pos[0]:+.0f}% -> {max_pos[1]:+.3f}s",
            })

    print(f"{'场景':<20} {'参数':<20} {'基准值':<10} {'基准遮蔽':<10} {'灵敏度范围'}")
    print("-" * 90)
    for s in summary:
        print(f"{s['scenario']:<20} {s['parameter']:<20} {s['nominal']:<10} "
              f"{s['base_shielding_s']:<10} {s['max_sensitivity']}")

    return summary


def main():
    print("=" * 70)
    print("灵敏度分析")
    print("对Q2-Q5关键参数进行±10%扰动分析")
    print("=" * 70)

    # Q2 sensitivity
    q2_results = analyze_q2()

    # Q5 sensitivity
    q5_results = analyze_q5()

    # Summary
    summary = summarize_sensitivity(q2_results, q5_results)

    # Save results
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    full = {
        'q2': q2_results,
        'q5': q5_results,
        'summary': summary,
    }

    with open(os.path.join(output_dir, 'sensitivity_analysis.json'), 'w',
              encoding='utf-8') as f:
        json.dump(full, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存到 {output_dir}/sensitivity_analysis.json")


if __name__ == '__main__':
    main()
