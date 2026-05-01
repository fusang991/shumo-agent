"""
A题 物理模型库
烟幕干扰弹投放策略 - 运动学、烟幕遮蔽、导弹轨迹等核心模型
"""

import math
import numpy as np

# ========== 物理常量 ==========
G = 9.8  # 重力加速度 (m/s^2)

# ========== 问题场景参数 ==========
TARGET_RADIUS = 7.0      # 真目标半径 (m)
TARGET_HEIGHT = 10.0     # 真目标高度 (m)
TARGET_CENTER = np.array([0.0, 200.0, 0.0])  # 真目标下底面圆心

MISSILE_SPEED = 300.0    # 导弹飞行速度 (m/s)
DECOY_ORIGIN = np.array([0.0, 0.0, 0.0])     # 假目标（坐标原点）

SMOKE_SINK_SPEED = 3.0   # 烟幕云团下沉速度 (m/s)
SMOKE_EFFECTIVE_RADIUS = 10.0  # 烟幕有效遮蔽半径 (m)
SMOKE_EFFECTIVE_DURATION = 20.0  # 单枚烟幕有效遮蔽时长 (s)

DRONE_SPEED_MIN = 70.0   # 无人机最小速度 (m/s)
DRONE_SPEED_MAX = 140.0  # 无人机最大速度 (m/s)
DRONE_MIN_INTERVAL = 1.0  # 同机投弹最小间隔 (s)

# 初始位置
MISSILE_POSITIONS = {
    'M1': np.array([20000.0, 0.0, 2000.0]),
    'M2': np.array([19000.0, 600.0, 2100.0]),
    'M3': np.array([18000.0, -600.0, 1900.0]),
}

DRONE_POSITIONS = {
    'FY1': np.array([17800.0, 0.0, 1800.0]),
    'FY2': np.array([12000.0, 1400.0, 1400.0]),
    'FY3': np.array([6000.0, -3000.0, 700.0]),
    'FY4': np.array([11000.0, 2000.0, 1800.0]),
    'FY5': np.array([13000.0, -2000.0, 1300.0]),
}


def direction_vector(angle_deg):
    """
    根据角度（以x轴正向为0°，逆时针为正）计算水平方向单位向量
    """
    rad = math.radians(angle_deg)
    return np.array([math.cos(rad), math.sin(rad), 0.0])


def missile_trajectory(missile_pos, missile_speed=MISSILE_SPEED, target_pos=TARGET_CENTER):
    """
    计算导弹轨迹参数。
    导弹沿直线指向假目标(0,0,0)，但由于真目标在(0,200,0)，
    需要判断导弹视线是否被烟幕遮挡。

    返回: (方向向量, 速度向量)
    """
    # 导弹瞄准假目标（原点）
    direction = DECOY_ORIGIN - missile_pos
    dist = np.linalg.norm(direction)
    if dist < 1e-10:
        return np.zeros(3), np.zeros(3)
    direction = direction / dist
    velocity = direction * missile_speed
    return direction, velocity


def bomb_trajectory(drop_pos, detonate_time, g=G):
    """
    计算烟幕干扰弹在重力作用下的运动轨迹。
    假设脱离无人机时初速度为0（相对无人机），
    炸弹从投放点自由落体。

    参数:
        drop_pos: 投放点坐标 (x, y, z)
        detonate_time: 起爆时间 (从投放开始计时)
        g: 重力加速度

    返回:
        起爆点坐标 (x, y, z)
    """
    x, y, z = drop_pos
    # 自由落体：z = z0 - 0.5 * g * t^2
    z_burst = z - 0.5 * g * detonate_time**2
    # 水平方向无偏移（假设无风、炸弹相对无人机静止投放）
    return np.array([x, y, max(z_burst, 0.0)])


def bomb_trajectory_with_drone(drone_pos, drone_angle_deg, drone_speed,
                                deploy_delay, detonate_delay):
    """
    完整计算：无人机运动 + 炸弹投放 + 自由落体 + 起爆。

    参数:
        drone_pos: 受领任务时无人机位置
        drone_angle_deg: 无人机飞行方向（度）
        drone_speed: 无人机速度 (m/s)
        deploy_delay: 受领任务到投放的时间 (s)
        detonate_delay: 投放到起爆的时间 (s)

    返回:
        drop_pos: 投放点坐标
        burst_pos: 起爆点坐标
    """
    direction = direction_vector(drone_angle_deg)
    # 无人机在 deploy_delay 时间内飞行的距离
    flight_dist = drone_speed * deploy_delay
    offset = direction * flight_dist
    # 投放点 = 初始位置 + 飞行偏移（保持原高度）
    drop_pos = drone_pos.copy()
    drop_pos[:2] += offset[:2]
    # 计算起爆点（考虑炸弹从投放点自由落体）
    burst_pos = bomb_trajectory(drop_pos, detonate_delay)
    return drop_pos, burst_pos


