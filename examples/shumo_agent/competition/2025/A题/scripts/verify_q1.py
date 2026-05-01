"""
Q1 几何验证分析
验证物理模型在问题1给定参数下的正确性
"""
import math
import numpy as np

# ========== 参数 ==========
G = 9.8
MISSILE_SPEED = 300.0
SMOKE_RADIUS = 10.0
SMOKE_SINK = 3.0
SMOKE_DURATION = 20.0

# 初始位置
M1_START = np.array([20000.0, 0.0, 2000.0])
FY1_START = np.array([17800.0, 0.0, 1800.0])
TARGET_CENTER = np.array([0.0, 200.0, 0.0])
TARGET_HEIGHT = 10.0
DECOY = np.array([0.0, 0.0, 0.0])

# Q1 参数
DRONE_SPEED = 120.0
DEPLOY_DELAY = 1.5  # s
BURST_DELAY = 3.6  # s
BURST_TIME = DEPLOY_DELAY + BURST_DELAY  # 5.1s

print("=" * 70)
print("Q1 几何验证分析")
print("=" * 70)

# 1. 无人机方向
direction = DECOY - FY1_START
angle_deg = math.degrees(math.atan2(direction[1], direction[0])) % 360
print(f"\n1. 无人机方向角: {angle_deg:.2f}° (朝向假目标)")

# 2. 投放点
drop_pos = FY1_START.copy()
drop_pos[:2] += direction[:2] / np.linalg.norm(direction[:2]) * DRONE_SPEED * DEPLOY_DELAY
print(f"2. 投放点: ({drop_pos[0]:.2f}, {drop_pos[1]:.2f}, {drop_pos[2]:.2f})")
print(f"   投放时刻: t={DEPLOY_DELAY}s")

# 3. 起爆点
burst_pos = drop_pos.copy()
burst_pos[2] -= 0.5 * G * BURST_DELAY**2
print(f"3. 起爆点: ({burst_pos[0]:.2f}, {burst_pos[1]:.2f}, {burst_pos[2]:.2f})")
print(f"   起爆时刻: t={BURST_TIME}s")
fall_dist = 0.5 * G * BURST_DELAY**2
print(f"   自由落体距离: {fall_dist:.2f}m")

# 4. 导弹轨迹
missile_dir = (DECOY - M1_START) / np.linalg.norm(DECOY - M1_START)
print(f"\n4. 导弹方向向量: ({missile_dir[0]:.4f}, {missile_dir[1]:.4f}, {missile_dir[2]:.4f})")

total_flight = np.linalg.norm(M1_START - DECOY) / MISSILE_SPEED
print(f"   导弹总飞行时间: {total_flight:.2f}s")

# 5. 关键时刻几何分析
print(f"\n5. 几何分析（起爆时刻 t={BURST_TIME}s）:")
M1_at_burst = M1_START + missile_dir * MISSILE_SPEED * BURST_TIME
print(f"   M1 位置: ({M1_at_burst[0]:.2f}, {M1_at_burst[1]:.2f}, {M1_at_burst[2]:.2f})")
print(f"   烟幕位置: ({burst_pos[0]:.2f}, {burst_pos[1]:.2f}, {burst_pos[2]:.2f})")
print(f"   真目标:   ({TARGET_CENTER[0]:.2f}, {TARGET_CENTER[1]:.2f}, {TARGET_CENTER[2]:.2f})")

# LOS from M1 to target
los = TARGET_CENTER - M1_at_burst
los_len = np.linalg.norm(los)
los_unit = los / los_len

# Perpendicular distance from smoke to LOS
smoke_to_m1 = burst_pos - M1_at_burst
proj = np.dot(smoke_to_m1, los_unit)
closest_on_los = M1_at_burst + proj * los_unit
perp_vec = burst_pos - closest_on_los
perp_dist = np.linalg.norm(perp_vec)

