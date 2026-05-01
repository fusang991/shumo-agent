"""
问题 3 求解器：FY1 投放 3 枚烟幕干扰弹干扰 M1
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from solve_q2_fast import (
    direction_vector, generate_target_points, fast_shielding_check,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, SMOKE_SINK, SMOKE_RADIUS, SMOKE_DURATION,
    SMOKE_DURATION, DRONE_SPEED_MIN, DRONE_SPEED_MAX, G,
    TARGET_CENTER, TARGET_HEIGHT, TARGET_RADIUS
)
from xlsx_writer import write_result1_xlsx


def compute_shielding_fast_multi(missile_start_pos, missile_dir, flight_time,
                                  bursts_info, target_points, dt=0.5):
    """
    快速计算多弹遮蔽总时长。
    bursts_info: [(burst_pos, burst_time), ...]
    """
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(flight_time, max(b[1] + SMOKE_DURATION for b in bursts_info) if bursts_info else 0)

    while t <= max_t and t <= flight_time:
        m_pos = missile_start_pos + missile_dir * MISSILE_SPEED * t

        shielded = False
        for burst_pos, burst_time in bursts_info:
            elapsed = t - burst_time
            if 0 <= elapsed <= SMOKE_DURATION:
                s_pos = burst_pos.copy()
                s_pos[2] -= SMOKE_SINK * elapsed
                for pt in target_points:
                    los_dir = pt - m_pos
                    los_len = np.linalg.norm(los_dir)
                    if los_len < 1e-10:
                        continue
                    los_dir = los_dir / los_len
                    oc = s_pos - m_pos
                    proj_len = np.dot(oc, los_dir)
                    if proj_len < 0 or proj_len > los_len:
                        continue
                    perp = np.linalg.norm(oc - proj_len * los_dir)
                    if perp <= SMOKE_RADIUS:
                        shielded = True
                        break
            if shielded:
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


def evaluate_q3(angle, speed, deploy_times, burst_delays, drone_pos, missile_pos, target_points):
    """评估 Q3 参数组合"""
    direction = direction_vector(angle)
    bursts_info = []

    for i in range(3):
        drop_xy = direction[:2] * speed * deploy_times[i]
        drop_pos = np.array([drone_pos[0] + drop_xy[0],
                              drone_pos[1] + drop_xy[1],
                              drone_pos[2]])
        burst_pos = drop_pos.copy()
        burst_pos[2] -= 0.5 * G * burst_delays[i] ** 2

        if burst_pos[2] < 0:
            return 0.0, []

        bursts_info.append((burst_pos, float(deploy_times[i] + burst_delays[i])))

    m_dir = (DECOY_ORIGIN - missile_pos)
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    flight_time = m_dist / MISSILE_SPEED

    shielding = compute_shielding_fast_multi(
        missile_pos, m_dir, flight_time, bursts_info, target_points
    )

    return shielding, bursts_info


def solve_q3():
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(8)

    print("=" * 70)
    print("Q3 求解：FY1 投放 3 枚干扰弹干扰 M1")
    print("=" * 70)

    # Q2 最优作基础
    base_angle = 174.0
    base_speed = 130.0

    # 搜索空间：部署时序 + 起爆延时
    # t1 (首弹投放): 0.5s (Q2最优)
    # t2: t1 + [1, 2, 3, 4]s (子弹时间间隔 ≥1s)
    # t3: t2 + [1, 2, 3, 4, 6]s
    # d1, d2, d3: [2, 3, 4, 5, 6, 8, 10, 13]s

    t1_opts = [0.5, 1.0, 1.5, 2.0]
    d_opts = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 13.0]
    t3_extras = [1.0, 2.0, 3.0, 4.0, 6.0, 8.0]

    best = {'shielding': -1.0}
    valid_count = 0
    total_configs = len(t1_opts) * len(d_opts)**3
    # 粗略估算
    print(f"搜索空间估算: {len(t1_opts)}×{len(d_opts)}³ = {len(t1_opts) * len(d_opts)**3} 基础组合")
    print(f"  再乘以 t2/t3 组合")

    # 策略: 先固定方向/速度，搜索部署时序和起爆延时
    count = 0
    for t1 in t1_opts:
        # t2: 至少 t1+1s
        for t2_extra in [1.0, 2.0, 3.0]:
            t2 = t1 + t2_extra
            for t3_extra in [1.0, 2.0, 3.0, 5.0]:
                t3 = t2 + t3_extra
                for d1 in d_opts:
                    for d2 in d_opts:
                        for d3 in d_opts:
                            shield, bursts = evaluate_q3(
                                base_angle, base_speed,
                                [t1, t2, t3], [d1, d2, d3],
                                drone_pos, missile_pos, target_points
                            )
                            count += 1
                            if shield > 0:
                                valid_count += 1
                            if shield > best['shielding']:
                                best = {
                                    'shielding': float(shield),
                                    'angle': base_angle,
                                    'speed': base_speed,
                                    'deploy_times': [t1, t2, t3],
                                    'burst_delays': [d1, d2, d3],
                                }
                                if best['shielding'] > 0:
                                    print(f"  [{count}] t=[{t1:.1f},{t2:.1f},{t3:.1f}] "
                                          f"d=[{d1:.1f},{d2:.1f},{d3:.1f}] "
                                          f"=> {shield:.3f}s")

    print(f"\n阶段1完成: 评估{count}组合, {valid_count}有效")
    print(f"阶段1最优: {best['shielding']:.3f}s")

    # 阶段2: 调整方向速度
    print(f"\n阶段2: 搜索方向/速度...")
    for angle in [170, 174, 178]:
        for speed in [120, 130, 140]:
            if angle == base_angle and speed == base_speed:
                continue
            shield, bursts = evaluate_q3(
                angle, speed,
                best['deploy_times'], best['burst_delays'],
                drone_pos, missile_pos, target_points
            )
            if shield > best['shielding']:
                best['shielding'] = float(shield)
                best['angle'] = float(angle)
                best['speed'] = float(speed)
                print(f"  角度={angle}° 速度={speed} => {shield:.3f}s")

    # 阶段3: 精细调整部署时序
    print(f"\n阶段3: 精细调整...")
    bt = best['deploy_times']
    for dt1 in [-0.2, 0, 0.2]:
        for dt2_offset in [-0.3, 0, 0.3]:
            for dt3_offset in [-0.5, 0, 0.5]:
                t1 = max(0.2, bt[0] + dt1)
                t2 = max(t1 + 0.5, bt[1] + dt2_offset)
                t3 = max(t2 + 0.5, bt[2] + dt3_offset)
                shield, bursts = evaluate_q3(
                    best['angle'], best['speed'],
                    [t1, t2, t3], best['burst_delays'],
                    drone_pos, missile_pos, target_points
                )
                if shield > best['shielding']:
                    best['shielding'] = float(shield)
                    best['deploy_times'] = [t1, t2, t3]
                    print(f"  t=[{t1:.2f},{t2:.2f},{t3:.2f}] => {shield:.3f}s")

    # 阶段4: 高精度评估
    print(f"\n阶段4: 高精度评估...")
    target_points_fine = generate_target_points(12)
    final_shield, bursts = evaluate_q3(
        best['angle'], best['speed'],
        best['deploy_times'], best['burst_delays'],
        drone_pos, missile_pos, target_points_fine
    )
    best['shielding'] = round(float(final_shield), 3)

    # 输出
    print(f"\n{'='*70}")
    print("Q3 最优解")
    print(f"{'='*70}")
    print(f"  飞行方向: {best['angle']:.1f}°")
    print(f"  飞行速度: {best['speed']:.1f} m/s")
    print(f"  投放时序: {[round(t,2) for t in best['deploy_times']]} s")
    print(f"  起爆延时: {[round(d,2) for d in best['burst_delays']]} s")
    print(f"  总有效遮蔽: {best['shielding']:.2f}s")

    # 生成输出行
    direction = direction_vector(best['angle'])
    result_rows = []
    for i in range(3):
        t = best['deploy_times'][i]
        d = best['burst_delays'][i]
        drop_xy = direction[:2] * best['speed'] * t
        drop_p = [drone_pos[0] + drop_xy[0],
                   drone_pos[1] + drop_xy[1],
                   drone_pos[2]]
        burst_p = [drop_p[0], drop_p[1],
                    drop_p[2] - 0.5 * G * d**2]
        result_rows.append([
            round(best['angle'], 2), round(best['speed'], 2), i + 1,
            round(drop_p[0], 2), round(drop_p[1], 2), round(drop_p[2], 2),
            round(burst_p[0], 2), round(burst_p[1], 2), round(burst_p[2], 2),
            round(best['shielding'], 2)
        ])
        print(f"\n  弹 {i+1}:")
        print(f"    投放点: ({drop_p[0]:.1f}, {drop_p[1]:.1f}, {drop_p[2]:.1f})")
        print(f"    起爆点: ({burst_p[0]:.1f}, {burst_p[1]:.1f}, {burst_p[2]:.1f})")
        print(f"    起爆时刻: t={t+d:.2f}s")

    return best, result_rows


def main():
    best, result_rows = solve_q3()

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    q3_results = {
        'problem': 3,
        'drone': 'FY1',
        'target': 'M1',
        'flight_angle_deg': round(best['angle'], 2),
        'flight_speed_m_s': round(best['speed'], 2),
        'bombs': [
            {
                'number': i+1,
                'deploy_time_s': round(best['deploy_times'][i], 2),
                'burst_delay_s': round(best['burst_delays'][i], 2),
                'drop_pos': [round(x, 2) for x in result_rows[i][3:6]],
                'burst_pos': [round(x, 2) for x in result_rows[i][6:9]],
            }
            for i in range(3)
        ],
        'total_shielding_time_s': best['shielding'],
    }

    json_path = os.path.join(output_dir, 'q3_results.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(q3_results, f, ensure_ascii=False, indent=2)
    print(f"\nJSON: {json_path}")

    xlsx_path = os.path.join(output_dir, 'result1.xlsx')
    write_result1_xlsx(xlsx_path, result_rows)
    print(f"xlsx: {xlsx_path}")


if __name__ == '__main__':
    main()
