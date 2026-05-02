"""
模型选择实验 — 物理模型库（多方案并行）
2025 CUMCM A题

包含所有待比较的物理模型变体，供模型选择实验使用。
原始模型见 ../physics_model.py（保持不变）
"""
import math
import numpy as np

# ========== 物理常量 ==========
G = 9.8
MISSILE_SPEED = 300.0
SMOKE_SINK_SPEED = 3.0
SMOKE_EFFECTIVE_RADIUS = 10.0
SMOKE_EFFECTIVE_DURATION = 20.0

TARGET_RADIUS = 7.0
TARGET_HEIGHT = 10.0
TARGET_CENTER = np.array([0.0, 200.0, 0.0])
DECOY_ORIGIN = np.array([0.0, 0.0, 0.0])

DRONE_SPEED_MIN = 70.0
DRONE_SPEED_MAX = 140.0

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
    """水平方向单位向量（x轴正向为0°，逆时针为正）"""
    rad = math.radians(angle_deg)
    return np.array([math.cos(rad), math.sin(rad), 0.0])


# ========== 运动学方案 ==========

def bomb_burst_scheme_A(drop_pos, detonate_time):
    """
    方案A: 自由落体（炸弹无水平速度）
    炸弹从投放点竖直自由落体
    """
    x, y, z = drop_pos
    z_burst = z - 0.5 * G * detonate_time ** 2
    return np.array([x, y, max(z_burst, 0.0)])


def bomb_burst_scheme_B(drop_pos, drone_angle_deg, drone_speed, detonate_time):
    """
    方案B: 继承水平速度（物理正确）
    炸弹保持投放瞬间无人机的水平速度，同时竖直自由落体
    """
    direction = direction_vector(drone_angle_deg)
    x, y, z = drop_pos
    horiz_offset = direction * drone_speed * detonate_time
    z_burst = z - 0.5 * G * detonate_time ** 2
    return np.array([x + horiz_offset[0], y + horiz_offset[1], max(z_burst, 0.0)])


def bomb_burst_scheme_C(drop_pos, drone_angle_deg, drone_speed, detonate_time, k_drag=0.001):
    """
    方案C: 继承水平速度 + 空气阻力（研究用）
    水平方向受简单线性阻力衰减
    """
    direction = direction_vector(drone_angle_deg)
    x, y, z = drop_pos

    # 水平速度随阻力指数衰减: v(t) = v0 * exp(-k*t)
    # 水平位移: ∫v0*exp(-k*t)dt = v0/k * (1 - exp(-k*t))
    v0 = drone_speed
    if k_drag > 1e-10:
        horiz_dist = v0 / k_drag * (1.0 - math.exp(-k_drag * detonate_time))
    else:
        horiz_dist = v0 * detonate_time

    horiz_offset = direction * horiz_dist
    z_burst = z - 0.5 * G * detonate_time ** 2
    return np.array([x + horiz_offset[0], y + horiz_offset[1], max(z_burst, 0.0)])


# ========== 遮蔽判据方案 ==========

def occlusion_scheme_A(missile_pos, smoke_centers, smoke_times, current_time, target_points):
    """
    方案A: 任意采样点被遮蔽（当前实现）
    目标上任何采样点被任一有效烟幕遮蔽即返回True
    """
    for center, burst_time in zip(smoke_centers, smoke_times):
        elapsed = current_time - burst_time
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue

        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        for pt in target_points:
            los_dir = pt - missile_pos
            los_len = np.linalg.norm(los_dir)
            if los_len < 1e-10:
                continue
            los_dir = los_dir / los_len

            oc = smoke_pos - missile_pos
            proj_len = np.dot(oc, los_dir)

            if proj_len < 0 or proj_len > los_len:
                continue

            perp_dist = np.linalg.norm(oc - proj_len * los_dir)
            if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
                return True, center, burst_time

    return False, None, None


def occlusion_scheme_B(missile_pos, smoke_centers, smoke_times, current_time, target_points):
    """
    方案B: 关键点必须被遮蔽
    要求目标底面中心(0,200,0)和顶面中心(0,200,10)同时被遮蔽
    """
    key_points = [
        TARGET_CENTER,  # 底面中心
        TARGET_CENTER + np.array([0.0, 0.0, TARGET_HEIGHT]),  # 顶面中心
    ]

    for center, burst_time in zip(smoke_centers, smoke_times):
        elapsed = current_time - burst_time
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue

        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        KeyPoints_shielded = 0
        for pt in key_points:
            los_dir = pt - missile_pos
            los_len = np.linalg.norm(los_dir)
            if los_len < 1e-10:
                KeyPoints_shielded += 1
                continue
            los_dir = los_dir / los_len

            oc = smoke_pos - missile_pos
            proj_len = np.dot(oc, los_dir)
            if proj_len < 0 or proj_len > los_len:
                break
            perp_dist = np.linalg.norm(oc - proj_len * los_dir)
            if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
                KeyPoints_shielded += 1
            else:
                break

        if KeyPoints_shielded == len(key_points):
            return True, center, burst_time

    return False, None, None