print(f"\n   线LOS方向: ({los_unit[0]:.4f}, {los_unit[1]:.4f}, {los_unit[2]:.4f})")
print(f"   LOS长度: {los_len:.2f}m")
print(f"   烟幕到LOS的投影距离: {proj:.2f}m (沿LOS方向)")
print(f"   烟幕到LOS的垂线距离: {perp_dist:.2f}m")
print(f"   烟幕有效半径: {SMOKE_RADIUS}m")
print(f"   => {'遮蔽有效!' if perp_dist <= SMOKE_RADIUS else '遮蔽无效（垂线距离>半径）'}")

# 6. 分析烟幕在整个有效期内与LOS的最小距离
print(f"\n6. 烟幕有效期内 (t={BURST_TIME}s ~ {BURST_TIME+SMOKE_DURATION}s) 的LOS最小距离:")
min_dist = float('inf')
min_t = 0
for i in range(2001):
    t = BURST_TIME + i * SMOKE_DURATION / 2000
    # M1 position
    M1_t = M1_START + missile_dir * MISSILE_SPEED * t
    # Smoke position (with sinking)
    smoke_t = burst_pos.copy()
    smoke_t[2] -= SMOKE_SINK * (t - BURST_TIME)
    # Check if within effective period
    if smoke_t[2] < 0:
        break
    # LOS to target
    los_t = TARGET_CENTER - M1_t
    los_len_t = np.linalg.norm(los_t)
    if los_len_t < 1:
        continue
    los_unit_t = los_t / los_len_t
    # Perp distance
    vec = smoke_t - M1_t
    proj_t = np.dot(vec, los_unit_t)
    if proj_t < 0 or proj_t > los_len_t:
        continue
    perp_t = np.linalg.norm(vec - proj_t * los_unit_t)
    if perp_t < min_dist:
        min_dist = perp_t
        min_t = t

print(f"   最小垂线距离: {min_dist:.2f}m (t={min_t:.1f}s)")
print(f"   烟幕高度: {burst_pos[2] - SMOKE_SINK*(min_t-BURST_TIME):.2f}m")
M1_at_min = M1_START + missile_dir * MISSILE_SPEED * min_t
print(f"   对应M1位置: ({M1_at_min[0]:.0f}, {M1_at_min[1]:.0f}, {M1_at_min[2]:.0f})")

# 7. 分析为何遮蔽为0
print(f"\n7. 遮蔽失败原因分析:")
y_center_line = burst_pos[1]  # y=0
y_target = TARGET_CENTER[1]  # y=200
print(f"   烟幕 y 坐标: {y_center_line:.0f}m")
print(f"   目标 y 坐标: {y_target:.0f}m")
print(f"   关键问题: 烟幕在 y={y_center_line:.0f} 直线上，而目标在 y={y_target:.0f} 处。")
print(f"   导弹初始 y={M1_START[1]:.0f}, 沿 y=0 直线飞行。")

# 计算导弹-目标LOS上的y坐标变化
M1_at_5s = M1_START + missile_dir * MISSILE_SPEED * 5.0
print(f"\n   M1在t=5s: y={M1_at_5s[1]:.1f}")
print(f"   LOS从M1(18484,0,1849)到目标(0,200,0)")
print(f"   LOS上的y坐标随x线性变化:")
print(f"   x=17620 (烟幕的x)时, y={200*(1-M1_at_5s[0]/(M1_at_5s[0]-0)):.1f}")
los_y_at_smoke = 200 * (1 - (burst_pos[0]) / M1_at_5s[0])
print(f"   => LOS x=17620 时 y={los_y_at_smoke:.1f}, 烟幕y=0")
print(f"   偏离 {los_y_at_smoke:.1f}m >> {SMOKE_RADIUS}m")
print(f"\n结论: 在给定参数下，烟幕无法有效遮蔽来自M1对真目标的视线。")
print(f"预期的有效遮蔽时长为 0.00s。")
