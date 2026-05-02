"""
Round 2: Q2 增强交叉验证 — 方案感知搜索 + 多策略对比 + 交叉验证

核心目标:
  1. 方案A vs 方案B 完整网格搜索 (dt=0.5 粗搜 + dt=0.05 精确评估)
  2. 交叉验证: 方案A最优参数在方案B下评估, 反之亦然
  3. 搜索策略对比: 粗网格+精化 vs 多起点随机搜索
  4. 量化旧假设(方案A)对 Q2 结果引入的系统性偏差

不依赖 physics_model.py，使用独立实现的评估引擎。
"""
import sys, os, json, math, time, random
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from scripts.model_selection.verify_q1_independent import (
    compute_shielding, generate_target_points,
    FY1_POS, M1_POS, G, MISSILE_SPEED, SMOKE_EFFECTIVE_DURATION,
    SMOKE_SINK_SPEED, SMOKE_EFFECTIVE_RADIUS, TARGET_CENTER,
    DECOY_ORIGIN, direction_vector, occlusion_any_point,
    burst_scheme_A, burst_scheme_B,
)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', '..',
                          'outputs', 'model_selection')
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ========== 搜索策略 ==========

def grid_search_q2(kinematic, angle_step=15, speed_step=10,
                   deploy_step=2, burst_step=2, dt=0.5):
    """
    策略A: 粗网格搜索
    """
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(8)

    angles = np.arange(0, 360, angle_step)
    speeds = np.arange(70, 145, speed_step)
    deploys = np.arange(0, 11, deploy_step)
    bursts = np.arange(3, 21, burst_step)

    total = len(angles) * len(speeds) * len(deploys) * len(bursts)
    print(f"  网格搜索: {len(angles)}角×{len(speeds)}速×{len(deploys)}投放×{len(bursts)}起爆 = {total} 组合")

    best = {'shielding': -1.0}
    valid = []
    count = 0
    t0 = time.time()

    for angle in angles:
        for speed in speeds:
            for deploy in deploys:
                for burst in bursts:
                    shield, drop, burst_p = compute_shielding(
                        float(angle), float(speed), float(deploy), float(burst),
                        drone_pos, missile_pos, target_points,
                        kinematic=kinematic, dt=dt
                    )
                    count += 1
                    if shield > 0:
                        valid.append({
                            'angle': round(float(angle), 1),
                            'speed': round(float(speed), 1),
                            'deploy': round(float(deploy), 1),
                            'burst': round(float(burst), 1),
                            'shielding': round(float(shield), 3),
                        })
                    if shield > best['shielding']:
                        best = {
                            'shielding': round(float(shield), 4),
                            'angle': round(float(angle), 1),
                            'speed': round(float(speed), 1),
                            'deploy_delay': round(float(deploy), 1),
                            'burst_delay': round(float(burst), 1),
                            'drop_pos': [round(x, 1) for x in drop],
                            'burst_pos': [round(x, 1) for x in burst_p],
                        }

    elapsed = time.time() - t0
    valid.sort(key=lambda x: x['shielding'], reverse=True)

    print(f"  完成: {count}/{total} 组合 ({elapsed:.0f}s)")
    print(f"  有效: {len(valid)}, 最优: {best['shielding']:.3f}s "
          f"(角={best['angle']}° 速={best['speed']} 投放={best['deploy_delay']} 起爆={best['burst_delay']})")
    return best, valid


def refine_q2(best, kinematic, angle_span=15, speed_span=15,
              deploy_span=2, burst_span=4, n_per_dim=10, dt=0.2):
    """
    局部精化搜索
    """
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(12)

    fine_angles = np.linspace(max(0, best['angle'] - angle_span),
                              min(360, best['angle'] + angle_span), n_per_dim)
    fine_speeds = np.linspace(max(70, best['speed'] - speed_span),
                              min(140, best['speed'] + speed_span), n_per_dim)
    fine_deploys = np.linspace(max(0, best['deploy_delay'] - deploy_span),
                               best['deploy_delay'] + deploy_span, n_per_dim)
    fine_bursts = np.linspace(max(2, best['burst_delay'] - burst_span),
                              best['burst_delay'] + burst_span, n_per_dim)

    improved = False
    for a in fine_angles:
        for s in fine_speeds:
            for d in fine_deploys:
                for b in fine_bursts:
                    shield, drop, burst_p = compute_shielding(
                        a, s, d, b, drone_pos, missile_pos, target_points,
                        kinematic=kinematic, dt=dt
                    )
                    if shield > best['shielding']:
                        best = {
                            'shielding': round(float(shield), 4),
                            'angle': round(float(a), 2),
                            'speed': round(float(s), 2),
                            'deploy_delay': round(float(d), 2),
                            'burst_delay': round(float(b), 2),
                            'drop_pos': [round(x, 1) for x in drop],
                            'burst_pos': [round(x, 1) for x in burst_p],
                        }
                        improved = True

    if improved:
        print(f"  精化后: {best['shielding']:.3f}s "
              f"(角={best['angle']}° 速={best['speed']} 投放={best['deploy_delay']} 起爆={best['burst_delay']})")
    else:
        print(f"  精化未改进")

    return best


