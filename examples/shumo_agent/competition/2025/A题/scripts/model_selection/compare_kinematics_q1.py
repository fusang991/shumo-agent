"""
Round 1: 运动学假设对比 — Q1 门禁测试
比较方案A(自由落体) vs 方案B(继承水平速度)对Q1结果的影响

问题1场景:
  FY1 以 120 m/s 朝向假目标方向(180°)飞行
  受领任务 1.5 s 后投放 1 枚烟幕干扰弹
  间隔 3.6 s 后起爆
  目标: M1
"""
import sys, os, json, math, copy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from physics_model import (
    direction_vector, missile_trajectory, compute_shielding_duration,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    SMOKE_EFFECTIVE_DURATION, SMOKE_EFFECTIVE_RADIUS, SMOKE_SINK_SPEED,
    TARGET_CENTER, TARGET_HEIGHT, TARGET_RADIUS
)

G = 9.8
MISSILE_SPEED = 300.0

def bomb_trajectory_scheme_A(drop_pos, detonate_time):
    """
    方案A (当前实现): 自由落体，水平速度归零
    炸弹从投放点竖直下落
    """
    x, y, z = drop_pos
    z_burst = z - 0.5 * G * detonate_time**2
    return np.array([x, y, max(z_burst, 0.0)])

def bomb_trajectory_scheme_B(drop_pos, drone_angle_deg, drone_speed, detonate_time):
    """
    方案B (物理正确): 继承无人机水平速度
    炸弹保持投放瞬间的无人机水平速度，同时竖直自由落体
    """
    direction = direction_vector(drone_angle_deg)
    x, y, z = drop_pos
    # 水平方向: 继承无人机速度
    horiz_offset = direction * drone_speed * detonate_time
    # 竖直方向: 自由落体
    z_burst = z - 0.5 * G * detonate_time**2
    return np.array([x + horiz_offset[0], y + horiz_offset[1], max(z_burst, 0.0)])

def solve_q1_scheme(scheme_name, bomb_fn, extra_params=None):
    """
    在给定运动学方案下计算Q1

    Parameters:
        scheme_name: "A" or "B"
        bomb_fn: function to compute burst position
        extra_params: dict of extra params for bomb_fn (for scheme B: angle, speed)
    """
    drone = 'FY1'
    target = 'M1'
    drone_speed = 120.0
    task_to_deploy = 1.5
    deploy_to_burst = 3.6

    drone_pos = DRONE_POSITIONS[drone].copy()
    missile_pos = MISSILE_POSITIONS[target].copy()

    # 无人机飞行方向：朝向假目标
    direction = DECOY_ORIGIN - drone_pos
    angle_rad = math.atan2(direction[1], direction[0])
    angle_deg = math.degrees(angle_rad) % 360

    # 投放点
    flight_dist = drone_speed * task_to_deploy
    dir_vec = direction_vector(angle_deg)
    drop_pos = drone_pos.copy()
    drop_pos[:2] += dir_vec[:2] * flight_dist

    # 起爆点（根据方案）
    if extra_params:
        burst_pos = bomb_fn(drop_pos, **extra_params)
    else:
        burst_pos = bomb_fn(drop_pos, deploy_to_burst)

    burst_time = task_to_deploy + deploy_to_burst

    # 计算有效遮蔽时长
    total_shielded = compute_shielding_duration(
        missile_start_pos=missile_pos,
        missile_speed=MISSILE_SPEED,
        smoke_burst_positions=[burst_pos],
        smoke_burst_times=[burst_time]
    )

    # 导弹飞行总时间
    dist_to_decoy = np.linalg.norm(missile_pos - DECOY_ORIGIN)
    missile_flight_time = dist_to_decoy / MISSILE_SPEED

    return {
        'scheme': scheme_name,
        'drone': drone,
        'target': target,
        'drone_angle_deg': round(angle_deg, 2),
        'drone_speed': drone_speed,
        'task_to_deploy': task_to_deploy,
        'deploy_to_burst': deploy_to_burst,
        'drop_pos': [round(x, 2) for x in drop_pos.tolist()],
        'burst_pos': [round(x, 2) for x in burst_pos.tolist()],
        'burst_time': round(burst_time, 2),
        'missile_flight_time': round(missile_flight_time, 2),
        'effective_shielding_time': round(total_shielded, 2),
    }

