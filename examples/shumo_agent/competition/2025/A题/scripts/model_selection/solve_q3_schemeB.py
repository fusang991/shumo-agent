"""
Round 3: Q3 求解 (运动学方案B)
FY1 投放3枚烟幕干扰弹，干扰 M1

策略: 两层优化
  Phase 1: 固定Q2最优飞行参数，深度搜索3弹时序 (步进搜索)
  Phase 2: 在最优时序附近微调飞行参数
"""
import sys, os, json, math, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from model_selection.physics_models import (
    evaluate_config, generate_target_points, occlusion_scheme_A,
    direction_vector, bomb_burst_scheme_B,
    DRONE_POSITIONS, MISSILE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, SMOKE_EFFECTIVE_DURATION, SMOKE_SINK_SPEED,
    TARGET_CENTER
)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)

MIN_BOMB_INTERVAL = 1.0


def evaluate_multi_bomb(angle_deg, speed, bomb_params, drone_pos, missile_pos,
                         target_points, dt=0.1):
    """
    评估多枚烟幕弹的累积遮蔽时长 (通用, 支持任意数量)

    bomb_params: list of (deploy_delay, burst_delay)
    """
    # 验证投弹间隔
    deploys = sorted([p[0] for p in bomb_params])
    for i in range(1, len(deploys)):
        if deploys[i] - deploys[i-1] < MIN_BOMB_INTERVAL - 0.01:
            return 0.0, []

    direction = direction_vector(angle_deg)
    missile_dir = DECOY_ORIGIN - missile_pos
    mdist = np.linalg.norm(missile_dir)
    missile_dir = missile_dir / mdist
    missile_flight_time = mdist / MISSILE_SPEED

    # Compute all burst positions and times
    burst_positions = []
    burst_times = []

    for deploy_delay, burst_delay in bomb_params:
        drop_pos = drone_pos.copy()
        drop_pos[:2] += direction[:2] * speed * deploy_delay
        burst_pos = bomb_burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)
        if burst_pos[2] < 0:
            return 0.0, []
        burst_time = deploy_delay + burst_delay
        burst_positions.append(burst_pos)
        burst_times.append(burst_time)

    # Evaluate cumulative shielding
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_flight_time, max(burst_times) + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break
        m_pos = missile_pos + missile_dir * MISSILE_SPEED * t

        shielded = False
        for bp, bt in zip(burst_positions, burst_times):
            shielded_now, _, _ = occlusion_scheme_A(m_pos, [bp], [bt], t, target_points)
            if shielded_now:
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

    return total, list(zip(burst_positions, burst_times))


