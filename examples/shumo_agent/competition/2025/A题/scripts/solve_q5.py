"""
问题 5 求解器：5 架无人机 × 至多 3 弹，干扰 M1/M2/M3

这是完整场景：3 枚导弹、5 架无人机，每机至多 3 弹。
目标：最大化对 3 个真目标的总有效遮蔽时间。

策略:
1. 为每枚导弹分配最近的无人机（根据初始位置）
2. 每架无人机对分配的导弹执行 Q3 式多弹策略
3. 优化分配和参数
"""

import sys, os, json, math, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from solve_q2_fast import (
    direction_vector, generate_target_points,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, SMOKE_SINK, SMOKE_RADIUS, SMOKE_DURATION,
    DRONE_SPEED_MIN, DRONE_SPEED_MAX, G, TARGET_CENTER
)
from xlsx_writer import write_result3_xlsx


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


def eval_missile_coverage(missile_id, drone_bombs, target_points):
    """
    评估对一枚导弹的遮蔽。
    drone_bombs: [(drone_id, angle, speed, deploy, burst), ...]
    """
    mpos = MISSILE_POSITIONS[missile_id]
    m_dir = (DECOY_ORIGIN - mpos)
    m_dist = np.linalg.norm(m_dir)
    m_dir_u = m_dir / m_dist
    flight_time = m_dist / MISSILE_SPEED

    bursts_info = []
    for did, angle, speed, deploy, burst in drone_bombs:
        dpos = DRONE_POSITIONS[did]
        dvec = direction_vector(angle)
        drop_xy = dvec[:2] * speed * deploy
        drop_pos = np.array([dpos[0] + drop_xy[0], dpos[1] + drop_xy[1], dpos[2]])
        bpos = drop_pos.copy()
        bpos[2] -= 0.5 * G * burst ** 2
        if bpos[2] < 0:
            continue
        bursts_info.append((bpos, float(deploy + burst)))

    if not bursts_info:
        return 0.0, []

    shielding = compute_shielding_fast_multi(
        mpos, m_dir_u, flight_time, bursts_info, target_points
    )
    return shielding, bursts_info