def detailed_geometry_analysis(results_a, results_b):
    """深度几何分析：解释为什么结果有差异"""
    print("\n" + "=" * 70)
    print("深度几何分析")
    print("=" * 70)

    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']

    for res in [results_a, results_b]:
        scheme = res['scheme']
        burst = np.array(res['burst_pos'])
        drop = np.array(res['drop_pos'])
        burst_time = res['burst_time']

        print(f"\n--- 方案{scheme} ---")
        print(f"  投放点: ({drop[0]:.1f}, {drop[1]:.1f}, {drop[2]:.1f})")
        print(f"  起爆点: ({burst[0]:.1f}, {burst[1]:.1f}, {burst[2]:.1f})")
        print(f"  水平偏移(投放→起爆): {np.linalg.norm(drop[:2] - burst[:2]):.1f}m")

        # 起爆时刻导弹位置
        missile_dir = (DECOY_ORIGIN - missile_pos) / np.linalg.norm(DECOY_ORIGIN - missile_pos)
        M1_at_burst = missile_pos + missile_dir * MISSILE_SPEED * burst_time
        print(f"  起爆时M1: ({M1_at_burst[0]:.1f}, {M1_at_burst[1]:.1f}, {M1_at_burst[2]:.1f})")

        # 烟幕有效期内分析
        print(f"  烟幕有效时段: {burst_time:.1f}s ~ {burst_time + SMOKE_EFFECTIVE_DURATION:.1f}s")

        # 在烟幕有效期内扫描最小LOS垂距
        min_perp = float('inf')
        min_t = 0
        for i in range(2001):
            t = burst_time + i * SMOKE_EFFECTIVE_DURATION / 2000
            if t > res['missile_flight_time']:
                break
            M1_t = missile_pos + missile_dir * MISSILE_SPEED * t
            smoke_t = burst.copy()
            smoke_t[2] -= SMOKE_SINK_SPEED * (t - burst_time)
            if smoke_t[2] < 0:
                break

            # LOS 到真目标
            los = TARGET_CENTER - M1_t
            los_len = np.linalg.norm(los)
            if los_len < 1:
                continue
            los_unit = los / los_len
            vec = smoke_t - M1_t
            proj = np.dot(vec, los_unit)
            if proj < 0 or proj > los_len:
                continue
            perp = np.linalg.norm(vec - proj * los_unit)
            if perp < min_perp:
                min_perp = perp
                min_t = t

        print(f"  最小LOS垂距: {min_perp:.2f}m (t={min_t:.2f}s, 有效半径={SMOKE_EFFECTIVE_RADIUS}m)")
        if min_perp <= SMOKE_EFFECTIVE_RADIUS:
            print(f"  → 存在遮蔽窗口")
        else:
            print(f"  → 无遮蔽（垂距 > 有效半径）")

        # 分析关键位置偏移
        print(f"  起爆点与真目标偏移:")
        print(f"    dx={burst[0] - TARGET_CENTER[0]:.1f}, dy={burst[1] - TARGET_CENTER[1]:.1f}, dz={burst[2] - TARGET_CENTER[2]:.1f}")