def smoke_cloud_evolution(burst_pos, burst_time, t):
    """
    烟幕云团演化模型。

    参数:
        burst_pos: 起爆点坐标
        burst_time: 起爆时刻（从任务开始计时）
        t: 当前时刻（从任务开始计时）

    返回:
        center: 云团中心位置
        effective: 是否有效（起爆后20s内）
    """
    elapsed = t - burst_time
    if elapsed < 0:
        return burst_pos.copy(), False

    effective = elapsed <= SMOKE_EFFECTIVE_DURATION
    # 云团匀速下沉
    center = burst_pos.copy()
    center[2] -= SMOKE_SINK_SPEED * elapsed
    return center, effective


def line_of_sight_shielded(missile_pos, target_point, smoke_centers, smoke_times,
                            current_time):
    """
    判断导弹视线是否被任意烟幕云团遮蔽。

    导弹看向假目标(origin)，但真目标在 (0,200,0)。
    烟幕云团视为半径为 SMOKE_EFFECTIVE_RADIUS 的球体。

    参数:
        missile_pos: 导弹当前位置
        target_point: 目标点（真目标上某点）
        smoke_centers: 各烟幕云团中心位置列表
        smoke_times: 各烟幕云团起爆时间列表
        current_time: 当前时刻

    返回:
        shielded: 是否被遮蔽
        shielding_cloud_index: 遮蔽的云团索引（-1表示无）
    """
    los_dir = target_point - missile_pos
    los_len = np.linalg.norm(los_dir)
    if los_len < 1e-10:
        return False, -1
    los_dir = los_dir / los_len

    for i, (center, burst_time) in enumerate(zip(smoke_centers, smoke_times)):
        # 检查当前时刻烟幕是否有效
        elapsed = current_time - burst_time
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue

        # 烟幕球心位置（考虑下沉）
        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        # 计算导弹到烟幕球心的向量在视线方向上的投影
        oc = smoke_pos - missile_pos
        proj_len = np.dot(oc, los_dir)

        if proj_len < 0 or proj_len > los_len:
            continue  # 球心在视线范围外

        # 垂线距离
        perp_dist = np.linalg.norm(oc - proj_len * los_dir)
        if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
            return True, i

    return False, -1


def target_shielded_by_line(missile_pos, target_center, smoke_centers,
                             smoke_times, current_time):
    """
    检查真目标是否被烟幕遮蔽。
    沿导弹-目标方向对圆柱体目标进行多点采样检查。

    参数:
        missile_pos: 导弹当前位置
        target_center: 真目标下底面中心
        smoke_centers: 烟幕云团中心列表
        smoke_times: 起爆时间列表
        current_time: 当前时刻

    返回:
        shielded: 是否被遮蔽
    """
    # 对圆柱体目标进行多点采样
    # 底圆上的点 + 顶圆上的点 + 中心轴上的点
    h = TARGET_HEIGHT
    r = TARGET_RADIUS

    # 底面中心
    bottom = target_center
    # 顶面中心
    top = target_center + np.array([0.0, 0.0, h])

    # 检查这些点是否有任何一个被遮蔽
    check_points = [bottom, top]

    # 添加底面和顶面边缘的8个采样点
    for theta in np.linspace(0, 2*math.pi, 9)[:-1]:
        dx = r * math.cos(theta)
        dy = r * math.sin(theta)
        check_points.append(bottom + np.array([dx, dy, 0.0]))
        check_points.append(top + np.array([dx, dy, 0.0]))

    for pt in check_points:
        shielded, _ = line_of_sight_shielded(
            missile_pos, pt, smoke_centers, smoke_times, current_time
        )
        if shielded:
            return True

    return False


def compute_shielding_duration(missile_start_pos, missile_speed,
                                smoke_burst_positions, smoke_burst_times,
                                target_center=TARGET_CENTER):
    """
    计算在整个导弹飞行过程中，真目标被烟幕有效遮蔽的总时长。

    参数:
        missile_start_pos: 导弹初始位置
        missile_speed: 导弹速度 (300 m/s)
        smoke_burst_positions: 各烟幕起爆点列表
        smoke_burst_times: 各烟幕起爆时刻列表（从任务开始）
        target_center: 真目标中心

    返回:
        total_shielded_time: 总有效遮蔽时长 (s)
    """
    # 导弹飞行总时间（到假目标）
    dist_to_decoy = np.linalg.norm(missile_start_pos - DECOY_ORIGIN)
    total_flight_time = dist_to_decoy / missile_speed

    # 导弹方向
    missile_dir = (DECOY_ORIGIN - missile_start_pos) / dist_to_decoy

    # 时间分辨率
    dt = 0.05
    t = 0.0
    shielded_start = None
    total_shielded = 0.0

    while t <= total_flight_time:
        missile_pos = missile_start_pos + missile_dir * missile_speed * t

        shielded = target_shielded_by_line(
            missile_pos, target_center,
            smoke_burst_positions, smoke_burst_times, t
        )

        if shielded and shielded_start is None:
            shielded_start = t
        elif not shielded and shielded_start is not None:
            total_shielded += t - shielded_start
            shielded_start = None

        t += dt

    # 处理最后仍被遮蔽的情况
    if shielded_start is not None:
        total_shielded += total_flight_time - shielded_start

    return total_shielded
