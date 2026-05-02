"""
Round 4: Q4 求解 (运动学方案B)
FY1 + FY2 + FY3 各1弹 对 M1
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


def evaluate_multi_drone_bombs(drone_configs, missile_pos, target_points, dt=0.1):
    """
    评估多机多弹累积遮蔽时长

    drone_configs: list of (drone_id, angle_deg, speed, deploy_delay, burst_delay)
    """
    missile_dir = DECOY_ORIGIN - missile_pos
    mdist = np.linalg.norm(missile_dir)
    missile_dir = missile_dir / mdist
    missile_flight_time = mdist / MISSILE_SPEED

    # Compute all burst positions and times
    burst_positions = []
    burst_times = []

    for drone_id, angle, speed, deploy, burst_delay in drone_configs:
        drone_pos = DRONE_POSITIONS[drone_id].copy()
        direction = direction_vector(angle)

        # Drop position
        drop_pos = drone_pos.copy()
        drop_pos[:2] += direction[:2] * speed * deploy

        # Burst position (scheme B)
        burst_pos = bomb_burst_scheme_B(drop_pos, angle, speed, burst_delay)
        if burst_pos[2] < 0:
            return 0.0

        burst_time = deploy + burst_delay
        burst_positions.append(burst_pos)
        burst_times.append(burst_time)

    # Evaluate cumulative shielding
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_flight_time, max(burst_times) + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break
        m_pos = missile_pos + missile_dir * MISSILE_SPEED * t

        shielded = False
        for bp, bt in zip(burst_positions, burst_times):
            shielded_now, _, _ = occlusion_scheme_A(m_pos, [bp], [bt], t, target_points)
            if shielded_now:
                shielded = True
                break

        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None
        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total


def search_single_drone(drone_id, target_points, fix_params=None):
    """
    搜索单架无人机对M1的最优投放策略

    fix_params: optional (angle, speed, deploy, burst) to evaluate only
    """
    drone_pos = DRONE_POSITIONS[drone_id]
    missile_pos = MISSILE_POSITIONS['M1']

    print(f"\n{'='*50}")
    print(f"搜索 {drone_id} 最优参数")
    print(f"{'='*50}")

    if fix_params:
        angle, speed, deploy, burst = fix_params
        shield = evaluate_multi_drone_bombs(
            [(drone_id, angle, speed, deploy, burst)], missile_pos, target_points, dt=0.2
        )
        print(f"  固定参数: 角={angle}° 速={speed} 投放={deploy}s 起爆={burst}s => {shield:.3f}s")
        return {'angle': angle, 'speed': speed, 'deploy': deploy, 'burst': burst, 'shielding': shield}

    # Phase 1: Coarse grid
    best = {'shielding': -1.0}
    n_total = 0

    angles = np.arange(0, 360, 30)
    speeds = np.arange(70, 145, 10)
    deploys = np.arange(0, 15, 2)
    bursts = np.arange(1.0, 10.0, 1.0)

    for angle in angles:
        for speed in speeds:
            for deploy in deploys:
                for burst in bursts:
                    shield = evaluate_multi_drone_bombs(
                        [(drone_id, float(angle), float(speed), float(deploy), float(burst))],
                        missile_pos, target_points, dt=0.5
                    )
                    n_total += 1
                    if shield > best['shielding']:
                        best = {
                            'angle': float(angle), 'speed': float(speed),
                            'deploy': float(deploy), 'burst': float(burst),
                            'shielding': round(float(shield), 3)
                        }

    print(f"  粗搜索: {n_total}组合, 最优: {best['shielding']:.3f}s "
          f"(角={best['angle']}°, 速={best['speed']}, "
          f"投放={best['deploy']}s, 起爆={best['burst']}s)")

    if best['shielding'] <= 0:
        # Try finer grid with more angles
        print("  粗搜索无有效结果，尝试更细网格...")
        angles = np.arange(0, 360, 15)
        for angle in angles:
            for speed in speeds:
                for deploy in deploys:
                    for burst in bursts:
                        shield = evaluate_multi_drone_bombs(
                            [(drone_id, float(angle), float(speed), float(deploy), float(burst))],
                            missile_pos, target_points, dt=0.5
                        )
                        if shield > best['shielding']:
                            best = {
                                'angle': float(angle), 'speed': float(speed),
                                'deploy': float(deploy), 'burst': float(burst),
                                'shielding': round(float(shield), 3)
                            }
        print(f"  细搜索最优: {best['shielding']:.3f}s "
              f"(角={best['angle']}°, 速={best['speed']}, "
              f"投放={best['deploy']}s, 起爆={best['burst']}s)")

    return best


def main():
    print("=" * 70)
    print("Q4 求解 (方案B: 继承水平速度)")
    print("FY1 + FY2 + FY3 各1弹 → M1")
    print("=" * 70)

    target_points = generate_target_points(12)
    missile_pos = MISSILE_POSITIONS['M1']

    # === Step 1: FY1 (from Q3 optimum) ===
    print("\nStep 1: FY1 最优参数 (复用Q3结果)")
    fy1_opt = {'angle': 178.0, 'speed': 87.0, 'deploy': 0.0, 'burst': 2.62}
    fy1_shield = evaluate_multi_drone_bombs(
        [('FY1', fy1_opt['angle'], fy1_opt['speed'], fy1_opt['deploy'], fy1_opt['burst'])],
        missile_pos, generate_target_points(16), dt=0.05
    )
    fy1_opt['shielding'] = round(fy1_shield, 3)
    print(f"  FY1 单独: {fy1_opt['shielding']:.3f}s")

    # === Step 2: Check if FY2 can contribute ===
    print("\nStep 2: FY2 可行性检查")
    fy2_opt = search_single_drone('FY2', target_points)
    if fy2_opt['shielding'] > 1.0:
        print(f"  ✓ FY2 可贡献 {fy2_opt['shielding']:.3f}s")
    else:
        print(f"  ✗ FY2 遮蔽时长 {fy2_opt['shielding']:.3f}s < 1s, 几何约束")

    # === Step 3: Check if FY3 can contribute ===
    print("\nStep 3: FY3 可行性检查")
    fy3_opt = search_single_drone('FY3', target_points)
    if fy3_opt['shielding'] > 1.0:
        print(f"  ✓ FY3 可贡献 {fy3_opt['shielding']:.3f}s")
    else:
        print(f"  ✗ FY3 遮蔽时长 {fy3_opt['shielding']:.3f}s < 1s, 几何约束")

    # === Step 4: Combined evaluation ===
    print("\nStep 4: 组合评估")
    configs = [('FY1', fy1_opt['angle'], fy1_opt['speed'], fy1_opt['deploy'], fy1_opt['burst'])]

    if fy2_opt['shielding'] > 0.0:
        configs.append(('FY2', fy2_opt['angle'], fy2_opt['speed'], fy2_opt['deploy'], fy2_opt['burst']))
    if fy3_opt['shielding'] > 0.0:
        configs.append(('FY3', fy3_opt['angle'], fy3_opt['speed'], fy3_opt['deploy'], fy3_opt['burst']))

    target_fine = generate_target_points(16)
    combined_shield = evaluate_multi_drone_bombs(configs, missile_pos, target_fine, dt=0.05)
    fy1_only_shield = evaluate_multi_drone_bombs(
        [('FY1', fy1_opt['angle'], fy1_opt['speed'], fy1_opt['deploy'], fy1_opt['burst'])],
        missile_pos, target_fine, dt=0.05
    )

    print(f"\n{'='*70}")
    print(f"Q4 结果 (方案B)")
    print(f"{'='*70}")
    print(f"  FY1 单独: {fy1_only_shield:.3f}s")
    print(f"  全部组合: {combined_shield:.3f}s")
    print(f"  增幅: {combined_shield - fy1_only_shield:+.3f}s")

    # Build result
    result = {
        'problem': 4,
        'kinematic_scheme': 'B',
        'target': 'M1',
        'total_shielding_time_s': round(combined_shield, 3),
        'fy1_only_shielding_s': round(fy1_only_shield, 3),
        'drones': [],
        'old_result': '方案A下Q4=5.00s (FY1贡献4.85s, FY2/FY3离LOS过远)',
    }

    for c in configs:
        result['drones'].append({
            'drone_id': c[0],
            'flight_angle_deg': c[1],
            'flight_speed_m_s': c[2],
            'deploy_delay_s': c[3],
            'burst_delay_s': c[4],
        })

    # Save (fixing path issue)
    out_path = os.path.join(OUTPUT_DIR, 'q4_scheme_B_results.json')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n结果保存: {out_path}")

    return result


if __name__ == '__main__':
    main()
