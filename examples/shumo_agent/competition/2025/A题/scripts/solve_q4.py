"""
问题 4 求解器：FY1、FY2、FY3 各投放 1 枚干扰弹干扰 M1

3 架无人机从不同位置协同，可以放置烟幕于不同空间位置，
实现接力遮蔽，延长总有效遮蔽时间。
"""

import sys, os, json, math, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from solve_q2_fast import (
    direction_vector, generate_target_points,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, SMOKE_SINK, SMOKE_RADIUS, SMOKE_DURATION,
    DRONE_SPEED_MIN, DRONE_SPEED_MAX, G, TARGET_CENTER
)
from xlsx_writer import write_result2_xlsx


def compute_shielding_fast_multi(missile_start_pos, missile_dir, flight_time,
                                  bursts_info, target_points, dt=0.2):
    """快速多弹遮蔽计算"""
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = flight_time

    while t <= max_t:
        m_pos = missile_start_pos + missile_dir * MISSILE_SPEED * t
        shielded = False
        for bpos, btime in bursts_info:
            elapsed = t - btime
            if 0 <= elapsed <= SMOKE_DURATION:
                s_pos = bpos.copy()
                s_pos[2] -= SMOKE_SINK * elapsed
                for pt in target_points:
                    los = pt - m_pos
                    los_len = np.linalg.norm(los)
                    if los_len < 1e-10: continue
                    los_u = los / los_len
                    oc = s_pos - m_pos
                    proj = np.dot(oc, los_u)
                    if proj < 0 or proj > los_len: continue
                    perp = np.linalg.norm(oc - proj * los_u)
                    if perp <= SMOKE_RADIUS:
                        shielded = True
                        break
                if shielded: break
        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None
        t += dt

    if shield_start is not None:
        total += max_t - shield_start
    return total


def evaluate_q4(drone_configs, missile_pos, target_points):
    """
    评估 Q4 配置。

    drone_configs: [(drone_id, angle, speed, deploy_delay, burst_delay), ...]
      每个无人机单独的参数
    """
    bursts_info = []
    for drone_id, angle, speed, deploy, burst in drone_configs:
        dpos = DRONE_POSITIONS[drone_id]
        dvec = direction_vector(angle)
        drop_xy = dvec[:2] * speed * deploy
        drop_pos = np.array([dpos[0] + drop_xy[0], dpos[1] + drop_xy[1], dpos[2]])
        burst_pos = drop_pos.copy()
        burst_pos[2] -= 0.5 * G * burst ** 2
        if burst_pos[2] < 0:
            return 0.0, []
        bursts_info.append((burst_pos, float(deploy + burst)))

    m_dir = (DECOY_ORIGIN - missile_pos)
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    flight_time = m_dist / MISSILE_SPEED

    shielding = compute_shielding_fast_multi(
        missile_pos, m_dir, flight_time, bursts_info, target_points
    )
    return shielding, bursts_info


