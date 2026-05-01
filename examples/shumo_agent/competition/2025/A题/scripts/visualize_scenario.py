"""
3D 可视化脚本：绘制 A 题场景
包括导弹轨迹、无人机轨迹、烟幕云团、目标和视线
"""

import sys
import os
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_model import (
    direction_vector, bomb_trajectory, missile_trajectory,
    SMOKE_SINK_SPEED, SMOKE_EFFECTIVE_RADIUS, SMOKE_EFFECTIVE_DURATION,
    TARGET_CENTER, TARGET_HEIGHT, TARGET_RADIUS, DECOY_ORIGIN,
    MISSILE_POSITIONS, DRONE_POSITIONS, MISSILE_SPEED, G
)

import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams['font.family'] = 'Noto Sans SC'
matplotlib.rcParams['axes.unicode_minus'] = False
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from matplotlib.patches import FancyArrowPatch
from mpl_toolkits.mplot3d import proj3d


class Arrow3D(FancyArrowPatch):
    """3D arrow patch"""
    def __init__(self, xs, ys, zs, *args, **kwargs):
        super().__init__((0, 0), (0, 0), *args, **kwargs)
        self._verts3d = xs, ys, zs

    def do_3d_projection(self):
        xs3d, ys3d, zs3d = self._verts3d
        xs, ys, zs = proj3d.proj_transform(xs3d, ys3d, zs3d, self.axes.M)
        self.set_positions((xs[0], ys[0]), (xs[1], ys[1]))
        return min(zs)


def plot_cylinder(ax, center, radius, height, color='blue', alpha=0.15, label=None):
    """绘制圆柱体目标"""
    z = np.linspace(0, height, 20)
    theta = np.linspace(0, 2*math.pi, 40)
    theta_grid, z_grid = np.meshgrid(theta, z)
    x_grid = center[0] + radius * np.cos(theta_grid)
    y_grid = center[1] + radius * np.sin(theta_grid)
    z_grid = center[2] + z_grid
    ax.plot_surface(x_grid, y_grid, z_grid, color=color, alpha=alpha)


def plot_scene_q1(ax):
    """绘制 Q1 场景"""
    # 目标
    plot_cylinder(ax, TARGET_CENTER, TARGET_RADIUS, TARGET_HEIGHT,
                  color='green', alpha=0.15)
    ax.scatter(*TARGET_CENTER, color='green', s=50, marker='o', label='真目标')
    ax.scatter(*DECOY_ORIGIN, color='red', s=80, marker='x', label='假目标')

    # 导弹初始位置和轨迹
    for name, pos in MISSILE_POSITIONS.items():
        ax.scatter(*pos, color='red', s=60, marker='^', label=f'{name}')
        # 轨迹
        m_dir = (DECOY_ORIGIN - pos) / np.linalg.norm(DECOY_ORIGIN - pos)
        end = pos + m_dir * np.linalg.norm(DECOY_ORIGIN - pos)
        ts = np.linspace(0, 1, 100)
        traj = np.array([pos + m_dir * t * np.linalg.norm(DECOY_ORIGIN - pos) for t in ts])
        ax.plot(traj[:, 0], traj[:, 1], traj[:, 2], 'r--', alpha=0.5, linewidth=1)

    # 无人机
    for name, pos in DRONE_POSITIONS.items():
        ax.scatter(*pos, color='blue', s=40, marker='s', label=f'{name}')


