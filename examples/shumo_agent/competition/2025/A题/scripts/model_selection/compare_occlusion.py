"""
Round 3: 遮蔽判据全场景对比
比较三种遮蔽判据在各类场景下的差异

判据方案:
  A: 任意采样点被遮蔽 (最保守)
  B: 关键点(底面/顶面中心)被遮蔽
  C: 多数点(≥50%)被遮蔽

测试场景:
  1. Q1 给定场景 (方案A和B)
  2. Q2 最优场景 (方案B)
  3. 边界条件: 烟幕在LOS边缘、部分覆盖目标
  4. 多烟幕叠加场景
"""
import sys, os, json, math, itertools
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# 使用独立评估引擎
from scripts.model_selection.verify_q1_independent import (
    compute_shielding, generate_target_points,
    FY1_POS, M1_POS, G, MISSILE_SPEED,
    SMOKE_SINK_SPEED, SMOKE_EFFECTIVE_RADIUS,
    SMOKE_EFFECTIVE_DURATION, TARGET_CENTER,
    TARGET_HEIGHT, TARGET_RADIUS, DECOY_ORIGIN,
    direction_vector, occlusion_any_point,
    burst_scheme_A, burst_scheme_B,
)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', '..',
                          'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ========== 三种遮蔽判据的独立实现 ==========

def occ_any_point(missile_pos, smoke_centers, smoke_times,
                   current_time, target_points):
    """判据A: 任意点被遮蔽 (同verify_q1_independent.occlusion_any_point)"""
    return occlusion_any_point(missile_pos, smoke_centers, smoke_times,
                                current_time, target_points)


def occ_key_points(missile_pos, smoke_centers, smoke_times,
                    current_time, target_points):
    """判据B: 关键点(底/顶面中心)被遮蔽"""
    key_pts = [
        TARGET_CENTER,
        TARGET_CENTER + np.array([0.0, 0.0, TARGET_HEIGHT]),
    ]
    for center, btime in zip(smoke_centers, smoke_times):
        elapsed = current_time - btime
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue
        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        all_covered = True
        for pt in key_pts:
            los = pt - missile_pos
            los_len = np.linalg.norm(los)
            if los_len < 1e-10:
                continue
            los_dir = los / los_len
            oc = smoke_pos - missile_pos
            proj = np.dot(oc, los_dir)
            if proj < 0 or proj > los_len:
                all_covered = False
                break
            perp = np.linalg.norm(oc - proj * los_dir)
            if perp > SMOKE_EFFECTIVE_RADIUS:
                all_covered = False
                break
        if all_covered:
            return True
    return False


def occ_majority(missile_pos, smoke_centers, smoke_times,
                  current_time, target_points):
    """判据C: 多数点(≥50%)被遮蔽"""
    n_pts = len(target_points)
    threshold = n_pts / 2.0
    n_shielded = 0

    for center, btime in zip(smoke_centers, smoke_times):
        elapsed = current_time - btime
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue
        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        for pt in target_points:
            los = pt - missile_pos
            los_len = np.linalg.norm(los)
            if los_len < 1e-10:
                n_shielded += 1
                continue
            los_dir = los / los_len
            oc = smoke_pos - missile_pos
            proj = np.dot(oc, los_dir)
            if proj < 0 or proj > los_len:
                continue
            perp = np.linalg.norm(oc - proj * los_dir)
            if perp <= SMOKE_EFFECTIVE_RADIUS:
                n_shielded += 1

        if n_shielded >= threshold:
            return True
    return False


OCC_FUNCS = {
    'A': ('任意采样点', occ_any_point),
    'B': ('关键点', occ_key_points),
    'C': ('多数点(≥50%)', occ_majority),
}


def compute_shielding_with_occlusion(angle, speed, deploy, burst,
                                      drone_pos, missile_pos,
                                      target_points, kinematic,
                                      occ_func, dt=0.05):
    """使用指定遮蔽判据计算遮蔽时长"""
    direction = direction_vector(angle)
    flight_dist = speed * deploy
    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * flight_dist

    if kinematic == 'A':
        burst_pos = burst_scheme_A(drop_pos, burst)
    elif kinematic == 'B':
        burst_pos = burst_scheme_B(drop_pos, angle, speed, burst)
    else:
        raise ValueError(f"Unknown kinematic: {kinematic}")

    if burst_pos[2] < 0:
        return 0.0, drop_pos, burst_pos

    burst_time = deploy + burst

    m_dir = DECOY_ORIGIN - missile_pos
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    missile_ftime = m_dist / MISSILE_SPEED

    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_ftime, burst_time + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_ftime:
            break
        m_pos = missile_pos + m_dir * MISSILE_SPEED * t
        shielded = occ_func(m_pos, [burst_pos], [burst_time], t, target_points)
        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None
        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total, drop_pos, burst_pos


