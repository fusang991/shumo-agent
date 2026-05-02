"""
方案B风场影响分析
评估风对烟幕漂移的影响，基于方案B正确物理模型
"""
import sys, os, json, math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_models import (
    evaluate_config, generate_target_points,
    bomb_burst_scheme_B, direction_vector,
    occlusion_scheme_A,
    DRONE_POSITIONS, MISSILE_POSITIONS, DECOY_ORIGIN,
    G, MISSILE_SPEED, SMOKE_EFFECTIVE_RADIUS,
    SMOKE_EFFECTIVE_DURATION, SMOKE_SINK_SPEED,
)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def evaluate_with_wind_schemeB(angle_deg, speed, deploy_delay, burst_delay,
                                drone_pos, missile_pos, target_points,
                                wind_xy=(0.0, 0.0), dt=0.1):
    """
    方案B + 风场评估
    wind_xy: (wind_x, wind_y) 水平风速分量 (m/s)
    """
    direction = direction_vector(angle_deg)
    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * speed * deploy_delay

    # Scheme B burst: inherit horizontal velocity
    burst_pos = bomb_burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)
    if burst_pos[2] < 0:
        return 0.0, drop_pos, burst_pos

    burst_time = deploy_delay + burst_delay

    # Missile direction and flight
    m_dir = DECOY_ORIGIN - missile_pos
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    m_flight_time = m_dist / MISSILE_SPEED

    # Shielding with wind-affected smoke
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(m_flight_time, burst_time + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > m_flight_time:
            break

        m_pos = missile_pos + m_dir * MISSILE_SPEED * t
        elapsed = t - burst_time

        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            shielded = False
        else:
            # Smoke position with sink + wind drift
            smoke_pos = burst_pos.copy()
            smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed
            smoke_pos[0] += wind_xy[0] * elapsed
            smoke_pos[1] += wind_xy[1] * elapsed

            # Check occlusion (same as occlusion_scheme_A)
            shielded = False
            for pt in target_points:
                los_dir = pt - m_pos
                los_len = np.linalg.norm(los_dir)
                if los_len < 1e-10:
                    shielded = True
                    break
                los_dir = los_dir / los_len
                oc = smoke_pos - m_pos
                proj_len = np.dot(oc, los_dir)
                if proj_len < 0 or proj_len > los_len:
                    continue
                perp_dist = np.linalg.norm(oc - proj_len * los_dir)
                if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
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

    return total, drop_pos, burst_pos


def analyze_scenario_wind(label, drone_id, missile_id, params):
    """Analyze wind impact for a single scenario"""
    drone_pos = DRONE_POSITIONS[drone_id]
    missile_pos = MISSILE_POSITIONS[missile_id]
    target_points = generate_target_points(16)

    angle = params['angle']
    speed = params['speed']
    deploy = params['deploy']
    burst = params['burst']

    # No-wind baseline (using scheme B evaluate_config)
    base_shield, _, _ = evaluate_config(
        angle, speed, deploy, burst,
        drone_pos, missile_pos, target_points,
        kinematic_scheme='B', occlusion_scheme='A', dt=dt
    )

    print(f"\n{'='*70}")
    print(f"{label}: {drone_id} -> {missile_id} (方案B)")
    print(f"参数: 角度={angle}°, 速度={speed}m/s, 投放={deploy}s, 起爆={burst}s")
    print(f"无风基准: {base_shield:.3f}s")

    wind_scenarios = [
        ("无风", (0.0, 0.0)),
        ("顺风(+x)", (5.0, 0.0)),
        ("逆风(-x)", (-5.0, 0.0)),
        ("侧风+y", (0.0, 5.0)),
        ("侧风-y", (0.0, -5.0)),
        ("强顺风(+x)", (10.0, 0.0)),
        ("强逆风(-x)", (-10.0, 0.0)),
        ("强侧风+y", (0.0, 10.0)),
        ("强侧风-y", (0.0, -10.0)),
        ("斜风(3,4)", (3.0, 4.0)),
        ("强斜风(7,7)", (7.0, 7.0)),
    ]

    results = []
    for name, (vx, vy) in wind_scenarios:
        shield, _, _ = evaluate_with_wind_schemeB(
            angle, speed, deploy, burst,
            drone_pos, missile_pos, target_points,
            wind_xy=(vx, vy), dt=dt
        )
        delta = shield - base_shield
        results.append({
            'wind_name': name,
            'wind_vx': vx,
            'wind_vy': vy,
            'shielding_s': round(shield, 3),
            'delta_s': round(delta, 3),
        })
        print(f"  {name:15s} (vx={vx:+.0f}, vy={vy:+.0f}): {shield:.3f}s ({delta:+.3f}s)")

    # Re-optimize under key wind scenarios
    print(f"\n  --- 风场下重新优化 (角度+起爆) ---")
    for wind_name, (vx, vy) in [("顺风5m/s", (5, 0)), ("逆风5m/s", (-5, 0)),
                                  ("侧风5m/s", (0, 5))]:
        best_shield = 0
        best_params = None
        for a_offset in range(-10, 11, 2):
            a = angle + a_offset
            if a < 0 or a >= 360:
                continue
            for b in np.arange(max(0.5, burst - 2.0), min(20, burst + 2.0) + 0.1, 0.3):
                s, _, _ = evaluate_with_wind_schemeB(
                    a, speed, deploy, b,
                    drone_pos, missile_pos, target_points,
                    wind_xy=(vx, vy), dt=dt
                )
                if s > best_shield:
                    best_shield = s
                    best_params = (a, b)
        if best_params:
            print(f"    {wind_name:15s}: 重优 角度={best_params[0]:.0f}° 起爆={best_params[1]:.1f}s => {best_shield:.3f}s")
        else:
            print(f"    {wind_name:15s}: 重优未找到有效解")

    return results, round(base_shield, 3)


dt = 0.1


def main():
    print("=" * 70)
    print("方案B 风场影响分析")
    print("=" * 70)

    full_results = {}

    # Q2: FY1 -> M1
    q2_params = {'angle': 178.0, 'speed': 87.0, 'deploy': 0.0, 'burst': 2.62}
    q2_wind, q2_base = analyze_scenario_wind('Q2', 'FY1', 'M1', q2_params)
    full_results['Q2_FY1_M1'] = {'baseline': q2_base, 'wind_results': q2_wind}

    # Q4 key: FY2 -> M1 (most wind-sensitive)
    fy2_params = {'angle': 260.0, 'speed': 80.0, 'deploy': 11.0, 'burst': 6.5}
    fy2_wind, fy2_base = analyze_scenario_wind('Q4 FY2', 'FY2', 'M1', fy2_params)
    full_results['Q4_FY2_M1'] = {'baseline': fy2_base, 'wind_results': fy2_wind}

    # Q5 key: FY3 -> M1 (largest contributor)
    fy3_params = {'angle': 100.0, 'speed': 131.0, 'deploy': 19.0, 'burst': 5.0}
    fy3_wind, fy3_base = analyze_scenario_wind('Q5 FY3→M1', 'FY3', 'M1', fy3_params)
    full_results['Q5_FY3_M1'] = {'baseline': fy3_base, 'wind_results': fy3_wind}

    # Q5 key: FY2 -> M2
    fy2m2_params = {'angle': 225.0, 'speed': 102.0, 'deploy': 8.0, 'burst': 6.0}
    fy2m2_wind, fy2m2_base = analyze_scenario_wind('Q5 FY2→M2', 'FY2', 'M2', fy2m2_params)
    full_results['Q5_FY2_M2'] = {'baseline': fy2m2_base, 'wind_results': fy2m2_wind}

    # Summary
    print("\n\n" + "=" * 70)
    print("风场影响汇总")
    print("=" * 70)
    print(f"\n{'场景':<20} {'无风基准':<10} {'5m/s侧风+y':<15} {'5m/s侧风-y':<15} {'5m/s顺风':<15} {'5m/s逆风':<15}")
    print("-" * 90)
    for key, data in full_results.items():
        base = data['baseline']
        lookup = {r['wind_name']: r['shielding_s'] for r in data['wind_results']}
        cy = lookup.get('侧风+y', 0)
        cym = lookup.get('侧风-y', 0)
        sx = lookup.get('顺风(+x)', 0)
        nx = lookup.get('逆风(-x)', 0)
        print(f"{key:<20} {base:<10.3f} {cy:<15.3f} {cym:<15.3f} {sx:<15.3f} {nx:<15.3f}")

    # Save
    out_path = os.path.join(OUTPUT_DIR, 'wind_analysis_schemeB.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(full_results, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {out_path}")


if __name__ == '__main__':
    main()
