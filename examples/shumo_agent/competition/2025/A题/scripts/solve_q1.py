"""
问题 1 求解器：给定参数下的有效遮蔽时长计算

场景：
  FY1 以 120 m/s 朝向假目标方向飞行
  受领任务 1.5 s 后投放 1 枚烟幕干扰弹
  间隔 3.6 s 后起爆（即投弹后 3.6 s 起爆）
  目标：M1

需要计算：
  1. 无人机飞行方向（朝向假目标 = 从 FY1 指向原点）
  2. 投放点位置（无人机飞行 1.5s 后的位置）
  3. 起爆点位置（投放后自由落体 3.6s）
  4. 烟幕云团下沉轨迹
  5. M1 导弹飞行轨迹
  6. 视线遮蔽条件 → 有效遮蔽时长
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_model import (
    direction_vector, bomb_trajectory_with_drone,
    missile_trajectory, compute_shielding_duration,
    MISSILE_POSITIONS, DRONE_POSITIONS, DECOY_ORIGIN,
    SMOKE_EFFECTIVE_DURATION
)


def solve_q1():
    """
    求解问题 1。

    Returns:
        dict: 包含所有计算结果
    """
    # ========== 给定参数 ==========
    drone = 'FY1'
    target = 'M1'
    drone_speed = 120.0  # m/s
    task_to_deploy = 1.5  # 受领任务到投放的时间 (s)
    deploy_to_burst = 3.6  # 投放到起爆的时间 (s)

    drone_pos = DRONE_POSITIONS[drone].copy()
    missile_pos = MISSILE_POSITIONS[target].copy()

    # ========== 计算无人机飞行方向 ==========
    # "朝向假目标方向" = 从 FY1 指向原点 (0,0,0)
    direction = DECOY_ORIGIN - drone_pos
    angle_rad = math.atan2(direction[1], direction[0])
    angle_deg = math.degrees(angle_rad) % 360

    print(f"无人机 {drone} 初始位置: {drone_pos}")
    print(f"假目标方向角: {angle_deg:.2f}°")

    # ========== 计算投放点和起爆点 ==========
    drop_pos, burst_pos = bomb_trajectory_with_drone(
        drone_pos, angle_deg, drone_speed,
        task_to_deploy, deploy_to_burst
    )

    print(f"投放点: ({drop_pos[0]:.2f}, {drop_pos[1]:.2f}, {drop_pos[2]:.2f})")
    print(f"起爆点: ({burst_pos[0]:.2f}, {burst_pos[1]:.2f}, {burst_pos[2]:.2f})")

    # ========== 验证物理合理性 ==========
    # 投放高度
    drop_height = drop_pos[2]
    burst_height = burst_pos[2]
    if burst_height < 0:
        print(f"[警告] 起爆点高度 {burst_height:.2f}m < 0，可能已撞击地面")
    print(f"投放高度: {drop_height:.2f}m, 起爆高度: {burst_height:.2f}m")
    print(f"炸弹垂直下落距离: {drop_height - burst_height:.2f}m")

    # ========== 计算有效遮蔽时长 ==========
    burst_time = task_to_deploy + deploy_to_burst  # 从任务开始计时的起爆时刻

    total_shielded = compute_shielding_duration(
        missile_start_pos=missile_pos,
        missile_speed=300.0,
        smoke_burst_positions=[burst_pos],
        smoke_burst_times=[burst_time]
    )

    print(f"\n起爆时刻（从任务开始）: {burst_time:.1f}s")
    print(f"有效遮蔽时长: {total_shielded:.2f}s")

    # 导弹飞抵时间
    dist_to_decoy = np.linalg.norm(missile_pos - DECOY_ORIGIN)
    missile_flight_time = dist_to_decoy / 300.0
    print(f"M1 导弹飞行总时间: {missile_flight_time:.2f}s")
    print(f"烟幕有效时段: {burst_time:.1f}s ~ {burst_time + SMOKE_EFFECTIVE_DURATION:.1f}s")

    # 检验烟幕是否在导弹到达前起爆
    if burst_time > missile_flight_time:
        print("[警告] 烟幕起爆时导弹已飞过，遮蔽无效！")

    results = {
        'problem': 1,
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

    return results


def main():
    results = solve_q1()

    print("\n" + "="*60)
    print("问题 1 计算结果摘要")
    print("="*60)
    print(f"  无人机: {results['drone']} → 目标: {results['target']}")
    print(f"  飞行方向: {results['drone_angle_deg']}°")
    print(f"  飞行速度: {results['drone_speed']} m/s")
    print(f"  投放点: ({results['drop_pos'][0]}, {results['drop_pos'][1]}, {results['drop_pos'][2]})")
    print(f"  起爆点: ({results['burst_pos'][0]}, {results['burst_pos'][1]}, {results['burst_pos'][2]})")
    print(f"  起爆时刻: {results['burst_time']}s")
    print(f"  有效遮蔽时长: {results['effective_shielding_time']}s")
    print("="*60)

    # 保存结果
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    result_path = os.path.join(output_dir, 'q1_results.json')
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n结果已保存到: {result_path}")


if __name__ == '__main__':
    main()