def plot_q2_solution(ax, q2_params):
    """绘制 Q2 优化解的场景"""
    angle = q2_params['optimal']['flight_angle_deg']
    speed = q2_params['optimal']['flight_speed_m_s']
    deploy = q2_params['optimal']['deploy_delay_s']
    burst = q2_params['optimal']['burst_delay_s']
    drop_pos = np.array(q2_params['optimal']['drop_pos'])
    burst_pos = np.array(q2_params['optimal']['burst_pos'])
    shielding = q2_params['optimal']['effective_shielding_s']

    # 无人机飞行路径
    drone_start = DRONE_POSITIONS['FY1'].copy()
    direction = direction_vector(angle)
    flight_end = drone_start.copy()
    flight_end[:2] += direction[:2] * speed * deploy
    ax.plot([drone_start[0], flight_end[0]],
            [drone_start[1], flight_end[1]],
            [drone_start[2], flight_end[2]],
            'b-', linewidth=2, label='FY1 飞行路径')

    # 投放点
    ax.scatter(*drop_pos, color='purple', s=80, marker='D', label='投放点')

    # 炸弹自由落体轨迹
    bomb_t = np.linspace(0, 1, 20)
    bomb_traj = np.array([drop_pos.copy() for _ in bomb_t])
    bomb_traj[:, 2] -= 0.5 * G * (burst * bomb_t) ** 2 / (burst if burst > 0 else 1)
    ax.plot(bomb_traj[:, 0], bomb_traj[:, 1], bomb_traj[:, 2],
            'purple', linestyle=':', alpha=0.7, label='炸弹下落轨迹')

    # 起爆点（烟幕中心）
    ax.scatter(*burst_pos, color='orange', s=120, marker='*', label='起爆点(烟幕中心)')

    # 烟幕云团（有效半径）
    theta, phi = np.meshgrid(np.linspace(0, 2*math.pi, 20),
                              np.linspace(0, math.pi, 20))
    x_s = burst_pos[0] + SMOKE_EFFECTIVE_RADIUS * np.sin(phi) * np.cos(theta)
    y_s = burst_pos[1] + SMOKE_EFFECTIVE_RADIUS * np.sin(phi) * np.sin(theta)
    z_s = burst_pos[2] + SMOKE_EFFECTIVE_RADIUS * np.cos(phi)
    ax.plot_surface(x_s, y_s, z_s, color='orange', alpha=0.15)

    # 烟幕下沉轨迹
    sink_t = np.linspace(0, SMOKE_EFFECTIVE_DURATION, 30)
    sink_traj = np.array([burst_pos.copy() for _ in sink_t])
    sink_traj[:, 2] -= SMOKE_SINK_SPEED * sink_t
    ax.plot(sink_traj[:, 0], sink_traj[:, 1], sink_traj[:, 2],
            'orange', linestyle='--', alpha=0.5, label='烟幕下沉轨迹')

    # 导弹在起爆时刻的位置
    missile_dir, _ = missile_trajectory(MISSILE_POSITIONS['M1'])
    burst_time = deploy + burst
    m_burst = MISSILE_POSITIONS['M1'] + missile_dir * MISSILE_SPEED * burst_time
    ax.scatter(*m_burst, color='darkred', s=60, marker='^', label=f'M1 @起爆时刻')

    # 标注
    ax.text(0, 0, -200, f'有效遮蔽: {shielding:.2f}s',
            fontsize=12, color='black', fontweight='bold')


def create_visualization(q2_result_path=None):
    fig = plt.figure(figsize=(14, 10))
    ax = fig.add_subplot(111, projection='3d')

    # 绘制基础场景
    plot_scene_q1(ax)

    # 绘制 Q2 最优解
    if q2_result_path and os.path.exists(q2_result_path):
        import json
        with open(q2_result_path, 'r', encoding='utf-8') as f:
            q2_params = json.load(f)
        plot_q2_solution(ax, q2_params)

    # 等比例坐标
    max_range = 21000
    ax.set_xlim(-500, 21000)
    ax.set_ylim(-3000, 3000)
    ax.set_zlim(-500, 2500)

    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)')
    ax.set_zlabel('Z (m)')
    ax.set_title('2025 CUMCM A题 - 烟幕干扰弹投放策略 3D场景', fontsize=14)

    # 图例（去重）
    handles, labels = ax.get_legend_handles_labels()
    unique = dict(zip(labels, handles))
    ax.legend(unique.values(), unique.keys(), loc='upper right', fontsize=9)

    # 保存
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'figures')
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, 'q2_scene_3d.png')
    plt.savefig(path, dpi=150, bbox_inches='tight')
    print(f"3D 场景图保存到: {path}")

    plt.close()