def final_eval_q2(best, kinematic, dt=0.05):
    """最终精确评估"""
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)

    shield, drop, burst_p = compute_shielding(
        best['angle'], best['speed'], best['deploy_delay'], best['burst_delay'],
        drone_pos, missile_pos, target_points,
        kinematic=kinematic, dt=dt
    )
    best['shielding'] = round(float(shield), 4)
    best['drop_pos'] = [round(x, 1) for x in drop]
    best['burst_pos'] = [round(x, 1) for x in burst_p]
    return best


def multi_start_search_q2(kinematic, n_starts=200, dt=0.2, top_k=5):
    """
    策略B: 多起点随机搜索
    - 在参数空间随机采样 n_starts 个初始点
    - 对每个初始点做局部搜索
    - 返回 top_k 最优
    """
    print(f"\n  多起点随机搜索: {n_starts} 起点, top_k={top_k}")
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(12)

    candidates = []
    t0 = time.time()

    for i in range(n_starts):
        angle = random.uniform(0, 360)
        speed = random.uniform(70, 140)
        deploy = random.uniform(0, 10)
        burst = random.uniform(3, 20)

        # 粗评估
        shield, _, _ = compute_shielding(
            angle, speed, deploy, burst,
            drone_pos, missile_pos, target_points,
            kinematic=kinematic, dt=dt
        )
        candidates.append((shield, angle, speed, deploy, burst))

    candidates.sort(key=lambda x: x[0], reverse=True)
    elapsed = time.time() - t0

    # 对 top_k 做精化
    refined = []
    for shield, angle, speed, deploy, burst in candidates[:top_k]:
        best = {
            'shielding': shield,
            'angle': angle, 'speed': speed,
            'deploy_delay': deploy, 'burst_delay': burst,
        }
        best = refine_q2(best, kinematic, angle_span=10, speed_span=15,
                         deploy_span=2, burst_span=4, n_per_dim=8, dt=0.1)
        best = final_eval_q2(best, kinematic, dt=0.05)
        refined.append(best)

    print(f"  多起点搜索完成 ({elapsed:.0f}s)")
    print(f"  最优: {refined[0]['shielding']:.3f}s (角={refined[0]['angle']}° "
          f"速={refined[0]['speed']} 投放={refined[0]['deploy_delay']} 起爆={refined[0]['burst_delay']})")

    return refined


def cross_validate(params, kinematic_label, param_label):
    """
    交叉验证: 将一组参数在另一种运动学方案下评估
    """
    drone_pos = FY1_POS.copy()
    missile_pos = M1_POS.copy()
    target_points = generate_target_points(16)

    shield, drop, burst_p = compute_shielding(
        params['angle'], params['speed'], params['deploy_delay'], params['burst_delay'],
        drone_pos, missile_pos, target_points,
        kinematic=kinematic_label, dt=0.05
    )
    return {
        'param_source': param_label,
        'evaluated_under': kinematic_label,
        'angle': params['angle'],
        'speed': params['speed'],
        'deploy_delay': params['deploy_delay'],
        'burst_delay': params['burst_delay'],
        'shielding_s': round(float(shield), 3),
        'burst_pos': [round(x, 1) for x in burst_p],
    }