def occlusion_scheme_C(missile_pos, smoke_centers, smoke_times, current_time, target_points):
    """
    方案C: 多数点被遮蔽 (≥50%采样点)
    """
    n_shielded = 0
    for center, burst_time in zip(smoke_centers, smoke_times):
        elapsed = current_time - burst_time
        if elapsed < 0 or elapsed > SMOKE_EFFECTIVE_DURATION:
            continue

        smoke_pos = center.copy()
        smoke_pos[2] -= SMOKE_SINK_SPEED * elapsed

        for pt in target_points:
            los_dir = pt - missile_pos
            los_len = np.linalg.norm(los_dir)
            if los_len < 1e-10:
                n_shielded += 1
                continue
            los_dir = los_dir / los_len

            oc = smoke_pos - missile_pos
            proj_len = np.dot(oc, los_dir)
            if proj_len < 0 or proj_len > los_len:
                continue
            perp_dist = np.linalg.norm(oc - proj_len * los_dir)
            if perp_dist <= SMOKE_EFFECTIVE_RADIUS:
                n_shielded += 1

        if n_shielded >= len(target_points) / 2:
            return True, center, burst_time

    return False, None, None


# ========== 统一评估接口 ==========

def generate_target_points(n_angle=12):
    """生成目标圆柱上的采样点"""
    points = [
        TARGET_CENTER,
        TARGET_CENTER + np.array([0.0, 0.0, TARGET_HEIGHT]),
    ]
    for theta in np.linspace(0, 2 * math.pi, n_angle, endpoint=False):
        dx = TARGET_RADIUS * math.cos(theta)
        dy = TARGET_RADIUS * math.sin(theta)
        points.append(TARGET_CENTER + np.array([dx, dy, 0.0]))
        points.append(TARGET_CENTER + np.array([dx, dy, TARGET_HEIGHT]))
    return points


def evaluate_config(angle_deg, speed, deploy_delay, burst_delay,
                    drone_pos, missile_pos, target_points,
                    kinematic_scheme='B', occlusion_scheme='A',
                    dt=0.1, k_drag=0.001):
    """
    统一评估接口：给定参数+方案选择，返回遮蔽时长

    kinematic_scheme: 'A' | 'B' | 'C'
    occlusion_scheme: 'A' | 'B' | 'C'
    """
    # 无人机飞行
    direction = direction_vector(angle_deg)
    flight_dist = speed * deploy_delay
    offset = direction * flight_dist

    drop_pos = drone_pos.copy()
    drop_pos[:2] += offset[:2]

    # 起爆点（按运动学方案）
    if kinematic_scheme == 'A':
        burst_pos = bomb_burst_scheme_A(drop_pos, burst_delay)
    elif kinematic_scheme == 'B':
        burst_pos = bomb_burst_scheme_B(drop_pos, angle_deg, speed, burst_delay)
    elif kinematic_scheme == 'C':
        burst_pos = bomb_burst_scheme_C(drop_pos, angle_deg, speed, burst_delay, k_drag)
    else:
        raise ValueError(f"Unknown kinematic scheme: {kinematic_scheme}")

    if burst_pos[2] < 0:
        return 0.0, drop_pos, burst_pos

    burst_time = deploy_delay + burst_delay

    # 导弹方向
    m_dir = DECOY_ORIGIN - missile_pos
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist
    missile_flight_time = m_dist / MISSILE_SPEED

    # 选遮蔽判据函数
    occlusion_funcs = {'A': occlusion_scheme_A, 'B': occlusion_scheme_B, 'C': occlusion_scheme_C}
    occl_fn = occlusion_funcs[occlusion_scheme]

    # 计算遮蔽时长
    total = 0.0
    shield_start = None
    t = 0.0
    max_t = max(missile_flight_time, burst_time + SMOKE_EFFECTIVE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break
        m_pos = missile_pos + m_dir * MISSILE_SPEED * t
        shielded, _, _ = occl_fn(m_pos, [burst_pos], [burst_time], t, target_points)

        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None

        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total, drop_pos, burst_pos