# ========== 测试场景 ==========

def test_q1_scenario():
    """Q1 给定参数, 方案A和方案B"""
    print("\n--- 场景1: Q1 给定参数 ---")
    results = {}
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)

    for kin in ['A', 'B']:
        for occ_id, (occ_name, occ_fn) in OCC_FUNCS.items():
            shield, drop, burst = compute_shielding_with_occlusion(
                180.0, 120.0, 1.5, 3.6,
                drone_pos, missile_pos, target_points,
                kinematic=kin, occ_func=occ_fn, dt=0.05
            )
            results[f'kin={kin},occ={occ_id}'] = {
                'kinematic': kin,
                'occlusion': occ_id,
                'shielding_s': round(shield, 3),
                'burst_pos': [round(x, 1) for x in burst],
            }
            print(f"  kin={kin}, occ={occ_name}: {shield:.3f}s")

    return results


def test_q2_optimum():
    """Q2 最优参数 (方案B), 三种判据对比"""
    print("\n--- 场景2: Q2 最优参数(方案B) ---")
    results = {}
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)

    # 多组近优参数
    opt_params = [
        ('177.5/80/0.0/2.6', 177.5, 80.0, 0.0, 2.6),
        ('178/87/0.0/2.62', 178.0, 87.0, 0.0, 2.62),
        ('176.5/70/0.0/2.4', 176.5, 70.0, 0.0, 2.4),
        ('178/90/0.0/2.62', 178.0, 90.0, 0.0, 2.62),
    ]

    for label, a, s, d, b in opt_params:
        for occ_id, (occ_name, occ_fn) in OCC_FUNCS.items():
            shield, _, _ = compute_shielding_with_occlusion(
                a, s, d, b, drone_pos, missile_pos, target_points,
                kinematic='B', occ_func=occ_fn, dt=0.05
            )
            key = f'{label}/occ={occ_id}'
            results[key] = {
                'params': label,
                'occlusion': occ_id,
                'shielding_s': round(shield, 3),
            }
        print(f"  params={label}: ", end='')
        for occ_id in OCC_FUNCS:
            print(f"occ{occ_id}={results[f'{label}/occ={occ_id}']['shielding_s']:.3f}s", end=' ')
        print()

    return results


def test_edge_cases():
    """
    场景3: 边界条件测试
    在垂直于LOS的方向上移动烟幕位置，观察三种判据的反应
    """
    print("\n--- 场景3: 边界条件(烟幕偏移) ---")
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)

    # 在t=10s时刻
    t = 10.0
    m_dir = DECOY_ORIGIN - missile_pos
    m_dir = m_dir / np.linalg.norm(m_dir)
    m_pos = missile_pos + m_dir * MISSILE_SPEED * t

    # 在LOS上找一个参考点(离导弹约2/3距离)
    los = TARGET_CENTER - m_pos
    los_len = np.linalg.norm(los)
    los_unit = los / los_len
    ref_point = m_pos + los_unit * los_len * 0.7  # 70% LOS处

    # 在垂直于LOS的方向上扫描
    # 找一个垂直方向
    perp_dir = np.array([-los_unit[1], los_unit[0], 0.0])
    if np.linalg.norm(perp_dir) < 0.01:
        perp_dir = np.array([0.0, 0.0, 1.0])
    perp_dir = perp_dir / np.linalg.norm(perp_dir)

    results = []
    for offset_m in np.arange(-15, 16, 1):
        smoke_pos = ref_point + perp_dir * offset_m
        burst_time = 5.1  # 假设起爆在5.1s
        current_time = t if t >= burst_time else burst_time

        occ_results = {}
        for occ_id, (_, occ_fn) in OCC_FUNCS.items():
            shielded = occ_fn(m_pos, [smoke_pos], [burst_time],
                               current_time, target_points)
            occ_results[occ_id] = shielded

        results.append({
            'offset_m': offset_m,
            'occ_A': occ_results['A'],
            'occ_B': occ_results['B'],
            'occ_C': occ_results['C'],
        })

        if offset_m % 5 == 0:
            print(f"  offset={offset_m:+3d}m: A={occ_results['A']} B={occ_results['B']} C={occ_results['C']}")

    return results


