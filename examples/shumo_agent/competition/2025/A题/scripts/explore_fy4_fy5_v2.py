"""
FY4/FY5 确认性搜索 (使用标准evaluate函数)
尝试更广泛的参数组合，包括变速度、变高度匹配
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from solve_q2_fast import (evaluate, generate_target_points, DRONE_POSITIONS,
                            MISSILE_POSITIONS, direction_vector)


def search_fy4_fy5_standard():
    """使用标准evaluate函数搜索FY4/FY5对所有3枚导弹的遮蔽效果"""
    target_points = generate_target_points(8)
    results = {}

    for drone_id in ['FY4', 'FY5']:
        drone_pos = DRONE_POSITIONS[drone_id]
        print(f"\n{'=' * 60}")
        print(f"{drone_id} (位置: {drone_pos}) - 标准evaluate搜索")
        print(f"{'=' * 60}")

        drone_results = []

        # Strategy 1: Long pre-flight + deploy from new position
        # Try angles that bring the drone toward the LOS
        for angle in np.arange(0, 360, 30):
            for fly_time in [5, 10, 15, 20, 25]:
                # New position after pre-flight
                direction = direction_vector(angle)
                flight_offset = direction * 130 * fly_time
                adj_pos = drone_pos.copy()
                adj_pos[:2] += flight_offset[:2]

                for missile_id in ['M1', 'M2', 'M3']:
                    missile_pos = MISSILE_POSITIONS[missile_id]

                    for deploy in [0.5, 1.0]:
                        for burst in np.arange(1.0, 6.0, 1.0):
                            shield, drop_p, burst_p = evaluate(
                                angle, 130, deploy, burst,
                                adj_pos, missile_pos, target_points, dt=0.2
                            )

                            if shield > 0:
                                total_time = fly_time + deploy + burst
                                drone_results.append({
                                    'drone': drone_id,
                                    'missile': missile_id,
                                    'angle': float(angle),
                                    'fly_time_s': float(fly_time),
                                    'deploy_s': float(deploy),
                                    'burst_s': float(burst),
                                    'total_time_s': round(total_time, 1),
                                    'shielding_s': round(shield, 3),
                                    'burst_pos': [round(float(x), 1) for x in burst_p],
                                })
                                print(f"  {drone_id}->{missile_id}: 角度={angle:3.0f}° "
                                      f"飞行={fly_time:2d}s 投放={deploy:.1f}s "
                                      f"起爆={burst:.1f}s => {shield:.3f}s "
                                      f"起爆点=({burst_p[0]:.0f},{burst_p[1]:.0f},{burst_p[2]:.0f})")

        # Strategy 2: Try shorter fly times with different speeds
        for speed in [70, 100, 130, 140]:
            for angle in np.arange(0, 360, 45):
                for fly_time in [0, 3, 8]:
                    direction = direction_vector(angle)
                    flight_offset = direction * speed * fly_time
                    adj_pos = drone_pos.copy()
                    adj_pos[:2] += flight_offset[:2]

                    for missile_id in ['M1', 'M2', 'M3']:
                        missile_pos = MISSILE_POSITIONS[missile_id]
                        for burst in np.arange(1.0, 6.0, 1.0):
                            shield, _, _ = evaluate(
                                angle, speed, 0.5, burst,
                                adj_pos, missile_pos, target_points, dt=0.2
                            )
                            if shield > 0:
                                drone_results.append({
                                    'drone': drone_id,
                                    'missile': missile_id,
                                    'angle': float(angle),
                                    'fly_time_s': float(fly_time),
                                    'speed': float(speed),
                                    'deploy_s': 0.5,
                                    'burst_s': float(burst),
                                    'shielding_s': round(shield, 3),
                                })
                                print(f"  {drone_id}->{missile_id}: 角度={angle:3.0f}° "
                                      f"飞行={fly_time}s @ {speed}m/s "
                                      f"起爆={burst:.0f}s => {shield:.3f}s")

        if drone_results:
            drone_results.sort(key=lambda x: x['shielding_s'], reverse=True)
            print(f"\n{drone_id} 最优:")
            for r in drone_results[:5]:
                print(f"  -> {r['missile']}: {r['shielding_s']:.3f}s "
                      f"(参数: 角度={r['angle']}° 飞行={r.get('fly_time_s',0)}s)")
        else:
            print(f"\n{drone_id}: 未找到任何有效方案")

        results[drone_id] = drone_results

    # Save
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(output_dir, 'fy4_fy5_standard_search.json'), 'w',
              encoding='utf-8') as f:
        json.dump({k: v for k, v in results.items()}, f, ensure_ascii=False, indent=2)

    print(f"\n\n结果已保存")


def geometric_analysis():
    """几何分析: 为什么FY4/FY5无法有效遮蔽"""
    print("\n" + "=" * 60)
    print("几何分析: FY4/FY5遮蔽不可行原因")
    print("=" * 60)

    # For each drone-missile pair, calculate:
    # 1. The LOS perpendicular distance at the drone's x-coordinate
    # 2. The z-altitude mismatch between smoke cloud and LOS

    G = 9.8

    for drone_id in ['FY4', 'FY5']:
        drone_pos = DRONE_POSITIONS[drone_id]
        print(f"\n--- {drone_id} 位置: ({drone_pos[0]:.0f}, {drone_pos[1]:.0f}, {drone_pos[2]:.0f}) ---")

        for missile_id in ['M1', 'M2', 'M3']:
            m_pos = MISSILE_POSITIONS[missile_id]

            # Missile direction to decoy
            m_dir = np.array([0.0, 0.0, 0.0]) - m_pos
            m_dist = np.linalg.norm(m_dir)
            m_dir = m_dir / m_dist

            # Time when missile reaches drone's x coordinate
            # m_pos[0] + m_dir[0] * 300 * t = drone_pos[0]
            if abs(m_dir[0]) > 1e-10:
                t_at_drone_x = (drone_pos[0] - m_pos[0]) / (m_dir[0] * 300)
            else:
                t_at_drone_x = float('inf')

            # LOS position at drone's x coordinate
            los_at_drone_x = m_pos + m_dir * 300 * t_at_drone_x
            # z of smoke (burst at z=drone_z - 0.5*9.8*burst^2, sinking at 3m/s)
            # Best case: burst_delay=2s, burst_z = drone_z - 19.6
            # At t_at_drone_x, smoke has been sinking for (t_at_drone_x - (fly_time+deploy+burst)) seconds

            # Perpendicular distance from drone to LOS line (in xy plane)
            # LOS direction projected
            dx = los_at_drone_x[0] - drone_pos[0]
            dy = los_at_drone_x[1] - drone_pos[1]
            xy_dist = math.sqrt(dx*dx + dy*dy)

            # z mismatch: LOS z at drone x vs smoke z at burst
            los_z = los_at_drone_x[2]

            print(f"  {missile_id}: 导弹从({m_pos[0]:.0f},{m_pos[1]:.0f},{m_pos[2]:.0f}) "
                  f"飞向假目标")
            print(f"    导弹到达无人机x坐标时间: {t_at_drone_x:.1f}s")
            print(f"    LOS在无人机x处位置: ({los_at_drone_x[0]:.0f}, {los_at_drone_x[1]:.0f}, {los_at_drone_x[2]:.0f})")
            print(f"    无人机-LOS xy距离: {xy_dist:.0f}m "
                  f"(有效半径: 10m)")
            print(f"    无人机z-LOSz: {drone_pos[2] - los_z:.0f}m "
                  f"(烟幕下沉速率: 3m/s)")
            print(f"    结论: {'不可行' if xy_dist > 50 else '可能可行'} "
                  f"{'(z偏差过大' if abs(drone_pos[2] - los_z) > 50 else ''}")


if __name__ == '__main__':
    geometric_analysis()
    search_fy4_fy5_standard()
