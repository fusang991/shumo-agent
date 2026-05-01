"""
问题 2 求解器：优化 FY1 飞行方向/速度/投放点/起爆点

问题 2 目标：确定 FY1 的飞行方向、飞行速度、烟幕干扰弹投放点、起爆点，
使得对 M1 的有效遮蔽时间尽可能长。

约束：
  - 飞行速度: 70 ~ 140 m/s
  - 投放间隔 ≥ 1s（但本问题仅1枚弹，不激活此约束）
  - 起爆点高度 ≥ 0m（不可在地下）
  - 飞行方向一经确定不再调整
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_model import (
    bomb_trajectory_with_drone, compute_shielding_duration,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    DRONE_SPEED_MIN, DRONE_SPEED_MAX, TARGET_CENTER, G
)


def objective(angle_deg, speed, deploy_delay, burst_delay,
              drone_pos, missile_pos, verbose=False):
    """
    计算给定参数下的有效遮蔽时长（目标函数）

    返回:
        shielding_time, drop_pos, burst_pos
    """
    drop_pos, burst_pos = bomb_trajectory_with_drone(
        drone_pos, angle_deg, speed, deploy_delay, burst_delay
    )

    # 约束：起爆高度 ≥ 0
    if burst_pos[2] < 0:
        if verbose:
            print(f"   [约束违反] 起爆高度 {burst_pos[2]:.1f}m < 0")
        return 0.0, drop_pos, burst_pos

    burst_time = deploy_delay + burst_delay

    shielding = compute_shielding_duration(
        missile_start_pos=missile_pos,
        missile_speed=300.0,
        smoke_burst_positions=[burst_pos],
        smoke_burst_times=[burst_time],
        target_center=TARGET_CENTER
    )

    return shielding, drop_pos, burst_pos


def grid_search_q2():
    """
    对 Q2 进行参数网格扫描，寻找最优参数组合。

    搜索空间:
      - 角度: 0~360°, 步长 5°
      - 速度: 70~140 m/s, 步长 5 m/s
      - 投放延时: 0~10s, 步长 0.5s
      - 起爆延时: 1~20s, 步长 0.5s

    总组合数: 73 × 15 × 21 × 39 ≈ 897,000 (太多)
    先做粗扫描再精细扫描。
    """
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']

    print("=" * 70)
    print("Q2 网格搜索（第一阶段：粗扫）")
    print("=" * 70)

    # === 第一阶段：粗扫 ===
    best = {
        'shielding': 0.0,
        'angle': 0.0,
        'speed': 0.0,
        'deploy_delay': 0.0,
        'burst_delay': 0.0,
        'drop_pos': None,
        'burst_pos': None,
    }

    angle_range = np.arange(0, 360, 10)
    speed_range = np.arange(70, 145, 10)
    deploy_range = np.arange(0, 11, 2)
    burst_range = np.arange(2, 21, 2)

    total = len(angle_range) * len(speed_range) * len(deploy_range) * len(burst_range)
    count = 0

    print(f"搜索空间: {len(angle_range)}角度 × {len(speed_range)}速度 × "
          f"{len(deploy_range)}投放延时 × {len(burst_range)}起爆延时 = {total} 组合")

    results_cache = []

    for angle in angle_range:
        for speed in speed_range:
            for deploy in deploy_range:
                for burst in burst_range:
                    shield, drop_p, burst_p = objective(
                        angle, speed, deploy, burst,
                        drone_pos, missile_pos
                    )
                    count += 1

                    if shield > 0:
                        results_cache.append({
                            'angle': angle,
                            'speed': speed,
                            'deploy_delay': deploy,
                            'burst_delay': burst,
                            'shielding': round(shield, 3),
                            'drop_pos': drop_p.tolist(),
                            'burst_pos': burst_p.tolist(),
                        })

                    if shield > best['shielding']:
                        best = {
                            'shielding': shield,
                            'angle': angle,
                            'speed': speed,
                            'deploy_delay': deploy,
                            'burst_delay': burst,
                            'drop_pos': drop_p.tolist(),
                            'burst_pos': burst_p.tolist(),
                        }

    print(f"\n粗扫描完成: {count} 组合, {len(results_cache)} 个有遮蔽效果")
    print(f"最优（粗扫）:")
    print(f"  角度: {best['angle']:.0f}°")
    print(f"  速度: {best['speed']:.0f} m/s")
    print(f"  投放延时: {best['deploy_delay']:.1f}s")
    print(f"  起爆延时: {best['burst_delay']:.1f}s")
    print(f"  有效遮蔽: {best['shielding']:.3f}s")
    print(f"  投放点: {best['drop_pos']}")
    print(f"  起爆点: {best['burst_pos']}")

    # === 第二阶段：在最优附近精细扫描 ===
    if best['shielding'] > 0:
        print(f"\n{'='*70}")
        print(f"第二阶段：精细扫描（围绕最优区域）")
        print(f"{'='*70}")

        fine_angle = np.linspace(max(0, best['angle']-15), min(360, best['angle']+15), 31)
        fine_speed = np.linspace(max(70, best['speed']-10), min(140, best['speed']+10), 11)
        fine_deploy = np.linspace(max(0, best['deploy_delay']-2), best['deploy_delay']+2, 9)
        fine_burst = np.linspace(max(1, best['burst_delay']-3), best['burst_delay']+3, 13)

        for angle in fine_angle:
            for speed in fine_speed:
                for deploy in fine_deploy:
                    for burst in fine_burst:
                        shield, drop_p, burst_p = objective(
                            angle, speed, deploy, burst,
                            drone_pos, missile_pos
                        )
                        if shield > best['shielding']:
                            best = {
                                'shielding': shield,
                                'angle': angle,
                                'speed': speed,
                                'deploy_delay': deploy,
                                'burst_delay': burst,
                                'drop_pos': drop_p.tolist(),
                                'burst_pos': burst_p.tolist(),
                            }

    return best, results_cache


def main():
    best, all_results = grid_search_q2()

    print(f"\n{'='*70}")
    print("Q2 最终优化结果")
    print(f"{'='*70}")
    print(f"  飞行方向角:   {best['angle']:.2f}°")
    print(f"  飞行速度:     {best['speed']:.2f} m/s")
    print(f"  投放延时:     {best['deploy_delay']:.2f}s")
    print(f"  起爆延时:     {best['burst_delay']:.2f}s")
    print(f"  投放点:       ({best['drop_pos'][0]:.2f}, {best['drop_pos'][1]:.2f}, {best['drop_pos'][2]:.2f})")
    print(f"  起爆点:       ({best['burst_pos'][0]:.2f}, {best['burst_pos'][1]:.2f}, {best['burst_pos'][2]:.2f})")
    print(f"  有效遮蔽时长: {best['shielding']:.2f}s")
    print(f"{'='*70}")

    # 保存结果
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    q2_path = os.path.join(output_dir, 'q2_results.json')
    with open(q2_path, 'w', encoding='utf-8') as f:
        json.dump({
            'problem': 2,
            'drone': 'FY1',
            'target': 'M1',
            'optimal': {
                'flight_angle_deg': round(best['angle'], 2),
                'flight_speed': round(best['speed'], 2),
                'deploy_delay_s': round(best['deploy_delay'], 2),
                'burst_delay_s': round(best['burst_delay'], 2),
                'drop_pos': [round(x, 2) for x in best['drop_pos']],
                'burst_pos': [round(x, 2) for x in best['burst_pos']],
                'effective_shielding_s': round(best['shielding'], 2),
            }
        }, f, ensure_ascii=False, indent=2)

    # 保存所有有效结果的摘要
    if all_results:
        summary_path = os.path.join(output_dir, 'q2_scan_summary.json')
        # 仅保存前500个最好的结果
        all_results.sort(key=lambda x: x['shielding'], reverse=True)
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(all_results[:500], f, ensure_ascii=False, indent=2)
        print(f"\n有效结果摘要已保存（前500个）: {summary_path}")


if __name__ == '__main__':
    main()