def main():
    print("=" * 70)
    print("Round 2: Q2 增强交叉验证")
    print("运动学方案A(自由落体) vs 方案B(继承水平速度)")
    print("搜索策略: 粗网格+精化 + 多起点随机搜索 + 交叉验证")
    print("=" * 70)

    all_results = {
        'experiment': 'compare_q2_enhanced',
        'round': 2,
    }

    # ====== 阶段1: 方案A 网格搜索 ======
    print("\n--- 阶段1: 方案A(自由落体) 网格搜索 ---")
    best_A, valid_A = grid_search_q2('A')
    best_A = refine_q2(best_A, 'A')
    best_A = final_eval_q2(best_A, 'A')
    all_results['scheme_A_grid'] = best_A
    print(f"  最终: {best_A['shielding']:.3f}s")

    # ====== 阶段2: 方案B 网格搜索 ======
    print("\n--- 阶段2: 方案B(继承速度) 网格搜索 ---")
    best_B, valid_B = grid_search_q2('B')
    best_B = refine_q2(best_B, 'B')
    best_B = final_eval_q2(best_B, 'B')
    all_results['scheme_B_grid'] = best_B
    print(f"  最终: {best_B['shielding']:.3f}s")

    # ====== 阶段3: 方案B 多起点随机搜索 ======
    print("\n--- 阶段3: 方案B 多起点随机搜索(验证网格结果) ---")
    multi_B = multi_start_search_q2('B', n_starts=500, top_k=5)
    all_results['scheme_B_multistart'] = [
        {
            'rank': i+1,
            'shielding_s': m['shielding'],
            'angle': m['angle'],
            'speed': m['speed'],
            'deploy_delay': m['deploy_delay'],
            'burst_delay': m['burst_delay'],
        }
        for i, m in enumerate(multi_B)
    ]

    # 网格最优 vs 多起点最优
    grid_best = best_B['shielding']
    multi_best = multi_B[0]['shielding']
    print(f"  网格最优={grid_best:.3f}s, 多起点最优={multi_best:.3f}s")
    print(f"  差异={grid_best-multi_best:+.3f}s")

    # ====== 阶段4: 交叉验证 ======
    print("\n--- 阶段4: 交叉验证 ---")
    cross_results = []

    # 方案A最优参数在方案B下评估
    cr1 = cross_validate(best_A, 'B', '方案A最优→方案B评估')
    cross_results.append(cr1)
    print(f"  方案A最优({best_A['angle']}°/{best_A['speed']}m/s)在方案B下: {cr1['shielding_s']}s")

    # 方案B最优参数在方案A下评估
    cr2 = cross_validate(best_B, 'A', '方案B最优→方案A评估')
    cross_results.append(cr2)
    print(f"  方案B最优({best_B['angle']}°/{best_B['speed']}m/s)在方案A下: {cr2['shielding_s']}s")

    # 旧结果参数(如果已知)在方案B下评估
    old_params = {'angle': 174, 'speed': 130, 'deploy_delay': 0.5, 'burst_delay': 2.0}
    cr3 = cross_validate(old_params, 'B', '旧方案A最优→方案B评估')
    cross_results.append(cr3)
    print(f"  旧方案A最优(174°/130m/s/0.5s/2.0s)在方案B下: {cr3['shielding_s']}s")

    # 方案A最优参数在方案A下评估(基线)
    cr4 = cross_validate(best_A, 'A', '方案A最优→方案A评估')
    cross_results.append(cr4)
    print(f"  方案A最优在方案A下: {cr4['shielding_s']}s")

    all_results['cross_validation'] = cross_results

    # ====== 阶段5: 偏差量化 ======
    print("\n--- 阶段5: 运动学假设系统性偏差 ---")
    # 方案A最优 + 方案A评估 = baseline_A
    baseline_A = cr4['shielding_s']
    # 方案A最优 + 方案B评估 = bias when using wrong physics
    biased = cr1['shielding_s']
    # 方案B最优 + 方案B评估 = correct optimum
    correct_opt = best_B['shielding']

    bias_A_to_B = biased - baseline_A
    old_result_in_B = cr3['shielding_s']
    bias_old_to_correct = old_result_in_B - correct_opt

    if abs(bias_old_to_correct) > 1.0:
        interpretation = (
            f"旧假设(方案A)下找出的最优参数在正确物理(方案B)下评估仅得"
            f"{old_result_in_B:.2f}s, 而方案B真正最优为{correct_opt:.2f}s。"
            f"差异{bias_old_to_correct:.2f}s表明: "
            "基于错误运动学假设找到的最优参数在真实世界中严重次优甚至无效。"
        )
    else:
        interpretation = (
            f"旧假设偏差较小({bias_old_to_correct:.2f}s)，两种方案在Q2上接近。"
        )

    all_results['bias_analysis'] = {
        'baseline_A_opt_in_A': baseline_A,
        'A_opt_in_B': biased,
        'bias_when_using_A_params_in_B': round(bias_A_to_B, 3),
        'old_result_in_B': old_result_in_B,
        'correct_B_opt': correct_opt,
        'bias_old_params_in_correct_physics': round(bias_old_to_correct, 3),
        'interpretation': interpretation,
    }
    print(f"  方案A最优在正确物理下偏差: {bias_A_to_B:+.3f}s")
    print(f"  旧结果(174/130/0.5/2.0)在方案B下: {cr3['shielding_s']:.3f}s")
    print(f"  方案B真正最优: {correct_opt:.3f}s")
    print(f"  旧→新偏差: {bias_old_to_correct:+.3f}s")

    # ====== 阶段6: 结论 ======
    print("\n--- 结论 ---")
    search_strategy_consistent = abs(grid_best - multi_best) < 0.1
    print(f"  搜索策略一致性: {'一致' if search_strategy_consistent else '不一致'} "
          f"(网格={grid_best:.3f}s, 多起点={multi_best:.3f}s)")

    scheme_diff = abs(best_A['shielding'] - best_B['shielding'])
    print(f"  运动学方案差异: {scheme_diff:.3f}s")
    print(f"  → {'差异显著，方案选择对Q2有重大影响' if scheme_diff > 1.0 else '差异有限，但参数策略完全不同'}")

    all_results['conclusions'] = {
        'search_strategy_consistent': search_strategy_consistent,
        'scheme_A_opt': best_A['shielding'],
        'scheme_B_opt': best_B['shielding'],
        'scheme_diff_s': round(scheme_diff, 3),
        'grid_vs_multistart_diff_s': round(grid_best - multi_best, 3),
        'recommendation': '方案B为正确模型，方案A最优参数不可直接迁移到方案B',
    }

    # 保存
    out_path = os.path.join(OUTPUT_DIR, 'compare_q2_enhanced.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存: {out_path}")

    return all_results


if __name__ == '__main__':
    main()