def test_multi_smoke():
    """
    场景4: 多烟幕叠加 — 多个弱遮蔽烟幕共同作用能否达到判据差异
    """
    print("\n--- 场景4: 多烟幕叠加 ---")
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)
    t = 10.0
    m_dir = DECOY_ORIGIN - missile_pos
    m_dir = m_dir / np.linalg.norm(m_dir)
    m_pos = missile_pos + m_dir * MISSILE_SPEED * t

    los = TARGET_CENTER - m_pos
    los_len = np.linalg.norm(los)
    los_unit = los / los_len
    ref_point = m_pos + los_unit * los_len * 0.7

    perp = np.array([-los_unit[1], los_unit[0], 0.0])
    if np.linalg.norm(perp) < 0.01:
        perp = np.array([0.0, 0.0, 1.0])
    perp = perp / np.linalg.norm(perp)

    results = []
    burst_time = 5.1

    # 场景4a: 两个烟幕各覆盖一部分点
    # 烟幕1在offset=+12m, 烟幕2在offset=-12m
    for offset1, offset2 in [(12, -12), (10, -10), (8, -8), (6, -6)]:
        smoke1 = ref_point + perp * offset1
        smoke2 = ref_point + perp * offset2

        occ_res = {}
        for occ_id, (_, occ_fn) in OCC_FUNCS.items():
            shielded = occ_fn(m_pos, [smoke1, smoke2], [burst_time, burst_time],
                               t, target_points)
            occ_res[occ_id] = shielded

        print(f"  offset=({offset1:+d},{offset2:+d})m: A={occ_res['A']} B={occ_res['B']} C={occ_res['C']}")
        results.append({
            'offsets': (offset1, offset2),
            'occ_A': occ_res['A'],
            'occ_B': occ_res['B'],
            'occ_C': occ_res['C'],
        })

    # 场景4b: 烟幕在垂直方向(Z)偏移
    print("  --- z方向偏移 ---")
    for z_offset in [2, 5, 8, 10, 12, 15]:
        smoke_z = ref_point + np.array([0, 0, z_offset])
        occ_res = {}
        for occ_id, (_, occ_fn) in OCC_FUNCS.items():
            shielded = occ_fn(m_pos, [smoke_z], [burst_time],
                               t, target_points)
            occ_res[occ_id] = shielded
        print(f"  z_offset={z_offset:+d}m: A={occ_res['A']} B={occ_res['B']} C={occ_res['C']}")
        results.append({
            'z_offset': z_offset,
            'occ_A': occ_res['A'],
            'occ_B': occ_res['B'],
            'occ_C': occ_res['C'],
        })

    return results


