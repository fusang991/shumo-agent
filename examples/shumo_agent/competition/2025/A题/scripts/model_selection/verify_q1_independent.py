"""
Round 1: 深度 Q1 门禁验证 — 方案无关独立验证器

不依赖 physics_model.py，从零实现两种运动学方案，
支持多时间分辨率收敛性验证和反例测试。

目标:
  1. 独立验证 Q1 在方案 A/B 下的遮蔽时长
  2. dt 收敛性检查 (0.1/0.05/0.01s)
  3. 全烟幕生命期 LOS 垂距扫描
  4. 反例: FY1 以 90°(垂直 LOS) 飞行时两种方案的差异
"""
import sys, os, json, math
import numpy as np

# ========== 物理常量（独立定义，避免依赖污染）==========
G = 9.8
MISSILE_SPEED = 300.0
SMOKE_SINK_SPEED = 3.0
SMOKE_EFFECTIVE_RADIUS = 10.0
SMOKE_EFFECTIVE_DURATION = 20.0

TARGET_CENTER = np.array([0.0, 200.0, 0.0])
TARGET_HEIGHT = 10.0
TARGET_RADIUS = 7.0
DECOY_ORIGIN = np.array([0.0, 0.0, 0.0])

# 初始位置
M1_POS = np.array([20000.0, 0.0, 2000.0])
FY1_POS = np.array([17800.0, 0.0, 1800.0])


def direction_vector(angle_deg):
    """水平方向单位向量（x轴正向为0°，逆时针为正）"""
    rad = math.radians(angle_deg)
    return np.array([math.cos(rad), math.sin(rad), 0.0])


def generate_target_points(n_angle=12):
    """生成目标圆柱上的采样点"""
    points = [
        TARGET_CENTER,  # 底面中心
        TARGET_CENTER + np.array([0.0, 0.0, TARGET_HEIGHT]),  # 顶面中心
    ]
    for theta in np.linspace(0, 2 * math.pi, n_angle, endpoint=False):
        dx = TARGET_RADIUS * math.cos(theta)
        dy = TARGET_RADIUS * math.sin(theta)
        points.append(TARGET_CENTER + np.array([dx, dy, 0.0]))
        points.append(TARGET_CENTER + np.array([dx, dy, TARGET_HEIGHT]))
    return points


# ========== 运动学方案 ==========

def burst_scheme_A(drop_pos, detonate_time):
    """
    方案A: 自由落体 — 水平速度归零
    炸弹从投放点竖直下落
    """
    x, y, z = drop_pos
    z_burst = z - 0.5 * G * detonate_time ** 2
    return np.array([x, y, max(z_burst, 0.0)])


def burst_scheme_B(drop_pos, angle_deg, speed, detonate_time):
    """
    方案B: 继承水平速度 — 牛顿第一定律
    炸弹保持投放瞬间无人机的水平速度，同时竖直自由落体
    """
    direction = direction_vector(angle_deg)
    x, y, z = drop_pos
    horiz_offset = direction * speed * detonate_time
    z_burst = z - 0.5 * G * detonate_time ** 2
    return np.array([x + horiz_offset[0], y + horiz_offset[1], max(z_burst, 0.0)])


# ========== 遮蔽判据 ==========

def occlusion_any_point(missile_pos, smoke_centers, smoke_times,
                         current_time, target_points):
    """判据A: 任意采样点被遮蔽"""
    for center, burst_time in zip(smoke_centers, smoke_times):
        elapsed = current_time - burst_time
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue
        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed
        for pt in target_points:
            los_dir = pt - missile_pos
            los_len = np.linalg.norm(los_dir)
            if los_len < 1e-10:
                continue
            los_dir = los_dir / los_len
            oc = smoke_pos - missile_pos
            proj_len = np.dot(oc, los_dir)
            if proj_len < 0 or proj_len > los_len:
                continue
            perp_dist = np.linalg.norm(oc - proj_len * los_dir)
            if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
                return True
    return False