def solve_q5():
    target_points = generate_target_points(8)
    missiles = ['M1', 'M2', 'M3']
    drones = ['FY1', 'FY2', 'FY3', 'FY4', 'FY5']

    print("=" * 70)
    print("Q5 求解：5 机 × 至多 3 弹，干扰 M1/M2/M3")
    print("=" * 70)

    # 分析每架无人机距每枚导弹的距离
    print("\n无人机-导弹距离分析:")
    for did in drones:
        dp = DRONE_POSITIONS[did]
        for mid in missiles:
            mp = MISSILE_POSITIONS[mid]
            dist = np.linalg.norm(dp - mp)
            print(f"  {did}-{mid}: {dist:.0f}m")

    # 自然分配（基于最小距离）：
    # M1 ← FY1 (y相近)
    # M2 ← FY2, FY4 (y偏正)
    # M3 ← FY3, FY5 (y偏负)
    print("\n自然分配:")
    print("  M1 ← FY1 (y=0)")
    print("  M2 ← FY2 (y=1400), FY4 (y=2000)")
    print("  M3 ← FY3 (y=-3000), FY5 (y=-2000)")

    # 对每架无人机，使用 Q2 式优化找最优参数
    # 但只需要针对分配的导弹

    # 阶段 1: 对每(无人机, 导弹)对，找到最优单弹参数
    print("\n阶段 1: 单无人机-导弹优化...")
    best_params = {}  # (drone, missile) -> params

    for did in drones:
        for mid in missiles:
            targs = generate_target_points(8)
            best = {'shielding': -1.0}
            dpos = DRONE_POSITIONS[did]

            # 粗略搜索（扩展范围，包括长时部署和全角度）
            for angle in range(0, 360, 30):
                for speed in [70, 100, 130, 140]:
                    for deploy in [0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 9.0, 12.0, 15.0, 20.0]:
                        for burst in [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 13.0]:
                            shield, _ = eval_missile_coverage(
                                mid, [(did, angle, speed, deploy, burst)], targs
                            )
                            if shield > best['shielding']:
                                best = {
                                    'angle': angle, 'speed': speed,
                                    'deploy': deploy, 'burst': burst,
                                    'shielding': shield
                                }

            if best['shielding'] > 0.1:
                print(f"  {did}→{mid}: 角={best['angle']}° 速={best['speed']} "
                      f"投={best['deploy']:.1f}起={best['burst']:.1f} => {best['shielding']:.3f}s")
                best_params[(did, mid)] = best

    # 阶段 2: 分配策略
    # 基于初步结果，分配无人机到导弹
    print("\n阶段 2: 分配策略优化...")

    # 为每枚导弹选择最佳无人机组合
    # M1: FY1 (Q2给出4.85s)
    # M2: 需要探索 FY2/FY4
    # M3: 需要探索 FY3/FY5

    # 测试 M2 的分配
    print("\n  M2 分配测试:")
    m2_assignments = [
        [('FY2', 174, 130, 0.5, 2.0)],
        [('FY4', 174, 130, 0.5, 2.0)],
        [('FY2', 180, 130, 0.5, 2.0), ('FY4', 180, 130, 0.5, 2.0)],
    ]
    for cfg in m2_assignments:
        shield, _ = eval_missile_coverage('M2', cfg, target_points)
        print(f"    {[(c[0],c[1]) for c in cfg]}: {shield:.3f}s")

    print("\n  M3 分配测试:")
    m3_assignments = [
        [('FY3', 174, 130, 0.5, 2.0)],
        [('FY5', 174, 130, 0.5, 2.0)],
        [('FY3', 180, 130, 0.5, 2.0), ('FY5', 180, 130, 0.5, 2.0)],
    ]
    for cfg in m3_assignments:
        shield, _ = eval_missile_coverage('M3', cfg, target_points)
        print(f"    {[(c[0],c[1]) for c in cfg]}: {shield:.3f}s")

    # 为每枚导弹扩展搜索最佳参数
    print("\n阶段 3: 每导弹多弹扩展搜索...")

    # M1: FY1 多弹 (Q3 结果)
    print("\n  M1 多弹 (FY1)...")
    m1_best = 0
    m1_best_config = None
    for t1 in [0.5, 1.0]:
        for t2_extra in [1.0, 3.0]:
            t2 = t1 + t2_extra
            for t3_extra in [1.0, 3.0, 5.0]:
                t3 = t2 + t3_extra
                for d1 in [2.0, 3.0]:
                    for d2 in [2.0, 4.0, 6.0]:
                        for d3 in [2.0, 4.0, 6.0]:
                            shield, _ = eval_missile_coverage(
                                'M1',
                                [('FY1', 174, 130, t1, d1),
                                 ('FY1', 174, 130, t2, d2),
                                 ('FY1', 174, 130, t3, d3)],
                                target_points
                            )
                            if shield > m1_best:
                                m1_best = shield
                                m1_best_config = [
                                    ('FY1', 174, 130, t1, d1),
                                    ('FY1', 174, 130, t2, d2),
                                    ('FY1', 174, 130, t3, d3),
                                ]
    print(f"  M1 最优: {m1_best:.3f}s")

    # M2: FY2/FY4
    print(f"\n  M2 多弹 (FY2/FY4)...")
    m2_best = 0
    m2_best_config = None
    for a2 in [174, 180, 190]:
        for a4 in [174, 180, 190]:
            for s in [100, 130, 140]:
                for d in [0.5, 1.0, 2.0]:
                    for b in [2.0, 3.0, 5.0, 8.0]:
                        cfg = [('FY2', a2, s, d, b)]
                        if d < 2.0:
                            cfg.append(('FY4', a4, s, d + 1.0, b))
                        shield, _ = eval_missile_coverage('M2', cfg, target_points)
                        if shield > m2_best:
                            m2_best = shield
                            m2_best_config = cfg
    print(f"  M2 最优: {m2_best:.3f}s")

    # M3: FY3/FY5
    print(f"\n  M3 多弹 (FY3/FY5)...")
    m3_best = 0
    m3_best_config = None
    for a3 in [174, 180, 190, 200]:
        for a5 in [174, 180, 190]:
            for s in [100, 130, 140]:
                for d in [0.5, 1.0, 2.0]:
                    for b in [2.0, 3.0, 5.0, 8.0]:
                        cfg = [('FY3', a3, s, d, b)]
                        if d < 2.0:
                            cfg.append(('FY5', a5, s, d + 1.0, b))
                        shield, _ = eval_missile_coverage('M3', cfg, target_points)
                        if shield > m3_best:
                            m3_best = shield
                            m3_best_config = cfg
    print(f"  M3 最优: {m3_best:.3f}s")

    # 阶段 4: 高精度评估
    print(f"\n阶段 4: 高精度评估...")
    target_fine = generate_target_points(12)

    if m1_best_config:
        m1_shield, _ = eval_missile_coverage('M1', m1_best_config, target_fine)
        print(f"  M1 精确: {m1_shield:.3f}s")
    else:
        m1_shield = 0

    if m2_best_config:
        m2_shield, _ = eval_missile_coverage('M2', m2_best_config, target_fine)
        print(f"  M2 精确: {m2_shield:.3f}s")
    else:
        m2_shield = 0

    if m3_best_config:
        m3_shield, _ = eval_missile_coverage('M3', m3_best_config, target_fine)
        print(f"  M3 精确: {m3_shield:.3f}s")
    else:
        m3_shield = 0

    total_shielding = m1_shield + m2_shield + m3_shield

    # 构建输出
    all_configs = []
    if m1_best_config:
        all_configs.extend([(c[0], c[1], c[2], c[3], c[4], 'M1') for c in m1_best_config])
    if m2_best_config:
        all_configs.extend([(c[0], c[1], c[2], c[3], c[4], 'M2') for c in m2_best_config])
    if m3_best_config:
        all_configs.extend([(c[0], c[1], c[2], c[3], c[4], 'M3') for c in m3_best_config])

    # 去掉重复
    seen = set()
    unique_configs = []
    for c in all_configs:
        key = (c[0], c[5], round(c[3], 1))
        if key not in seen:
            seen.add(key)
            unique_configs.append(c)

    print(f"\n{'='*70}")
    print("Q5 结果")
    print(f"{'='*70}")
    print(f"  M1 遮蔽: {m1_shield:.2f}s")
    print(f"  M2 遮蔽: {m2_shield:.2f}s")
    print(f"  M3 遮蔽: {m3_shield:.2f}s")
    print(f"  总有效遮蔽: {total_shielding:.2f}s")

    # 注意：总遮蔽时间可能不是简单相加（不同导弹独立评估）
    print(f"  (注: 每枚导弹独立计算遮蔽，总时间为各导弹遮蔽之和)")

    # 生成 result3 行
    # 给每个无人机分配弹编号
    drone_bomb_counts = {}
    result_rows = []
    for c in unique_configs:
        did, angle, speed, deploy, burst, target_id = c
        drone_bomb_counts[did] = drone_bomb_counts.get(did, 0) + 1
        bn = drone_bomb_counts[did]

        dpos = DRONE_POSITIONS[did]
        dvec = direction_vector(angle)
        drop_xy = dvec[:2] * speed * deploy
        drop_p = [dpos[0] + drop_xy[0], dpos[1] + drop_xy[1], dpos[2]]
        burst_p = [drop_p[0], drop_p[1], drop_p[2] - 0.5 * G * burst**2]

        result_rows.append([
            did, round(angle, 2), round(speed, 2), bn,
            round(drop_p[0], 2), round(drop_p[1], 2), round(drop_p[2], 2),
            round(burst_p[0], 2), round(burst_p[1], 2), round(burst_p[2], 2),
            round(total_shielding, 2), target_id
        ])

    print(f"\n  投放方案共 {len(unique_configs)} 条记录")
    for row in result_rows:
        print(f"    {row[0]} 弹{row[3]} → {row[11]}: 投放于({row[4]},{row[5]},{row[6]}) "
              f"起爆于({row[7]},{row[8]},{row[9]})")

    return {
        'm1_shielding': round(m1_shield, 3),
        'm2_shielding': round(m2_shield, 3),
        'm3_shielding': round(m3_shield, 3),
        'total_shielding': round(total_shielding, 3),
        'configs': unique_configs,
        'result_rows': result_rows,
    }


def main():
    results = solve_q5()

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    q5_json = {k: v for k, v in results.items() if k != 'result_rows'}
    json_path = os.path.join(output_dir, 'q5_results.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(q5_json, f, ensure_ascii=False, indent=2, default=str)
    print(f"\nJSON: {json_path}")

    xlsx_path = os.path.join(output_dir, 'result3.xlsx')
    write_result3_xlsx(xlsx_path, results['result_rows'])
    print(f"xlsx: {xlsx_path}")


if __name__ == '__main__':
    main()
