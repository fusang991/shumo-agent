"""
Round 2: Q2 运动学假设对比 — 全参数空间搜索
比较方案A(自由落体) vs 方案B(继承水平速度)在Q2上的最优参数差异
"""
import sys, os, json, math, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from model_selection.physics_models import (
    evaluate_config, generate_target_points,
    DRONE_POSITIONS, MISSILE_POSITIONS, DECOY_ORIGIN,
    MISSILE_SPEED, DRONE_SPEED_MIN, DRONE_SPEED_MAX,
    SMOKE_EFFECTIVE_DURATION
)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def grid_search_q2(kinematic_scheme, angle_step=15, speed_step=10,
                    deploy_step=2, burst_step=2, dt=0.5,
                    n_target_angles=8):
    """
    对Q2进行网格搜索

    与旧 solve_q2_fast.py 相同搜索空间:
      angles: 0~355°, step 15°
      speeds: 70~140 m/s, step 10
      deploys: 0~10s, step 2
      bursts: 3~20s, step 2
    """
    print(f"\n{'='*70}")
    print(f"Q2 网格搜索 (运动学方案 {kinematic_scheme})")
    print(f"{'='*70}")

    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(n_target_angles)

    angles = np.arange(0, 360, angle_step)
    speeds = np.arange(70, 145, speed_step)
    deploys = np.arange(0, 11, deploy_step)
    bursts = np.arange(3, 21, burst_step)

    total = len(angles) * len(speeds) * len(deploys) * len(bursts)
    print(f"搜索空间: {len(angles)}角 × {len(speeds)}速 × {len(deploys)}投放 × {len(bursts)}起爆 = {total} 组合")

    best = {'shielding': -1.0}
    valid_results = []
    count = 0
    t0 = time.time()

    for angle in angles:
        for speed in speeds:
            for deploy in deploys:
                for burst in bursts:
                    shield, drop_p, burst_p = evaluate_config(
                        float(angle), float(speed), float(deploy), float(burst),
                        drone_pos, missile_pos, target_points,
                        kinematic_scheme=kinematic_scheme, occlusion_scheme='A',
                        dt=dt
                    )
                    count += 1

                    if shield > 0:
                        valid_results.append({
                            'angle': float(angle),
                            'speed': float(speed),
                            'deploy': float(deploy),
                            'burst': float(burst),
                            'shielding': round(float(shield), 3),
                        })

                    if shield > best['shielding']:
                        best = {
                            'shielding': float(shield),
                            'angle': float(angle),
                            'speed': float(speed),
                            'deploy_delay': float(deploy),
                            'burst_delay': float(burst),
                            'drop_pos': [float(round(x, 2)) for x in drop_p],
                            'burst_pos': [float(round(x, 2)) for x in burst_p],
                            'kinematic_scheme': kinematic_scheme,
                        }

    elapsed = time.time() - t0
    print(f"搜索完成! {count}/{total} 组合 ({elapsed:.0f}s)")
    print(f"有效结果数: {len(valid_results)}")
    print(f"最优: 角={best['angle']}° 速={best['speed']}m/s "
          f"投放={best['deploy_delay']}s 起爆={best['burst_delay']}s => {best['shielding']:.3f}s")
    print(f"  drop=({best['drop_pos'][0]:.0f},{best['drop_pos'][1]:.0f},{best['drop_pos'][2]:.0f})")
    print(f"  burst=({best['burst_pos'][0]:.0f},{best['burst_pos'][1]:.0f},{best['burst_pos'][2]:.0f})")

    return best, valid_results