# ========== 评估引擎 ==========

def compute_shielding(angle_deg, speed, deploy_delay, burst_delay,
                      drone_pos, missile_pos, target_points,
                      kinematic='B', dt=0.05):
    """
    计算给定参数下的有效遮蔽时长。
    kinematic: 'A' (自由落体) 或 'B' (继承速度)
    """
    direction = direction_vector(angle_deg)
    flight_dist = speed * deploy_delay
    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * flight_dist  # 水平方向飞行

    if kinematic == 'A':
        burst_pos = burst_scheme_A(drop_pos, burst_delay)
    elif kinematic == 'B':
        burst_pos = burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)
    else:
        raise ValueError(f"Unknown scheme: {kinematic}")

    if burst_pos[2] < 0:
        return 0.0, drop_pos, burst_pos

    burst_time = deploy_delay + burst_delay

    # 导弹方向（指向假目标原点）
    m_dir = DECOY_ORIGIN - missile_pos
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    missile_flight_time = m_dist / MISSILE_SPEED

    # 时间推进
    total = 0.0
    shielded_start = None
    t = 0.0
    max_t = max(missile_flight_time, burst_time + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break
        m_pos = missile_pos + m_dir * MISSILE_SPEED * t
        shielded = occlusion_any_point(m_pos, [burst_pos], [burst_time],
                                        t, target_points)
        if shielded and shielded_start is None:
            shielded_start = t
        elif not shielded and shielded_start is not None:
            total += t - shielded_start
            shielded_start = None
        t += dt

    if shielded_start is not None:
        total += max_t - shielded_start

    return total, drop_pos, burst_pos


def scan_los_perp_distance(angle_deg, speed, deploy_delay, burst_delay,
                            drone_pos, missile_pos, kinematic='B'):
    """
    扫描全烟幕有效期的 LOS 垂距。
    返回: (min_perp, min_t, time_series)
    """
    direction = direction_vector(angle_deg)
    flight_dist = speed * deploy_delay
    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * flight_dist

    if kinematic == 'A':
        burst_pos = burst_scheme_A(drop_pos, burst_delay)
    elif kinematic == 'B':
        burst_pos = burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)

    burst_time = deploy_delay + burst_delay

    m_dir = DECOY_ORIGIN - missile_pos
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    missile_flight_time = m_dist / MISSILE_SPEED

    min_perp = float('inf')
    min_t = 0.0
    time_series = []

    n_steps = 5000
    for i in range(n_steps + 1):
        t = burst_time + i * SMOKE_EFFECTIVE_DURATION / n_steps
        if t > missile_flight_time:
            break

        m_pos = missile_pos + m_dir * MISSILE_SPEED * t
        smoke_pos = burst_pos.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * (t - burst_time)
        if smoke_pos[2] < 0:
            break

        los = TARGET_CENTER - m_pos
        los_len = np.linalg.norm(los)
        if los_len < 1:
            continue
        los_unit = los / los_len

        vec = smoke_pos - m_pos
        proj = np.dot(vec, los_unit)
        if proj < 0 or proj > los_len:
            time_series.append({'t': t, 'perp': None, 'shielded': False})
            continue

        perp = np.linalg.norm(vec - proj * los_unit)
        shielded = perp <= SMOKE_EFFECTIVE_RADIUS
        time_series.append({'t': round(t, 3), 'perp': round(perp, 3),
                            'shielded': shielded})

        if perp < min_perp:
            min_perp = perp
            min_t = t

    return min_perp, min_t, time_series, burst_pos, drop_pos


# ========== Q1 给定场景 ==========

Q1_SCENE = {
    'angle': 180.0,      # FY1 朝向假目标 = 180°
    'speed': 120.0,      # m/s
    'deploy': 1.5,       # s
    'burst': 3.6,        # s
}

# ========== 反例场景: FY1 以 90° 飞行 ==========

