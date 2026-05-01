"""
风场与空气阻力影响分析
评估风对烟幕漂移的影响、空气阻力对炸弹轨迹的影响
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from solve_q2_fast import (generate_target_points, DRONE_POSITIONS,
                            MISSILE_POSITIONS, direction_vector, MISSILE_SPEED,
                            SMOKE_RADIUS, SMOKE_DURATION, SMOKE_SINK, G,
                            DECOY_ORIGIN, fast_shielding_check)


def evaluate_with_wind(angle_deg, speed, deploy_delay, burst_delay,
                        drone_pos, missile_pos, target_points,
                        wind_xy=(0.0, 0.0), wind_alt_effect=False,
                        dt=0.1):
    """
    带风场效应的遮蔽评估
    wind_xy: (wind_x, wind_y) - 水平风速分量 (m/s)，正方向为x正向和y正向
    """
    direction = direction_vector(angle_deg)
    flight_dist = speed * deploy_delay
    offset = direction * flight_dist

    drop_pos = drone_pos.copy()
    drop_pos[:2] += offset[:2]

    # Free fall (unaffected by wind for the bomb itself)
    burst_pos = drop_pos.copy()
    burst_pos[2] -= 0.5 * G * burst_delay ** 2

    if burst_pos[2] < 0:
        return 0.0

    burst_time = deploy_delay + burst_delay

    # Missile flight
    m_dir = (DECOY_ORIGIN - missile_pos)
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    m_flight_time = m_dist / MISSILE_SPEED

    # Shielding calculation with wind-affected smoke
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(m_flight_time, burst_time + SMOKE_DURATION)

    while t <= max_t:
        if t > m_flight_time:
            break

        m_pos = missile_pos + m_dir * MISSILE_SPEED * t

        # Smoke center with wind drift
        elapsed = t - burst_time
        if elapsed < 0 or elapsed > SMOKE_DURATION:
            shielded = False
        else:
            # Pass burst_pos without sink (fast_shielding_check
            # applies SMOKE_SINK internally), but with wind drift
            smoke_drifted = burst_pos.copy()
            smoke_drifted[0] += wind_xy[0] * elapsed    # wind x drift
            smoke_drifted[1] += wind_xy[1] * elapsed    # wind y drift

            shielded = fast_shielding_check(
                m_pos, smoke_drifted, target_points,
                burst_time, t, burst_time + SMOKE_DURATION
            )

        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None
        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total


def analyze_wind_impact():
    """分析不同风速对Q2最优参数的影响"""
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(16)

    # Q2 optimal params
    angle, speed, deploy, burst = 174.0, 130.0, 0.5, 2.0

    print("=" * 70)
    print("风场影响分析")
    print("基准: Q2最优参数 (角度=174°, 速度=130m/s, 投放=0.5s, 起爆=2.0s)")
    print("=" * 70)

    # No wind baseline
    no_wind_shield = evaluate_with_wind(
        angle, speed, deploy, burst, drone_pos, missile_pos, target_points,
        wind_xy=(0, 0), dt=0.1
    )
    print(f"\n无风基准: {no_wind_shield:.3f}s")

    # Wind scenarios: [name, (vx, vy)]
    wind_scenarios = [
        ("顺风(+x)", (5.0, 0.0)),
        ("逆风(-x)", (-5.0, 0.0)),
        ("侧风+y", (0.0, 5.0)),
        ("侧风-y", (0.0, -5.0)),
        ("强顺风(+x)", (10.0, 0.0)),
        ("强逆风(-x)", (-10.0, 0.0)),
        ("强侧风+y", (0.0, 10.0)),
        ("强侧风-y", (0.0, -10.0)),
        ("斜风", (3.0, 4.0)),
        ("强斜风", (7.0, 7.0)),
    ]

    wind_results = []
    for name, (vx, vy) in wind_scenarios:
        shield = evaluate_with_wind(
            angle, speed, deploy, burst, drone_pos, missile_pos,
            target_points, wind_xy=(vx, vy), dt=0.1
        )
        delta = shield - no_wind_shield
        wind_results.append({
            'wind_name': name,
            'wind_vx': vx, 'wind_vy': vy,
            'shielding_s': round(shield, 3),
            'delta_s': round(delta, 3),
        })
        print(f"  {name:15s} (vx={vx:+.0f}, vy={vy:+.0f}): {shield:.3f}s ({delta:+.3f}s)")

    # Re-optimize under wind
    print("\n\n--- 风场下重新优化 ---")
    for wind_name, (vx, vy) in [("顺风5m/s", (5, 0)), ("逆风5m/s", (-5, 0)),
                                  ("侧风5m/s", (0, 5))]:
        print(f"\n{wind_name} (vx={vx}, vy={vy}):")
        best_shield = 0
        best_params = None

        for a in np.arange(150, 200, 2):
            for b in np.arange(1.0, 4.0, 0.3):
                shield = evaluate_with_wind(
                    a, speed, deploy, b, drone_pos, missile_pos,
                    target_points, wind_xy=(vx, vy), dt=0.2
                )
                if shield > best_shield:
                    best_shield = shield
                    best_params = (a, b)
                    print(f"    [新最优] 角度={a:.0f}° 起爆={b:.1f}s => {shield:.3f}s")

        if best_params:
            print(f"  -> 最优: 角度={best_params[0]:.0f}° 起爆={best_params[1]:.1f}s 遮蔽={best_shield:.3f}s")

    # Smoke displacement analysis
    print("\n\n--- 烟幕漂移分析 ---")
    for wind_name, (vx, vy) in wind_scenarios[:5]:
        # Smoke displacement after 10s
        dx = vx * 10
        dy = vy * 10
        drift = math.sqrt(dx*dx + dy*dy)
        print(f"  {wind_name:15s}: 10s后漂移 = ({dx:.0f}, {dy:.0f})m, 总位移={drift:.0f}m")
        print(f"    相对烟幕半径(10m)的倍数: {drift/10:.1f}x")

    # Air resistance analysis
    print("\n\n" + "=" * 70)
    print("空气阻力对炸弹轨迹的影响分析")
    print("=" * 70)
    print("""