def refine_search(best, kinematic_scheme, angle_span=20, angle_n=21,
                   speed_span=12, speed_n=13, deploy_span=2, deploy_n=9,
                   burst_span=4, burst_n=17, dt=0.2, n_target_angles=16):
    """在最优解附近精细搜索"""
    print(f"\n{'='*60}")
    print(f"精细搜索 (运动学方案 {kinematic_scheme})")
    print(f"{'='*60}")

    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(n_target_angles)

    angle = best['angle']
    speed = best['speed']
    deploy = best['deploy_delay']
    burst = best['burst_delay']

    fine_angles = np.linspace(max(0, angle - angle_span), min(360, angle + angle_span), angle_n)
    fine_speeds = np.linspace(max(70, speed - speed_span), min(140, speed + speed_span), speed_n)
    fine_deploys = np.linspace(max(0, deploy - deploy_span), deploy + deploy_span, deploy_n)
    fine_bursts = np.linspace(max(2, burst - burst_span), burst + burst_span, burst_n)

    improved = False
    for a in fine_angles:
        for s in fine_speeds:
            for d in fine_deploys:
                for b in fine_bursts:
                    shield, drop_p, burst_p = evaluate_config(
                        a, s, d, b, drone_pos, missile_pos, target_points,
                        kinematic_scheme=kinematic_scheme, occlusion_scheme='A',
                        dt=dt
                    )
                    if shield > best['shielding']:
                        best = {
                            'shielding': float(shield),
                            'angle': float(a),
                            'speed': float(s),
                            'deploy_delay': float(d),
                            'burst_delay': float(b),
                            'drop_pos': [float(round(x, 2)) for x in drop_p],
                            'burst_pos': [float(round(x, 2)) for x in burst_p],
                            'kinematic_scheme': kinematic_scheme,
                        }
                        improved = True
                        print(f"  [精化] 角={a:.2f}° 速={s:.2f} "
                              f"投放={d:.2f}s 起爆={b:.2f}s => {shield:.3f}s")

    if not improved:
        print("  精化未改进")

    return best, improved


def final_evaluation(best, kinematic_scheme, dt=0.05, n_target_angles=16):
    """最终精确评估"""
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(n_target_angles)

    final_shield, drop_p, burst_p = evaluate_config(
        best['angle'], best['speed'], best['deploy_delay'], best['burst_delay'],
        drone_pos, missile_pos, target_points,
        kinematic_scheme=kinematic_scheme, occlusion_scheme='A',
        dt=dt
    )

    best['shielding'] = round(float(final_shield), 3)
    best['drop_pos'] = [float(round(x, 2)) for x in drop_p]
    best['burst_pos'] = [float(round(x, 2)) for x in burst_p]

    return best


def compare_results(old_result, new_result, scheme_label):
    """比较新旧结果"""
    print(f"\n{'='*60}")
    print(f"结果对比: 方案A(旧) vs {scheme_label}")
    print(f"{'='*60}")

    if old_result:
        print(f"\n  参数          | 方案A(旧)     | {scheme_label}")
        print(f"  ---------------|--------------|-------------")
        print(f"  方向角         | {old_result.get('angle', old_result.get('flight_angle_deg', 'N/A'))}°          | {new_result.get('angle', 'N/A')}°")
        print(f"  速度           | {old_result.get('speed', old_result.get('flight_speed_m_s', 'N/A'))} m/s       | {new_result.get('speed', 'N/A')} m/s")
        print(f"  投放延时       | {old_result.get('deploy_delay', old_result.get('deploy_delay_s', 'N/A'))}s         | {new_result.get('deploy_delay', 'N/A')}s")
        print(f"  起爆延时       | {old_result.get('burst_delay', old_result.get('burst_delay_s', 'N/A'))}s         | {new_result.get('burst_delay', 'N/A')}s")
        print(f"  遮蔽时长       | {old_result.get('shielding', old_result.get('effective_shielding_s', 'N/A'))}s      | {new_result['shielding']}s")

    # 计算差异
    old_shield = old_result.get('shielding', old_result.get('effective_shielding_s', 0)) if old_result else 0
    delta = new_result['shielding'] - old_shield
    print(f"\n  遮蔽时长差异: {delta:+.3f}s ({(delta/old_shield*100) if old_shield else 'N/A'}%)")