def solve_q4():
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(8)

    print("=" * 70)
    print("Q4 求解：FY1, FY2, FY3 各投放 1 枚干扰弹干扰 M1")
    print("=" * 70)

    # 各无人机初始位置
    # FY1: (17800, 0, 1800)  - 靠近 M1 初始位置
    # FY2: (12000, 1400, 1400) - 中段，偏离 x 轴
    # FY3: (6000, -3000, 700)   - 近端，更低更偏

    print("\n无人机初始位置:")
    for name in ['FY1', 'FY2', 'FY3']:
        p = DRONE_POSITIONS[name]
        print(f"  {name}: ({p[0]}, {p[1]}, {p[2]})")

    # 策略: 每个无人机独立优化角度、速度、投放和起爆时序
    # 但总遮蔽是所有烟幕的联合效果

    # 对每架无人机，搜索最优参数
    # FY1: Q2 最优 (174°, 130, 0.5, 2.0)
    # FY2: 探索 (更偏 y 方向，以覆盖不同 LOS 位置)
    # FY3: 探索 (更靠近目标，可覆盖末段)

    best = {'shielding': -1.0}

    # 阶段 1: FY1 固定为 Q2 最优，优化 FY2 和 FY3
    fy1_default = ('FY1', 174.0, 130.0, 0.5, 2.0)

    # FY2 参数搜索
    fy2_angles = [0, 45, 90, 135, 180, 225, 270, 315, 350]
    fy2_speeds = [70, 100, 130, 140]
    fy2_deploys = [0.5, 1.0, 2.0, 3.0, 5.0]
    fy2_bursts = [2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 13.0]

    # FY3 参数搜索
    fy3_angles = [0, 45, 90, 135, 180, 225, 270, 315, 350]
    fy3_speeds = [70, 100, 130, 140]
    fy3_deploys = [0.5, 1.0, 2.0, 3.0, 5.0]
    fy3_bursts = [2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 13.0]

    # 先单独优化每架无人机（不考虑协同）
    print("\n阶段 1a: 单独优化 FY2...")
    best_fy2 = {'shielding': -1.0}
    for a in fy2_angles:
        for s in fy2_speeds:
            for d in fy2_deploys:
                for b in fy2_bursts:
                    shield, _ = evaluate_q4(
                        [('FY2', a, s, d, b)], missile_pos, target_points
                    )
                    if shield > best_fy2['shielding']:
                        best_fy2 = {'angle': a, 'speed': s, 'deploy': d, 'burst': b, 'shielding': shield}

    print(f"  FY2 最优: 角度={best_fy2['angle']}° 速度={best_fy2['speed']} "
          f"投放={best_fy2['deploy']}s 起爆={best_fy2['burst']}s => {best_fy2['shielding']:.3f}s")

    print("\n阶段 1b: 单独优化 FY3...")
    best_fy3 = {'shielding': -1.0}
    for a in fy3_angles:
        for s in fy3_speeds:
            for d in fy3_deploys:
                for b in fy3_bursts:
                    shield, _ = evaluate_q4(
                        [('FY3', a, s, d, b)], missile_pos, target_points
                    )
                    if shield > best_fy3['shielding']:
                        best_fy3 = {'angle': a, 'speed': s, 'deploy': d, 'burst': b, 'shielding': shield}

    print(f"  FY3 最优: 角度={best_fy3['angle']}° 速度={best_fy3['speed']} "
          f"投放={best_fy3['deploy']}s 起爆={best_fy3['burst']}s => {best_fy3['shielding']:.3f}s")

    # 阶段 2: 协同搜索
    print("\n阶段 2: 协同搜索所有组合...")
    fy2_opts = [
        (best_fy2['angle'], best_fy2['speed'], best_fy2['deploy'], best_fy2['burst']),
        (180, 130, 0.5, 2.0),
        (180, 100, 1.0, 3.0),
    ]
    fy3_opts = [
        (best_fy3['angle'], best_fy3['speed'], best_fy3['deploy'], best_fy3['burst']),
        (180, 130, 0.5, 2.0),
        (180, 100, 1.0, 3.0),
    ]

    # 增加 FY1 变化
    fy1_angle_opts = [170, 174, 180]
    fy1_speed_opts = [120, 130, 140]

    valid_count = 0
    for a1 in fy1_angle_opts:
        for s1 in fy1_speed_opts:
            for a2, s2, d2, b2 in fy2_opts:
                for a3, s3, d3, b3 in fy3_opts:
                    configs = [
                        ('FY1', a1, s1, 0.5, 2.0),
                        ('FY2', a2, s2, d2, b2),
                        ('FY3', a3, s3, d3, b3),
                    ]
                    shield, bursts = evaluate_q4(configs, missile_pos, target_points)
                    if shield > 0:
                        valid_count += 1
                    if shield > best['shielding']:
                        best = {
                            'shielding': shield,
                            'configs': configs,
                        }
                        if shield > 0:
                            print(f"  [{valid_count}] FY1({a1}°,{s1}) FY2({a2}°,{s2},{d2},{b2}) "
                                  f"FY3({a3}°,{s3},{d3},{b3}) => {shield:.3f}s")

    # 阶段 3: 精细调整
    print(f"\n阶段 3: 精细调整...")
    bc = best.get('configs', [])
    if bc:
        for dt in [-0.2, 0, 0.2, 0.5]:
            for db in [-0.5, 0, 0.5, 1.0]:
                configs2 = [
                    (bc[0][0], bc[0][1], bc[0][2], bc[0][3], bc[0][4]),
                    (bc[1][0], bc[1][1], bc[1][2], max(1.0, bc[1][3] + dt), max(1.0, bc[1][4] + db)),
                    (bc[2][0], bc[2][1], bc[2][2], max(1.0, bc[2][3] + dt), max(1.0, bc[2][4] + db)),
                ]
                shield, bursts = evaluate_q4(configs2, missile_pos, target_points)
                if shield > best['shielding']:
                    best['shielding'] = shield
                    best['configs'] = configs2

    # 高精度评估
    print(f"\n阶段 4: 高精度评估...")
    target_fine = generate_target_points(12)
    final_shield, bursts = evaluate_q4(
        best['configs'], missile_pos, target_fine
    )
    best['shielding'] = round(float(final_shield), 3)

    # 输出
    print(f"\n{'='*70}")
    print("Q4 最优解")
    print(f"{'='*70}")
    print(f"  总有效遮蔽: {best['shielding']:.2f}s")
    result_rows = []
    for i, (did, a, s, d, b) in enumerate(best['configs']):
        dpos = DRONE_POSITIONS[did]
        dvec = direction_vector(a)
        drop_xy = dvec[:2] * s * d
        drop_p = [dpos[0] + drop_xy[0], dpos[1] + drop_xy[1], dpos[2]]
        burst_p = [drop_p[0], drop_p[1], drop_p[2] - 0.5 * G * b**2]
        result_rows.append([
            did, round(a, 2), round(s, 2),
            round(drop_p[0], 2), round(drop_p[1], 2), round(drop_p[2], 2),
            round(burst_p[0], 2), round(burst_p[1], 2), round(burst_p[2], 2),
            round(best['shielding'], 2)
        ])
        print(f"\n  {did}:")
        print(f"    方向角: {a:.1f}°, 速度: {s:.1f} m/s, 投放延时: {d:.2f}s, 起爆延时: {b:.2f}s")
        print(f"    投放点: ({drop_p[0]:.1f}, {drop_p[1]:.1f}, {drop_p[2]:.1f})")
        print(f"    起爆点: ({burst_p[0]:.1f}, {burst_p[1]:.1f}, {burst_p[2]:.1f})")

    return best, result_rows


def main():
    best, result_rows = solve_q4()

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    q4_results = {
        'problem': 4,
        'target': 'M1',
        'drones': [
            {
                'id': c[0],
                'flight_angle_deg': round(c[1], 2),
                'flight_speed_m_s': round(c[2], 2),
                'deploy_delay_s': round(c[3], 2),
                'burst_delay_s': round(c[4], 2),
                'drop_pos': [round(x, 2) for x in result_rows[i][3:6]],
                'burst_pos': [round(x, 2) for x in result_rows[i][6:9]],
            }
            for i, c in enumerate(best['configs'])
        ],
        'total_shielding_time_s': best['shielding'],
    }

    json_path = os.path.join(output_dir, 'q4_results.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(q4_results, f, ensure_ascii=False, indent=2)
    print(f"\nJSON: {json_path}")

    xlsx_path = os.path.join(output_dir, 'result2.xlsx')
    write_result2_xlsx(xlsx_path, result_rows)
    print(f"xlsx: {xlsx_path}")


if __name__ == '__main__':
    main()