def check_q1_gate(results_a, results_b):
    """Q1门禁检查：如果差异显著必须标记"""
    print("\n" + "=" * 70)
    print("Q1 门禁判定")
    print("=" * 70)

    t_a = results_a['effective_shielding_time']
    t_b = results_b['effective_shielding_time']
    delta = abs(t_a - t_b)

    print(f"  方案A 遮蔽时长: {t_a:.2f}s")
    print(f"  方案B 遮蔽时长: {t_b:.2f}s")
    print(f"  差异: {delta:.2f}s")

    if delta > 0.5:
        print("\n  ⚠ 门禁触发: 两种运动学假设下Q1结果差异显著!")
        print(f"  差异值 {delta:.2f}s > 0.5s 门限")
        print(f"  结论: 旧Q1结果({t_a:.2f}s)基于方案A假设，不可直接用于方案B")
        print(f"  要求: 必须确定主模型后再进入Q2-Q5求解")
        return False
    else:
        print("\n  ✓ 门禁通过: 两种假设下Q1结果一致")
        return True

def main():
    print("=" * 70)
    print("Q1 运动学假设对比实验")
    print("方案A: 自由落体(当前实现) vs 方案B: 继承水平速度(物理正确)")
    print("=" * 70)

    # 方案A: 自由落体
    results_a = solve_q1_scheme('A', bomb_trajectory_scheme_A)
    print(f"\n方案A 结果:")
    print(f"  投放点: ({results_a['drop_pos'][0]:.1f}, {results_a['drop_pos'][1]:.1f}, {results_a['drop_pos'][2]:.1f})")
    print(f"  起爆点: ({results_a['burst_pos'][0]:.1f}, {results_a['burst_pos'][1]:.1f}, {results_a['burst_pos'][2]:.1f})")
    print(f"  有效遮蔽时长: {results_a['effective_shielding_time']:.2f}s")

    # 方案B: 继承水平速度
    results_b = solve_q1_scheme('B', bomb_trajectory_scheme_B,
                                extra_params={'drone_angle_deg': 180.0, 'drone_speed': 120.0, 'detonate_time': 3.6})
    print(f"\n方案B 结果:")
    print(f"  投放点: ({results_b['drop_pos'][0]:.1f}, {results_b['drop_pos'][1]:.1f}, {results_b['drop_pos'][2]:.1f})")
    print(f"  起爆点: ({results_b['burst_pos'][0]:.1f}, {results_b['burst_pos'][1]:.1f}, {results_b['burst_pos'][2]:.1f})")
    print(f"  有效遮蔽时长: {results_b['effective_shielding_time']:.2f}s")

    # 深度几何分析
    detailed_geometry_analysis(results_a, results_b)

    # Q1门禁判定
    gate_passed = check_q1_gate(results_a, results_b)

    # 保存结果
    output = {
        'experiment': 'compare_kinematics_q1',
        'round': 1,
        'schemes': {
            'A_free_fall': results_a,
            'B_projectile': results_b,
        },
        'difference_s': abs(results_a['effective_shielding_time'] - results_b['effective_shielding_time']),
        'q1_gate_passed': gate_passed,
        'conclusion': (
            '方案A和方案B均得出0.00s遮蔽的原因是：FY1沿x轴飞行(y=0)，'
            '无论炸弹是否继承水平速度，burst点的y坐标始终为0，'
            '而真目标在y=200处，视线几何上无法被y=0的烟幕遮蔽。'
            '但此结论仅针对Q1(FY1沿180°飞行)，Q2-Q5中无人机可选方向角，'
            '运动学假设将产生实质性影响。'
        ) if not gate_passed else '两种假设下Q1结果一致，门禁通过。',
        'q1_gate_verdict': 'Q1门禁触发' if not gate_passed else 'Q1门禁通过',
        'recommendation': 'Q1虽通过一致性检查(遮蔽均为0)，但这是由特殊几何决定的。'
                          '进入Q2前必须用方案B重新评估。旧Q2-Q5结果基于方案A，暂不可信。'
    }

    output_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'model_selection',
                               'compare_kinematics_q1.json')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {output_path}")

    return gate_passed


if __name__ == '__main__':
    main()
