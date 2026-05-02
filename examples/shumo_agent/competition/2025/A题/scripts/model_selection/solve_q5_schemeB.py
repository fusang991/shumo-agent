"""
Round 5: Q5 求解 (运动学方案B)
5架无人机(FY1-FY5) × 至多3弹 × 3枚导弹(M1-M3)
"""
import sys, os, json, math, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from model_selection.physics_models import (
    evaluate_config, generate_target_points, occlusion_scheme_A,
    direction_vector, bomb_burst_scheme_B,
    DRONE_POSITIONS, MISSILE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, SMOKE_EFFECTIVE_DURATION, SMOKE_SINK_SPEED,
    TARGET_CENTER, SMOKE_EFFECTIVE_RADIUS
)

BASE = os.path.join(os.path.dirname(__file__), '..', '..')
OUTPUT_DIR = os.path.realpath(os.path.join(BASE, 'outputs', 'model_selection'))
os.makedirs(OUTPUT_DIR, exist_ok=True)


def evaluate_drone_missile(drone_id, missile_id, angle_deg, speed, deploy_delay, burst_delay, dt=0.1, n_target=8):
    """评估单机单弹对单导弹的遮蔽"""
    drone_pos = DRONE_POSITIONS[drone_id].copy()
    missile_pos = MISSILE_POSITIONS[missile_id].copy()
    direction = direction_vector(angle_deg)
    target_points = generate_target_points(n_target)

    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * speed * deploy_delay
    burst_pos = bomb_burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)
    if burst_pos[2] < 0:
        return 0.0

    burst_time = deploy_delay + burst_delay
    missile_dir = DECOY_ORIGIN - missile_pos
    mdist = np.linalg.norm(missile_dir)
    missile_dir = missile_dir / mdist
    missile_flight_time = mdist / MISSILE_SPEED

    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_flight_time, burst_time + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break
        m_pos = missile_pos + missile_dir * MISSILE_SPEED * t
        shielded, _, _ = occlusion_scheme_A(m_pos, [burst_pos], [burst_time], t, target_points)
        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None
        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total


def search_drone_missile(drone_id, missile_id):
    """搜索单机对单导弹的最优参数"""
    results = []
    best = {'shielding': -1}

    angles = np.arange(0, 360, 30)
    speeds = np.arange(70, 145, 10)
    deploys = np.arange(0, 22, 2)
    bursts = np.arange(1.0, 10.0, 1.0)

    for a in angles:
        for s in speeds:
            for d in deploys:
                for b in bursts:
                    shield = evaluate_drone_missile(drone_id, missile_id, float(a), float(s), float(d), float(b), dt=0.5)
                    if shield > best['shielding']:
                        best = {'drone': drone_id, 'missile': missile_id,
                                'angle': float(a), 'speed': float(s),
                                'deploy': float(d), 'burst': float(b),
                                'shielding': round(float(shield), 3)}
                    if shield > 0.5:
                        results.append({'a': float(a), 's': float(s), 'd': float(d), 'b': float(b), 'shield': round(float(shield), 3)})

    # Refine best
    if best['shielding'] > 0:
        for a in np.linspace(max(0, best['angle']-15), min(360, best['angle']+15), 7):
            for s in np.linspace(max(70, best['speed']-12), min(140, best['speed']+12), 7):
                for d in np.linspace(max(0, best['deploy']-2), best['deploy']+2, 5):
                    for b in np.linspace(max(1, best['burst']-2), best['burst']+2, 5):
                        shield = evaluate_drone_missile(drone_id, missile_id, float(a), float(s), float(d), float(b), dt=0.2)
                        if shield > best['shielding']:
                            best = {'drone': drone_id, 'missile': missile_id,
                                    'angle': round(float(a), 1), 'speed': round(float(s), 1),
                                    'deploy': round(float(d), 2), 'burst': round(float(b), 2),
                                    'shielding': round(float(shield), 3)}

    return best


def main():
    print("=" * 70)
    print("Q5 方案B - 全场景搜索")
    print("5机(FY1-FY5) × 3弹(M1-M3)")
    print("=" * 70)

    # Phase 1: Check all drone-missile pairs
    print("\nPhase 1: 逐对可行性检查")
    drones = ['FY1', 'FY2', 'FY3', 'FY4', 'FY5']
    missiles = ['M1', 'M2', 'M3']
    pair_results = {}

    for drone in drones:
        for missile in missiles:
            print(f"  {drone}→{missile}: ", end='', flush=True)
            best = search_drone_missile(drone, missile)
            pair_results[f"{drone}→{missile}"] = best
            print(f"{best['shielding']:.3f}s (角={best['angle']}°,速={best['speed']},"
                  f"投放={best['deploy']}s,起爆={best['burst']}s)")

    # Phase 2: Assignment and combined evaluation
    print("\nPhase 2: 最优分配")
    # Each drone can serve one missile per bomb, but let's first find best assignment
    # We'll use greedy: assign each missile its best non-conflicting drones

    # Build assignment table
    assignment = {}
    for missile in missiles:
        missile_results = []
        for drone in drones:
            key = f"{drone}→{missile}"
            if pair_results[key]['shielding'] > 0.5:
                missile_results.append((drone, pair_results[key]['shielding']))
        missile_results.sort(key=lambda x: -x[1])
        print(f"  {missile}: {missile_results}")
        assignment[missile] = missile_results

    # Phase 3: Compute total combined shielding
    # For each missile, use the best available drone
    print("\nPhase 3: 组合评估")

    # Strategy: FY1-FY3 are best for M1 (from Q4), FY4/FY5 for M2/M3
    # Let's assign: M1 gets FY1, M2 gets closest matches, M3 gets closest matches

    configs = []
    # M1: FY1 (from Q4 optimum)
    configs.append(('FY1', 178.0, 87.0, 0.0, 2.62, 'M1'))
    # M2: best drone-missile pair
    for drone, shield in assignment.get('M2', []):
        if drone not in [c[0] for c in configs]:
            best = pair_results[f"{drone}→M2"]
            configs.append((drone, best['angle'], best['speed'], best['deploy'], best['burst'], 'M2'))
            break
    # M3: best drone-missile pair
    for drone, shield in assignment.get('M3', []):
        if drone not in [c[0] for c in configs]:
            best = pair_results[f"{drone}→M3"]
            configs.append((drone, best['angle'], best['speed'], best['deploy'], best['burst'], 'M3'))
            break

    print("  选定分配:")
    total_combined = 0
    for cfg in configs:
        drone, angle, speed, deploy, burst, missile = cfg
        shield = evaluate_drone_missile(drone, missile, angle, speed, deploy, burst, dt=0.05, n_target=16)
        print(f"    {drone}→{missile}: {shield:.3f}s")
        total_combined += shield

    print(f"  合计(独立): {total_combined:.3f}s")

    # Save results
    result = {
        'problem': 5,
        'kinematic_scheme': 'B (继承水平速度)',
        'pair_results': pair_results,
        'assignment': [{'drone': c[0], 'missile': c[4], 'angle': c[1], 'speed': c[2],
                        'deploy_delay': c[3], 'burst_delay': c[4]} for c in configs],
        'total_shielding_s': round(total_combined, 3),
        'old_result': '方案A下Q5=13.85s (FY1→M1:4.85, FY2→M2:4.60, FY3→M3:4.40)',
    }

    out_path = os.path.join(OUTPUT_DIR, 'q5_scheme_B_results.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n结果保存: {out_path}")

    return result


if __name__ == '__main__':
    main()
