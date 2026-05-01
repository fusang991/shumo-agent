"""
Q3 增强求解器
尝试不同起爆延时组合 + 大间隔投放策略
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from solve_q2_fast import (evaluate, fast_shielding_check, compute_shielding_fast,
                            generate_target_points, DRONE_POSITIONS,
                            MISSILE_POSITIONS, direction_vector, MISSILE_SPEED,
                            SMOKE_RADIUS, SMOKE_DURATION, SMOKE_SINK, G,
                            DECOY_ORIGIN, DRONE_SPEED_MIN, DRONE_SPEED_MAX)


def multi_bomb_shielding(missile_start_pos, missile_dir, missile_flight_time,
                          burst_positions, burst_times, target_points, dt=0.1):
    """
    多枚烟幕弹联合遮蔽时长计算
    """
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_flight_time, max(burst_times) + SMOKE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break

        m_pos = missile_start_pos + missile_dir * MISSILE_SPEED * t

        shielded = False
        for i, (burst_pos, burst_time) in enumerate(zip(burst_positions, burst_times)):
            if fast_shielding_check(m_pos, burst_pos, target_points,
                                     burst_time, t, burst_time + SMOKE_DURATION):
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


def evaluate_3_bomb(angle_deg, speed, deploy_delays, burst_delays,
                     drone_pos, missile_pos, target_points, dt=0.1):
    """
    评估3枚烟幕弹的联合遮蔽效果
    """
    direction = direction_vector(angle_deg)

    burst_positions = []
    burst_times = []

    for d_idx, (deploy_delay, burst_delay) in enumerate(zip(deploy_delays, burst_delays)):
        flight_dist = speed * deploy_delay
        offset = direction * flight_dist

        drop_pos = drone_pos.copy()
        drop_pos[:2] += offset[:2]

        burst_pos = drop_pos.copy()
        burst_pos[2] -= 0.5 * G * burst_delay ** 2

        if burst_pos[2] < 0:
            # Invalid burst
            burst_positions.append(None)
            burst_times.append(None)
            continue

        burst_time = deploy_delay + burst_delay
        burst_positions.append(burst_pos)
        burst_times.append(burst_time)

    # Filter valid
    valid_idx = [i for i, p in enumerate(burst_positions) if p is not None]
    if not valid_idx:
        return 0.0, [], []

    valid_positions = [burst_positions[i] for i in valid_idx]
    valid_times = [burst_times[i] for i in valid_idx]

    # Missile direction
    m_dir = (DECOY_ORIGIN - missile_pos)
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist

    shielding = multi_bomb_shielding(
        missile_pos, m_dir, m_dist / MISSILE_SPEED,
        valid_positions, valid_times, target_points, dt
    )

    return shielding, valid_positions, valid_times


def search_q3_improved():
    """
    增强的Q3搜索策略:
    1. 使用不同的起爆延时组合
    2. 使用大间隔部署(间隔3-6s)
    3. 尝试不同的角度和速度组合
    """
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(16)

    print("=" * 60)
    print("Q3 增强求解: 多弹差异化起爆延时")
    print("=" * 60)

    # Strategy 1: Variable burst delays with fixed interval
    # Use the optimal Q2 parameters: angle=174, speed=130
    angle = 174.0
    speed = 130.0

    best = {'shielding': 0.0, 'deploys': None, 'bursts': None}

    # Different deployment intervals and burst delay combinations
    for interval in [1.0, 2.0, 3.0, 4.0, 5.0]:
        for burst_a in np.arange(1.5, 4.0, 0.5):
            for burst_b in np.arange(1.5, 4.0, 0.5):
                for burst_c in np.arange(1.5, 4.0, 0.5):
                    deploy_delays = [0.5, 0.5 + interval, 0.5 + 2 * interval]
                    burst_delays = [burst_a, burst_b, burst_c]

                    shield, positions, times = evaluate_3_bomb(
                        angle, speed, deploy_delays, burst_delays,
                        drone_pos, missile_pos, target_points
                    )

                    if shield > best['shielding']:
                        best = {
                            'shielding': shield,
                            'angle': angle,
                            'speed': speed,
                            'deploys': deploy_delays,
                            'bursts': burst_delays,
                            'interval': interval,
                            'positions': [(round(p[0], 1), round(p[1], 1), round(p[2], 1))
                                          for p in positions],
                            'times': [round(t, 2) for t in times],
                        }
                        print(f"  [新最优] 间隔={interval}s burst=({burst_a},{burst_b},{burst_c})s "
                              f"=> {shield:.3f}s")

    print(f"\n策略1最优: {best['shielding']:.3f}s")
    print(f"  投放: {best['deploys']}")
    print(f"  起爆: {best['bursts']}")
    print(f"  角度={best['angle']}° 速度={best['speed']}m/s")

    # Strategy 2: Different angles
    print("\n\n策略2: 尝试不同角度和大间隔")

    for angle_candidate in [170, 172, 174, 176, 178, 180]:
        for interval in [3.0, 5.0, 8.0]:
            for burst_combo in [
                (2.0, 2.5, 3.0),
                (1.5, 2.0, 2.5),
                (2.0, 3.0, 4.0),
                (1.0, 2.0, 3.0),
            ]:
                deploy_delays = [0.5, 0.5 + interval, 0.5 + 2 * interval]
                burst_delays = list(burst_combo)

                shield, positions, times = evaluate_3_bomb(
                    angle_candidate, speed, deploy_delays, burst_delays,
                    drone_pos, missile_pos, target_points
                )

                if shield > best['shielding']:
                    best = {
                        'shielding': shield,
                        'angle': angle_candidate,
                        'speed': speed,
                        'deploys': deploy_delays,
                        'bursts': burst_delays,
                        'interval': interval,
                        'positions': [(round(p[0], 1), round(p[1], 1), round(p[2], 1))
                                      for p in positions],
                        'times': [round(t, 2) for t in times],
                    }
                    print(f"  [新最优] 角度={angle_candidate}° 间隔={interval}s "
                          f"burst={burst_combo} => {shield:.3f}s")

    # Strategy 3: Try different speeds
    print("\n\n策略3: 尝试不同速度")
    for speed_candidate in [100, 110, 120, 130, 140]:
        for interval in [3.0, 5.0]:
            for burst_combo in [(2.0, 2.5, 3.0), (1.5, 2.5, 3.5)]:
                deploy_delays = [0.5, 0.5 + interval, 0.5 + 2 * interval]
                burst_delays = list(burst_combo)

                shield, positions, times = evaluate_3_bomb(
                    174, speed_candidate, deploy_delays, burst_delays,
                    drone_pos, missile_pos, target_points
                )

                if shield > best['shielding']:
                    best = {
                        'shielding': shield,
                        'angle': 174,
                        'speed': speed_candidate,
                        'deploys': deploy_delays,
                        'bursts': burst_delays,
                        'interval': interval,
                        'positions': [(round(p[0], 1), round(p[1], 1), round(p[2], 1))
                                      for p in positions],
                        'times': [round(t, 2) for t in times],
                    }
                    print(f"  [新最优] 角度=174° 速度={speed_candidate}m/s 间隔={interval}s "
                          f"burst={burst_combo} => {shield:.3f}s")

    print("\n" + "=" * 60)
    print(f"Q3增强搜索最优结果: {best['shielding']:.3f}s")
    if best['deploys']:
        for i in range(3):
            print(f"  弹{i+1}: 投放@{best['deploys'][i]:.1f}s + 起爆@{best['bursts'][i]:.1f}s "
                  f"= 总延时{best['deploys'][i] + best['bursts'][i]:.1f}s")
    print("=" * 60)

    return best


def analyze_relative_speed_constraint():
    """
    详细分析相对速度约束
    导弹300m/s vs 无人机最大140m/s
    推导: 无人机投放烟幕后，需要烟幕在导弹到达前形成
    """
    print("\n" + "=" * 60)
    print("相对速度约束分析")
    print("=" * 60)

    v_m = 300.0  # 导弹速度
    v_d = 130.0  # 无人机最优速度

    # 导弹初始位置
    m0 = np.array([20000.0, 0.0, 2000.0])
    # 无人机初始位置
    d0 = np.array([17800.0, 0.0, 1800.0])
    # 假目标
    decoy = np.array([0.0, 0.0, 0.0])

    # 导弹沿 x 轴负方向飞行
    # 烟幕弹在投放后经过 burst_delay 秒起爆
    # 关键: 烟幕起爆时，起爆点的 x 坐标必须大于导弹的 x 坐标

    for burst_delay in [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]:
        for deploy_delay in [0.5, 1.0, 2.0, 5.0]:
            # 无人机飞行方向 180° (沿 x 负方向)
            drone_x = d0[0] - v_d * deploy_delay
            # 起爆点 x 坐标 (同投放点 x)
            burst_x = drone_x
            # 起爆时刻
            t_burst = deploy_delay + burst_delay

            # 导弹在 t_burst 时刻的 x 坐标
            # 导弹从 (20000,0,2000) 飞向 (0,0,0), 沿直线
            m_dist = np.linalg.norm(m0)
            # 导弹方向单位向量
            m_dir = (decoy - m0) / m_dist
            # t_burst 时刻位置
            # m0_x + (decoy_x - m0_x) / m_dist * v_m * t_burst
            m_x = m0[0] + (decoy[0] - m0[0]) / m_dist * v_m * t_burst

            # 导弹经过起爆点 x 坐标的时刻
            if abs(m_dir[0]) > 1e-10:
                t_m_passes = (burst_x - m0[0]) / (m_dir[0] * v_m)
            else:
                t_m_passes = float('inf')

            delta = burst_x - m_x

            status = "OK" if delta > 0 else "导弹已过"

            if burst_delay in [1.0, 2.0, 5.0] and deploy_delay in [0.5, 2.0]:
                print(f"  投放={deploy_delay:.1f}s起爆={burst_delay:.1f}s: "
                      f"起爆x={burst_x:.0f} 导弹x_tb={m_x:.0f} "
                      f"Δx={delta:+.0f} [{status}] "
                      f"导弹经过起爆点时刻t={t_m_passes:.1f}s "
                      f"(起爆时刻t={t_burst:.1f}s)")


def main():
    # 相对速度约束分析
    analyze_relative_speed_constraint()

    # 多弹差异化搜索
    print("\n")
    best = search_q3_improved()

    # Save results
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    # Convert numpy types
    def convert(obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating,)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    with open(os.path.join(output_dir, 'q3_enhanced_results.json'), 'w',
              encoding='utf-8') as f:
        json.dump(best, f, ensure_ascii=False, indent=2, default=convert)

    print(f"\n结果已保存到 ../outputs/q3_enhanced_results.json")


if __name__ == '__main__':
    main()