def find_max_divergence():
    """
    场景5: 寻找三种判据的最大分歧点
    """
    print("\n--- 场景5: 最大分歧搜索 ---")
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)
    t = 10.0
    m_dir = DECOY_ORIGIN - missile_pos
    m_dir = m_dir / np.linalg.norm(m_dir)
    m_pos = missile_pos + m_dir * MISSILE_SPEED * t

    los = TARGET_CENTER - m_pos
    los_len = np.linalg.norm(los)
    los_unit = los / los_len

    # 在垂直于LOS的平面内搜索(y-z平面)
    # 构建两个正交的垂直方向
    v1 = np.array([-los_unit[1], los_unit[0], 0.0])
    if np.linalg.norm(v1) < 0.01:
        v1 = np.array([0.0, 0.0, 1.0])
    v1 = v1 / np.linalg.norm(v1)
    v2 = np.cross(los_unit, v1)
    v2 = v2 / np.linalg.norm(v2)

    ref_point = m_pos + los_unit * los_len * 0.7
    burst_time = 5.1

    max_div = {'div_score': 0, 'pos': None}
    divergences = []

    for dy in np.arange(-15, 16, 1):
        for dz in np.arange(-15, 16, 1):
            smoke_pos = ref_point + v1 * dy + v2 * dz
            occ_res = {}
            for occ_id, (_, occ_fn) in OCC_FUNCS.items():
                shielded = occ_fn(m_pos, [smoke_pos], [burst_time],
                                   t, target_points)
                occ_res[occ_id] = shielded

            # 分歧分数: A,B,C不同的对数
            div = int(sum([
                occ_res['A'] != occ_res['B'],
                occ_res['A'] != occ_res['C'],
                occ_res['B'] != occ_res['C'],
            ]))

            if div > 0:
                divergences.append({
                    'dy': int(dy), 'dz': int(dz),
                    'A': occ_res['A'], 'B': occ_res['B'], 'C': occ_res['C'],
                    'div_score': div,
                })
                if div > max_div['div_score']:
                    max_div = {'div_score': div, 'pos': (dy, dz)}

    n_div = len(divergences)
    n_total = 31 * 31
    print(f"  分歧点: {n_div}/{n_total} ({n_div/n_total*100:.1f}%)")
    print(f"  最大分歧: score={max_div['div_score']} at dy={max_div['pos'][0]}, dz={max_div['pos'][1]}")

    # 统计
    a_only = sum(1 for d in divergences if d['A'] and not d['B'] and not d['C'])
    b_only = sum(1 for d in divergences if not d['A'] and d['B'] and not d['C'])
    c_only = sum(1 for d in divergences if not d['A'] and not d['C'] and d['C'])
    print(f"  A仅(最保守): {a_only}, B仅: {b_only}, C仅: {c_only}")
    print(f"  A不一致数: {sum(1 for d in divergences if d['A'] != d['B'])} (A vs B)")
    print(f"  A不一致数: {sum(1 for d in divergences if d['A'] != d['C'])} (A vs C)")

    return {
        'n_divergent': int(n_div),
        'n_total': int(n_total),
        'divergence_pct': round(float(n_div) / float(n_total) * 100, 1),
        'max_div_score': int(max_div['div_score']),
        'max_div_position': max_div['pos'],
        'divergences': divergences,
    }


def main():
    print("=" * 70)
    print("Round 3: 遮蔽判据全场景对比")
    print("判据A: 任意采样点 | 判据B: 关键点 | 判据C: 多数点(≥50%)")
    print("=" * 70)

    all_results = {
        'experiment': 'compare_occlusion',
        'round': 3,
    }

    # 场景1: Q1
    all_results['q1_scenario'] = test_q1_scenario()

    # 场景2: Q2最优
    all_results['q2_optimum'] = test_q2_optimum()

    # 场景3: 边界偏移
    all_results['edge_cases'] = test_edge_cases()

    # 场景4: 多烟幕
    all_results['multi_smoke'] = test_multi_smoke()

    # 场景5: 最大分歧
    all_results['max_divergence'] = find_max_divergence()

    # 综合结论
    print("\n--- 综合结论 ---")

    # 从Q1和Q2场景计算最大差异
    q1_shields = {}
    for key, val in all_results['q1_scenario'].items():
        q1_shields[val['occlusion']] = q1_shields.get(val['occlusion'], []) + [val['shielding_s']]

    for occ_id, shields in q1_shields.items():
        if len(shields) >= 2:
            diff = abs(shields[0] - shields[1])
            print(f"  Q1: occ{occ_id} 方案AvsB差异 = {diff:.3f}s")

    # 判据间最大差异
    q2_vals = {}
    for key, val in all_results['q2_optimum'].items():
        occ = val['occlusion']
        q2_vals[occ] = q2_vals.get(occ, []) + [val['shielding_s']]

    for occ_id in ['A', 'B', 'C']:
        if occ_id in q2_vals:
            vals = q2_vals[occ_id]
            print(f"  Q2最优下 occ{occ_id}: {min(vals):.3f}s ~ {max(vals):.3f}s")

    # 分歧比例
    div = all_results['max_divergence']
    print(f"  判据分歧比例: {div['divergence_pct']}% 的烟幕位置")
    print(f"  结论: {'存在显著分歧' if div['divergence_pct'] > 5 else '三种判据在大部分场景一致'}")

    final_conclusion = (
        "三种判据在主要场景上差异微小"
        if div['divergence_pct'] < 5
        else "三种判据在部分边界场景存在分歧，需要关注"
    )
    all_results['conclusion'] = final_conclusion
    print(f"  结论: {final_conclusion}")

    # 保存
    out_path = os.path.join(OUTPUT_DIR, 'compare_occlusion.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n结果已保存: {out_path}")

    return all_results


if __name__ == '__main__':
    main()