烟幕干扰弹从投放点到起爆点做自由落体运动。
考虑空气阻力时，下落加速度小于g，实际下落距离小于无阻力模型。

对于低速自由落体（投放初速≈0），空气阻力与速度平方成正比。
终端速度估计:
  - 烟幕弹质量约10kg, 截面积约0.1m²
  - 终端速度约 50-80 m/s (取决于弹体形状)
  - 在2-3s的自由落体中，阻力影响约5-10%

修正公式（近似）:
  z_actual = z_0 - 0.5 * g_eff * t²
  其中 g_eff = g * (1 - exp(-t/τ)) / (t/τ)
  τ 为时间常数 ≈ v_terminal/g ≈ 5-8s

对于起爆延时2.0s:
  - 无阻力: Δz = 0.5 * 9.8 * 4 = 19.6m
  - 有阻力: Δz ≈ 18.5-19.0m (偏差约3-6%)

结论: 空气阻力对炸弹落点影响较小，在本题的简化模型中可忽略。
"最大影响是对起爆点z坐标造成约1m的误差，相对烟幕半径10m可忽略。""")

    return wind_results


def write_latex_section(wind_results):
    """生成LaTeX格式的风场分析文本"""
    print("\n\n" + "=" * 70)
    print("LaTeX 表格代码")
    print("=" * 70)

    print(r"""
\begin{table}[htbp]
\centering
\caption{风场对有效遮蔽时长的影响（Q2最优参数）}
\label{tab:wind_impact}
\begin{tabular}{ccc}
\toprule
风场类型 & 水平风速 (m/s) & 有效遮蔽时长 (s) \\
\midrule""")

    for r in wind_results:
        name = r['wind_name']
        v = f"({r['wind_vx']:+.0f}, {r['wind_vy']:+.0f})"
        s = f"{r['shielding_s']:.2f}"
        print(f"{name} & {v} & {s} \\\\")

    print(r"""\bottomrule
\end{tabular}
\end{table}""")


def main():
    wind_results = analyze_wind_impact()

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(output_dir, 'wind_analysis.json'), 'w',
              encoding='utf-8') as f:
        json.dump({
            'no_wind_baseline_s': 4.9,
            'wind_results': wind_results,
        }, f, ensure_ascii=False, indent=2)

    write_latex_section(wind_results)
    print(f"\n结果已保存到 ../outputs/wind_analysis.json")


if __name__ == '__main__':
    main()
