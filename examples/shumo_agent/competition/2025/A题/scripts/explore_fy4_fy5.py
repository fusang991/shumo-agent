"""
FY4/FY5 非常规航线探索
尝试大范围航线调整、长时间预飞行，评估对所有3枚导弹的遮蔽潜力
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
                            DECOY_ORIGIN, fast_shielding_check)


def shielded_by_any_missile(drone_id, fly_angle, fly_speed, fly_time,
                             deploy_delay, burst_delay, dt=0.2):
    """
    检查无人机能否通过长时间预飞行+投放，遮蔽任意一枚导弹
    """
    drone_pos = DRONE_POSITIONS[drone_id]
    direction = direction_vector(fly_angle)

    # Pre-flight displacement
    flight_offset = direction * fly_speed * fly_time
    adjusted_pos = drone_pos.copy()
    adjusted_pos[:2] += flight_offset[:2]

    # Deploy and burst
    deploy_offset = direction * fly_speed * deploy_delay
    drop_pos = adjusted_pos.copy()
    drop_pos[:2] += deploy_offset[:2]

    # Free fall
    burst_pos = drop_pos.copy()
    burst_pos[2] -= 0.5 * G * burst_delay ** 2

    if burst_pos[2] < 0:
        return {}, None

    burst_time = fly_time + deploy_delay + burst_delay
    target_points = generate_target_points(8)

    results = {}
    for missile_id in ['M1', 'M2', 'M3']:
        m_pos = MISSILE_POSITIONS[missile_id]
        m_dir = (DECOY_ORIGIN - m_pos)
        m_dist = np.linalg.norm(m_dir)
        m_dir = m_dir / m_dist
        m_flight_time = m_dist / MISSILE_SPEED

        max_t = max(m_flight_time, burst_time + SMOKE_DURATION)
        total = 0.0
        shield_start = None
        t = 0.0

        while t <= max_t:
            if t > m_flight_time:
                break

            mp = m_pos + m_dir * MISSILE_SPEED * t
            shielded = fast_shielding_check(mp, burst_pos, target_points,
                                             burst_time, t, burst_time + SMOKE_DURATION)

            if shielded and shield_start is None:
                shield_start = t
            elif not shielded and shield_start is not None:
                total += t - shield_start
                shield_start = None
            t += dt

        if shield_start is not None:
            total += max_t - shield_start

        if total > 0:
            results[missile_id] = round(total, 3)

    return results, burst_pos


def main():
    print("=" * 70)
    print("FY4/FY5 非常规航线探索")
    print("尝试: ①长时间预飞行(5-30s) ②大范围方向角 ③不同起爆延时")
    print("=" * 70)

    all_results = {}

    for drone_id in ['FY4', 'FY5']:
        print(f"\n\n{'=' * 70}")
        print(f"{drone_id} 探索")
        print(f"初始位置: {DRONE_POSITIONS[drone_id]}")
        print(f"{'=' * 70}")

        drone_results = []

        # Wide search: different angles, fly times, burst delays
        angles = list(range(0, 360, 15))
        fly_times = [5, 10, 15, 20, 25, 30]
        deploy_delays = [0.5]
        burst_delays = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]

        total_combos = len(angles) * len(fly_times) * len(deploy_delays) * len(burst_delays)
        print(f"搜索组合: {total_combos}")
        count = 0

        for angle in angles:
            for fly_t in fly_times:
                for deploy in deploy_delays:
                    for burst in burst_delays:
                        results, bpos = shielded_by_any_missile(
                            drone_id, angle, 130, fly_t, deploy, burst
                        )

                        if results:
                            drone_results.append({
                                'angle_deg': float(angle),
                                'fly_time_s': float(fly_t),
                                'deploy_delay_s': float(deploy),
                                'burst_delay_s': float(burst),
                                'burst_pos': [round(float(bpos[0]), 1),
                                              round(float(bpos[1]), 1),
                                              round(float(bpos[2]), 1)],
                                'shielding': results,
                            })

                            shielding_str = ", ".join(
                                f"{k}:{v:.2f}s" for k, v in results.items()
                            )
                            print(f"  角度={angle:3d}° 飞行={fly_t:2d}s "
                                  f"投放={deploy:.1f}s 起爆={burst:.1f}s -> {shielding_str}")

                        count += 1

        # Sort by best total shielding
        drone_results.sort(key=lambda x: sum(x['shielding'].values()), reverse=True)

        all_results[drone_id] = {
            'total_valid': len(drone_results),
            'best_overall': drone_results[:10] if drone_results else [],
        }

        print(f"\n{drone_id} 有效方案数: {len(drone_results)}")
        if drone_results:
            best = drone_results[0]
            total_shield = sum(best['shielding'].values())
            print(f"最优方案: 角度={best['angle_deg']}° 飞行={best['fly_time_s']}s "
                  f"投放={best['deploy_delay_s']}s 起爆={best['burst_delay_s']}s "
                  f"总遮蔽={total_shield:.2f}s")
            for k, v in best['shielding'].items():
                print(f"  对{k}: {v}s")

    # Save results
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(output_dir, 'fy4_fy5_exploration.json'), 'w',
              encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"\n\n结果已保存到 ../outputs/fy4_fy5_exploration.json")


if __name__ == '__main__':
    main()