def search_q3_sequential():
    """
    逐步搜索: 先最优单弹 → 再加第二弹 → 再加第三弹
    比全网格搜索效率高得多
    """
    print("=" * 70)
    print("Q3 求解 (方案B) — 逐步搜索")
    print("=" * 70)

    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(12)

    # === Step 1: 单弹最优 (复用Q2结果验证) ===
    print("\nStep 1: 单弹最优")
    angle = 178.0
    speed = 90.0
    best_b1 = (0.0, 2.62)  # from Q2 result
    shield_1, _ = evaluate_multi_bomb(angle, speed, [best_b1], drone_pos, missile_pos, target_points, dt=0.2)
    print(f"  单弹: d={best_b1[0]:.2f}s, b={best_b1[1]:.2f}s => {shield_1:.3f}s")

    # === Step 2: 加第二弹 ===
    print("\nStep 2: 搜索第二弹(与第一弹间隔≥1s)")
    best_shield = shield_1
    best_params = [best_b1]
    best_b2 = None

    for d2 in np.arange(best_b1[0] + MIN_BOMB_INTERVAL, 14, 0.5):
        for b2 in np.arange(1.0, 8.0, 0.5):
            params = [best_b1, (d2, b2)]
            shield, _ = evaluate_multi_bomb(angle, speed, params, drone_pos, missile_pos, target_points, dt=0.2)
            if shield > best_shield:
                best_shield = shield
                best_params = params
                best_b2 = (round(d2, 2), round(b2, 2))
                print(f"  [2弹] d2={d2:.2f} b2={b2:.2f} => {shield:.3f}s")

    print(f"  最优2弹: {[f'{p[0]:.2f}/{p[1]:.2f}' for p in best_params]} => {best_shield:.3f}s")

    # === Step 3: 加第三弹 ===
    print("\nStep 3: 搜索第三弹")
    best_shield_3 = best_shield
    best_params_3 = best_params.copy()
    best_b3 = None

    # 尝试在已有弹的前、中、后插入第三弹
    candidate_slots = []
    current_ds = sorted([p[0] for p in best_params])
    # 在最早弹之前
    candidate_slots.append(('before', -np.inf, current_ds[0] - MIN_BOMB_INTERVAL))
    # 在弹之间
    for i in range(len(current_ds)-1):
        candidate_slots.append(('mid', current_ds[i] + MIN_BOMB_INTERVAL, current_ds[i+1] - MIN_BOMB_INTERVAL))
    # 在最晚弹之后
    candidate_slots.append(('after', current_ds[-1] + MIN_BOMB_INTERVAL, np.inf))

    for slot_name, d_min, d_max in candidate_slots:
        if d_max < 0 or (d_min > 15):
            continue
        d_start = max(0, d_min)
        d_end = min(15, d_max if d_max != np.inf else 15)
        for d3 in np.arange(d_start, d_end + 0.01, 0.5):
            for b3 in np.arange(1.0, 8.0, 0.5):
                params = best_params + [(round(d3, 2), round(b3, 2))]
                shield, _ = evaluate_multi_bomb(angle, speed, params, drone_pos, missile_pos, target_points, dt=0.2)
                if shield > best_shield_3:
                    best_shield_3 = shield
                    best_params_3 = params
                    best_b3 = (round(d3, 2), round(b3, 2))
                    print(f"  [3弹-{slot_name}] d3={d3:.2f} b3={b3:.2f} => {shield:.3f}s")

    # === Step 4: 对最优3弹方案做精细调整 ===
    print("\nStep 4: 精细调整")
    if len(best_params_3) == 3:
        for _ in range(2):  # 2轮精化迭代
            d_vals = sorted([p[0] for p in best_params_3])
            b_vals = [p[1] for p in best_params_3]
            for i in range(3):
                for dd in np.linspace(max(0, d_vals[i]-0.5), min(15, d_vals[i]+0.5), 5):
                    for db in np.linspace(max(0.5, b_vals[i]-0.5), min(8, b_vals[i]+0.5), 5):
                        new_params = best_params_3.copy()
                        new_params[i] = (round(dd, 2), round(db, 2))
                        # Re-sort by deploy time
                        new_params.sort(key=lambda x: x[0])
                        # Verify intervals
                        valid = True
                        for j in range(1, len(new_params)):
                            if new_params[j][0] - new_params[j-1][0] < MIN_BOMB_INTERVAL - 0.01:
                                valid = False
                                break
                        if not valid:
                            continue
                        shield, bursts = evaluate_multi_bomb(
                            angle, speed, new_params, drone_pos, missile_pos, target_points, dt=0.1
                        )
                        if shield > best_shield_3:
                            best_shield_3 = shield
                            best_params_3 = new_params
                            print(f"  [精化{i}] => shield={shield:.3f}s params={best_params_3}")

    # === Step 5: 微调飞行参数 ===
    print("\nStep 5: 飞行参数微调")
    for a in np.linspace(max(170, angle-4), min(185, angle+4), 5):
        for s in np.linspace(max(70, speed-15), min(140, speed+15), 6):
            shield, _ = evaluate_multi_bomb(
                a, s, best_params_3, drone_pos, missile_pos, target_points, dt=0.1
            )
            if shield > best_shield_3:
                best_shield_3 = shield
                angle, speed = a, s
                print(f"  [飞行] 角={a:.1f}° 速={s:.1f} => {shield:.3f}s")

    # === Final evaluation ===
    print("\nStep 6: 最终精确评估")
    final_targets = generate_target_points(16)
    final_shield, final_bursts = evaluate_multi_bomb(
        angle, speed, best_params_3, drone_pos, missile_pos, final_targets, dt=0.05
    )
    print(f"\n{'='*70}")
    print(f"Q3 结果 (方案B)")
    print(f"{'='*70}")
    print(f"飞行方向角: {angle:.1f}°")
    print(f"飞行速度: {speed:.1f} m/s")
    print(f"总遮蔽时长: {final_shield:.3f}s")
    for i, (dp, bd) in enumerate(best_params_3):
        bp = final_bursts[i][0] if final_bursts else None
        if bp is not None:
            print(f"  弹{i+1}: 投放t={dp:.2f}s 起爆t={dp+bd:.2f}s "
                  f"burst=({bp[0]:.0f},{bp[1]:.0f},{bp[2]:.1f})")

    # Build result
    result = {
        'problem': 3,
        'drone': 'FY1',
        'target': 'M1',
        'kinematic_scheme': 'B',
        'flight_angle_deg': round(angle, 2),
        'flight_speed_m_s': round(speed, 2),
        'bombs': [],
        'total_shielding_time_s': round(final_shield, 3),
        'old_result_note': '旧Q3结果(方案A): 4.85s, 旧结论"3弹无法提升" — 待验证',
    }

    for i, (dp, bd) in enumerate(best_params_3):
        bp = final_bursts[i][0].tolist() if final_bursts else [0, 0, 0]
        result['bombs'].append({
            'bomb_id': i + 1,
            'deploy_delay_s': round(dp, 2),
            'burst_delay_s': round(bd, 2),
            'burst_time_s': round(dp + bd, 2),
            'burst_pos': [round(x, 2) for x in bp],
        })

    out_path = os.path.join(OUTPUT_DIR, 'q3_scheme_B_results.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n结果保存: {out_path}")

    # Compare with old result
    old_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'q3_results.json')
    if os.path.exists(old_path):
        with open(old_path) as f:
            old = json.load(f)
        old_shield = old.get('total_shielding_time_s', old.get('effective_shielding_s', 0))
        print(f"\n旧结果(方案A): {old_shield}s")
        print(f"新结果(方案B): {final_shield:.3f}s")
        print(f"差异: {final_shield - old_shield:+.3f}s")

    return result


if __name__ == '__main__':
    search_q3_sequential()