def create_q1_q2_comparison():
    """创建 Q1 vs Q2 对比可视化"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

    # === Q1 场景 ===
    q2_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'q2_results.json')

    # 时间轴对比
    # Q1: 烟幕有效时段 5.1~25.1s, 遮蔽 0s
    # Q2: 烟幕有效时段 2.5~22.5s, 遮蔽 4.9s
    labels = ['Q1\n(给定参数)', 'Q2\n(最优参数)']
    shield_times = [0.0, 4.9]

    bars = ax1.bar(labels, shield_times, color=['lightcoral', 'lightgreen'], width=0.4)
    ax1.set_ylabel('有效遮蔽时长 (s)')
    ax1.set_title('有效遮蔽时长对比')
    for bar, val in zip(bars, shield_times):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                f'{val:.2f}s', ha='center', fontweight='bold')

    # 参数对比表
    params = ['飞行方向角', '飞行速度', '投放延时', '起爆延时']
    q1_vals = [180.0, 120.0, 1.5, 3.6]
    q2_vals = [174.0, 130.0, 0.5, 2.0]

    x = np.arange(len(params))
    width = 0.35
    bars1 = ax2.bar(x - width/2, q1_vals, width, label='Q1 (给定)', color='lightcoral')
    bars2 = ax2.bar(x + width/2, q2_vals, width, label='Q2 (最优)', color='lightgreen')

    ax2.set_ylabel('参数值')
    ax2.set_title('Q1 vs Q2 参数对比')
    ax2.set_xticks(x)
    ax2.set_xticklabels(params)
    ax2.legend()

    for bar in bars1:
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                f'{bar.get_height():.1f}', ha='center', fontsize=8)
    for bar in bars2:
        ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                f'{bar.get_height():.1f}', ha='center', fontsize=8)

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'figures')
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, 'q1_q2_comparison.png')
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches='tight')
    print(f"Q1/Q2 对比图保存到: {path}")
    plt.close()


def create_shielding_timeline():
    """绘制遮蔽时间轴"""
    import json
    q2_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'q2_results.json')

    fig, ax = plt.subplots(figsize=(12, 4))

    # 导弹飞行时间轴
    missile_flight = 67.0  # M1 飞行总时间
    ax.barh(0, missile_flight, left=0, height=0.3, color='lightgray',
            edgecolor='gray', label='M1 飞行全程')

    # Q1 烟幕有效时段
    q1_start = 5.1
    q1_end = 25.1
    ax.barh(1, 20, left=q1_start, height=0.3, color='lightcoral',
            edgecolor='red', label='Q1 烟幕有效 (遮蔽0s)')

    # Q2 烟幕有效时段
    q2_start = 2.5
    q2_end = 22.5
    ax.barh(2, 20, left=q2_start, height=0.3, color='lightgreen',
            edgecolor='green', label='Q2 烟幕有效 (遮蔽4.9s)')

    # Q2 遮蔽时段（示意）
    ax.barh(2, 4.9, left=2.5, height=0.3, color='darkgreen', alpha=0.7,
            label='Q2 实际遮蔽')

    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(['M1 飞行', 'Q1 烟幕', 'Q2 烟幕'])
    ax.set_xlabel('时间 (s)')
    ax.set_title('遮蔽时间轴对比')
    ax.legend(loc='lower right', fontsize=8)
    ax.grid(axis='x', alpha=0.3)

    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'figures')
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, 'shielding_timeline.png')
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches='tight')
    print(f"遮蔽时间轴保存到: {path}")
    plt.close()


if __name__ == '__main__':
    q2_path = os.path.join(os.path.dirname(__file__), '..', 'outputs', 'q2_results.json')

    print("生成 3D 场景图...")
    create_visualization(q2_path)

    print("生成 Q1/Q2 对比图...")
    create_q1_q2_comparison()

    print("生成遮蔽时间轴...")
    create_shielding_timeline()

    print("全部可视化完成!")