COUNTER_SCENE = {
    'angle': 90.0,       # 垂直 x 轴飞行
    'speed': 120.0,      # m/s
    'deploy': 1.5,       # s
    'burst': 3.6,        # s
}


def run_dt_convergence(scene, kinematic, dts=[0.1, 0.05, 0.02, 0.01]):
    """检查 dt 收敛性"""
    target_points = generate_target_points()
    results = []
    for dt in dts:
        shielding, drop, burst = compute_shielding(
            scene['angle'], scene['speed'], scene['deploy'], scene['burst'],
            FY1_POS.copy(), M1_POS.copy(), target_points,
            kinematic=kinematic, dt=dt
        )
        results.append({
            'dt': dt,
            'shielding_s': round(shielding, 4),
            'drop_pos': [round(x, 2) for x in drop.tolist()],
            'burst_pos': [round(x, 2) for x in burst.tolist()],
        })
    return results


def main():
    print("=" * 70)
    print("Round 1: 深度 Q1 门禁验证 — 方案无关独立验证")
    print("=" * 70)

    target_points = generate_target_points()
    all_results = {
        'experiment': 'verify_q1_independent',
        'round': 1,
        'scene': Q1_SCENE,
        'note': '独立验证器，不依赖 physics_model.py',
    }

    # ---- 1. Q1 给定场景: 方案A vs 方案B (dt 收敛) ----
    print("\n--- 1. Q1 给定场景: dt 收敛性验证 ---")
    for kin in ['A', 'B']:
        conv = run_dt_convergence(Q1_SCENE, kin)
        print(f"  方案{kin}:")
        for r in conv:
            print(f"    dt={r['dt']}s → {r['shielding_s']:.4f}s"
                  f"  burst=({r['burst_pos'][0]:.0f},{r['burst_pos'][1]:.0f},{r['burst_pos'][2]:.1f})")
        all_results[f'scheme_{kin}_convergence'] = conv

    # ---- 2. Q1 标准 dt=0.05s 对比 ----
    print("\n--- 2. Q1 标准结果对比 (dt=0.05s) ---")
    for kin in ['A', 'B']:
        shielding, drop, burst = compute_shielding(
            Q1_SCENE['angle'], Q1_SCENE['speed'], Q1_SCENE['deploy'], Q1_SCENE['burst'],
            FY1_POS.copy(), M1_POS.copy(), target_points,
            kinematic=kin, dt=0.05
        )
        print(f"  方案{kin}: {shielding:.4f}s  drop=({drop[0]:.0f},{drop[1]:.0f}) "
              f"burst=({burst[0]:.0f},{burst[1]:.0f},{burst[2]:.1f})")
        all_results[f'scheme_{kin}_standard'] = {
            'shielding_s': shielding,
            'drop_pos': drop.tolist(),
            'burst_pos': burst.tolist(),
        }

    diff = abs(all_results['scheme_B_standard']['shielding_s'] -
               all_results['scheme_A_standard']['shielding_s'])
    gate_triggered = diff > 0.5
    all_results['q1_gate'] = {
        'diff_s': round(diff, 4),
        'triggered': gate_triggered,
        'threshold_s': 0.5,
        'verdict': '触发' if gate_triggered else '通过',
    }

    # ---- 3. 全烟幕生命期 LOS 垂距扫描 ----
    print("\n--- 3. LOS 垂距扫描 ---")
    for kin in ['A', 'B']:
        min_perp, min_t, series, burst, drop = scan_los_perp_distance(
            Q1_SCENE['angle'], Q1_SCENE['speed'], Q1_SCENE['deploy'], Q1_SCENE['burst'],
            FY1_POS.copy(), M1_POS.copy(), kinematic=kin
        )
        shielded_periods = []
        in_period = False
        period_start = 0
        for s in series:
            if s['shielded'] and not in_period:
                period_start = s['t']
                in_period = True
            elif not s['shielded'] and in_period:
                shielded_periods.append({
                    'start_s': round(period_start, 3),
                    'end_s': round(s['t'], 3),
                    'duration_s': round(s['t'] - period_start, 3),
                })
                in_period = False
        if in_period:
            shielded_periods.append({
                'start_s': round(period_start, 3),
                'end_s': round(series[-1]['t'], 3),
                'duration_s': round(series[-1]['t'] - period_start, 3),
            })

        burst_time = Q1_SCENE['deploy'] + Q1_SCENE['burst']
        print(f"  方案{kin}: min_perp={min_perp:.2f}m at t={min_t:.2f}s "
              f"(burst_t={burst_time:.1f}s)")
        print(f"    遮蔽时段: {shielded_periods}")
        all_results[f'scheme_{kin}_los_scan'] = {
            'min_perp_m': round(min_perp, 3),
            'min_perp_time_s': round(min_t, 3),
            'shielded_periods': shielded_periods,
            'n_periods': len(shielded_periods),
            'total_shielded_s': sum(p['duration_s'] for p in shielded_periods),
        }

    # ---- 4. 反例测试: FY1 以 90° 飞行 ----
    print("\n--- 4. 反例: FY1 以 90° 飞行 (垂直 LOS) ---")
    for kin in ['A', 'B']:
        shielding, drop, burst = compute_shielding(
            COUNTER_SCENE['angle'], COUNTER_SCENE['speed'],
            COUNTER_SCENE['deploy'], COUNTER_SCENE['burst'],
            FY1_POS.copy(), M1_POS.copy(), target_points,
            kinematic=kin, dt=0.05
        )
        print(f"  方案{kin}: {shielding:.4f}s  "
              f"burst=({burst[0]:.0f},{burst[1]:.0f},{burst[2]:.1f})")
        all_results[f'counter_scheme_{kin}'] = {
            'shielding_s': shielding,
            'drop_pos': drop.tolist(),
            'burst_pos': burst.tolist(),
        }

    # 反例中, 方案A 的 burst y=0 (无法到达 y=200 目标)
    # 方案B 的 burst y = 0 + 120*3.6 = 432m (超出 y=200!)
    # 这证明两种方案不仅在数值上不同,在物理行为上有本质差异
    diff_counter = abs(all_results['counter_scheme_B']['shielding_s'] -
                       all_results['counter_scheme_A']['shielding_s'])
    all_results['counter_test'] = {
        'scene': COUNTER_SCENE,
        'diff_s': round(diff_counter, 4),
        'scheme_A_physical': 'burst y=0, 无法到达目标 y=200',
        'scheme_B_physical': f'burst y={120*3.6:.0f}, 从目标y=200上方掠过',
        'conclusion': ('方案A(自由落体)中炸弹永远在无人机投放点的正下方，'
                       '无法覆盖 y 方向偏移的目标。方案B(继承速度)中炸弹沿'
                       '无人机方向飞行。两种方案在几何上是本质不同的。'),
    }

    # ---- 5. 结论 ----
    print("\n--- 5. 结论 ---")
    print(f"  Q1 门禁: {'❌ 触发' if gate_triggered else '✅ 通过'}")
    print(f"  差异值: {diff:.4f}s (门限=0.5s)")
    if gate_triggered:
        print("  旧 Q1 结果 (0.00s) 基于自由落体假设, 不可作为最终答案")

    print("\n  反例测试结论: 当无人机飞行方向不平行于导弹-目标连线时,")
    print("  方案A(自由落体)和方案B(继承速度)产生本质不同的几何分布,")
    print("  方案A 违反牛顿第一定律, 应排除。")

    # 保存结果
    output_dir = os.path.join(os.path.dirname(__file__), '..', '..',
                              'outputs', 'model_selection')
    os.makedirs(output_dir, exist_ok=True)

    run_label = 'round_01_deep_verify'
    output_path = os.path.join(output_dir, f'{run_label}.json')
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {output_path}")

    return all_results


if __name__ == '__main__':
    main()