def main():
    # ====== 1. 在方案A下跑Q2网格（验证旧结果可复现） ======
    print("第一阶段: 方案A(自由落体) 复现验证")
    print("=" * 70)

    best_A, valid_A = grid_search_q2('A', dt=0.5)
    best_A, _ = refine_search(best_A, 'A', dt=0.2)
    best_A = final_evaluation(best_A, 'A', dt=0.05)

    # ====== 2. 在方案B下跑Q2网格 ======
    print("\n\n第二阶段: 方案B(继承水平速度) 新搜索")
    print("=" * 70)

    best_B, valid_B = grid_search_q2('B', dt=0.5)
    best_B, _ = refine_search(best_B, 'B', dt=0.2)
    best_B = final_evaluation(best_B, 'B', dt=0.05)

    # ====== 3. 读旧结果 ======
    old_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'q2_results.json')
    old_result = None
    if os.path.exists(old_path):
        with open(old_path) as f:
            old_data = json.load(f)
        old_result = old_data.get('optimal', old_data)

    # ====== 4. 比较 ======
    print("\n\n第三阶段: 结果对比")
    compare_results(old_result, best_A, '方案A(新)')
    compare_results(old_result, best_B, '方案B(正确)')
    compare_results(best_A, best_B, '方案B vs 方案A')

    # ====== 5. 保存 ======
    output = {
        'experiment': 'compare_kinematics_q2',
        'round': 2,
        'scheme_A': {
            'optimal': {
                'flight_angle_deg': round(best_A['angle'], 2),
                'flight_speed_m_s': round(best_A['speed'], 2),
                'deploy_delay_s': round(best_A['deploy_delay'], 2),
                'burst_delay_s': round(best_A['burst_delay'], 2),
                'drop_pos': best_A['drop_pos'],
                'burst_pos': best_A['burst_pos'],
                'effective_shielding_s': best_A['shielding'],
            },
            'total_valid_configs': len(valid_A),
        },
        'scheme_B': {
            'optimal': {
                'flight_angle_deg': round(best_B['angle'], 2),
                'flight_speed_m_s': round(best_B['speed'], 2),
                'deploy_delay_s': round(best_B['deploy_delay'], 2),
                'burst_delay_s': round(best_B['burst_delay'], 2),
                'drop_pos': best_B['drop_pos'],
                'burst_pos': best_B['burst_pos'],
                'effective_shielding_s': best_B['shielding'],
            },
            'total_valid_configs': len(valid_B),
        },
        'old_result': old_result,
        'delta_A_vs_old': round(best_A['shielding'] - (old_result.get('effective_shielding_s', 0) if old_result else 0), 3),
        'delta_B_vs_old': round(best_B['shielding'] - (old_result.get('effective_shielding_s', 0) if old_result else 0), 3),
        'delta_B_vs_A': round(best_B['shielding'] - best_A['shielding'], 3),
        'conclusion': '',
    }

    # 结论
    d = output['delta_B_vs_A']
    if abs(d) < 0.2:
        output['conclusion'] = f'方案A和方案B在Q2上差异微小({d:.3f}s)，运动学假设对Q2最优解影响不大。'
    elif abs(d) < 1.0:
        output['conclusion'] = f'方案A和方案B在Q2上存在一定差异({d:.3f}s)，需要进一步分析。'
    else:
        output['conclusion'] = f'方案A和方案B在Q2上差异显著({d:.3f}s)！运动学假设对Q2结果有重大影响。'

    out_path = os.path.join(OUTPUT_DIR, 'compare_kinematics_q2.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {out_path}")

    # 保存有效结果
    valid_A.sort(key=lambda x: x['shielding'], reverse=True)
    valid_B.sort(key=lambda x: x['shielding'], reverse=True)

    with open(os.path.join(OUTPUT_DIR, 'q2_scheme_A_valid.json'), 'w', encoding='utf-8') as f:
        json.dump(valid_A[:500], f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUTPUT_DIR, 'q2_scheme_B_valid.json'), 'w', encoding='utf-8') as f:
        json.dump(valid_B[:500], f, ensure_ascii=False, indent=2)

    return output


if __name__ == '__main__':
    main()
