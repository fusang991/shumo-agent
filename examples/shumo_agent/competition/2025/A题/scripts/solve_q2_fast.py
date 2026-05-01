"""
Q2 快速优化求解器
使用粗粒度搜索 + 快速遮蔽评估，然后精化
"""

import sys
import os
import json
import math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ========== 快速遮蔽评估（粗时间步长、少采样点） ==========

G = 9.8
MISSILE_SPEED = 300.0
SMOKE_SINK = 3.0
SMOKE_RADIUS = 10.0
SMOKE_DURATION = 20.0
TARGET_CENTER = np.array([0.0, 200.0, 0.0])
TARGET_HEIGHT = 10.0
TARGET_RADIUS = 7.0
DECOY_ORIGIN = np.array([0.0, 0.0, 0.0])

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
DRONE_SPEED_MIN = 70.0
DRONE_SPEED_MAX = 140.0


def direction_vector(angle_deg):
    rad = math.radians(angle_deg)
    return np.array([math.cos(rad), math.sin(rad), 0.0])


def fast_shielding_check(missile_pos, smoke_pos, target_points, smoke_sink_start_time, current_time, effective_til):
    """
    快速单步遮蔽检查 - 检查导弹在current_time时的视线是否被遮蔽
    """
    elapsed = current_time - smoke_sink_start_time
    if elapsed < 0 or elapsed > SMOKE_DURATION:
        return False

    # 烟幕下沉后的位置
    s_pos = smoke_pos.copy()
    if smoke_pos.size > 0:
        s_pos[2] -= SMOKE_SINK * elapsed

    for pt in target_points:
        los_dir = pt - missile_pos
        los_len = np.linalg.norm(los_dir)
        if los_len < 1e-10:
            continue
        los_dir = los_dir / los_len

        oc = s_pos - missile_pos
        proj_len = np.dot(oc, los_dir)

        if proj_len < 0 or proj_len > los_len:
            continue

        perp = np.linalg.norm(oc - proj_len * los_dir)
        if perp <= SMOKE_RADIUS:
            return True

    return False


def compute_shielding_fast(missile_start_pos, missile_dir, missile_flight_time,
                            burst_pos, burst_time, target_points, dt=0.5):
    """快速遮蔽时长计算"""
    total = 0.0
    shield_start = None
    t = 0.0

    max_t = max(missile_flight_time, burst_time + SMOKE_DURATION)

    while t <= max_t:
        if t > missile_flight_time:
            break

        m_pos = missile_start_pos + missile_dir * MISSILE_SPEED * t

        shielded = fast_shielding_check(
            m_pos, burst_pos, target_points, burst_time, t, burst_time + SMOKE_DURATION
        )

        if shielded and shield_start is None:
            shield_start = t
        elif not shielded and shield_start is not None:
            total += t - shield_start
            shield_start = None

        t += dt

    if shield_start is not None:
        total += max_t - shield_start

    return total


def evaluate(angle_deg, speed, deploy_delay, burst_delay, drone_pos, missile_pos,
             target_points, dt=0.5):
    """评估一组参数并返回遮蔽时长"""
    # 投放点和起爆点
    direction = direction_vector(angle_deg)
    flight_dist = speed * deploy_delay
    offset = direction * flight_dist

    drop_pos = drone_pos.copy()
    drop_pos[:2] += offset[:2]

    # 自由落体
    burst_pos = drop_pos.copy()
    burst_pos[2] -= 0.5 * G * burst_delay ** 2

    if burst_pos[2] < 0:
        return 0.0, drop_pos, burst_pos

    burst_time = deploy_delay + burst_delay

    # 导弹方向
    m_dir = (DECOY_ORIGIN - missile_pos)
    m_dist = np.linalg.norm(m_dir)
    m_dir = m_dir / m_dist

    shielding = compute_shielding_fast(
        missile_pos, m_dir, m_dist / MISSILE_SPEED,
        burst_pos, burst_time, target_points, dt
    )

    return shielding, drop_pos, burst_pos


def generate_target_points(n_angle=12):
    """生成目标上的采样点"""
    points = [
        TARGET_CENTER,                                    # 底面中心
        TARGET_CENTER + np.array([0.0, 0.0, TARGET_HEIGHT]),  # 顶面中心
    ]
    for theta in np.linspace(0, 2*math.pi, n_angle):
        dx = TARGET_RADIUS * math.cos(theta)
        dy = TARGET_RADIUS * math.sin(theta)
        points.append(TARGET_CENTER + np.array([dx, dy, 0.0]))
        points.append(TARGET_CENTER + np.array([dx, dy, TARGET_HEIGHT]))
    return points


def grid_search():
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(8)  # 18 points

    print(f"目标采样点: {len(target_points)}个")
    print(f"搜索维度:")
    print(f"  角度: 0~355°, 步长 15° ({int(360/15)} 值)")
    print(f"  速度: 70~140 m/s, 步长 10 ({int((140-70)/10)+1} 值)")
    print(f"  投放延时: 0~10s, 步长 2 ({6} 值)")
    print(f"  起爆延时: 3~20s, 步长 2 ({9} 值)")
    print(f"  总组合: {int(360/15) * int((140-70)/10+1) * 6 * 9}")

    angles = np.arange(0, 360, 15)
    speeds = np.arange(70, 145, 10)
    deploys = np.arange(0, 11, 2)
    bursts = np.arange(3, 21, 2)

    best = {'shielding': -1.0}
    valid_results = []

    total = len(angles) * len(speeds) * len(deploys) * len(bursts)
    count = 0

    for angle in angles:
        for speed in speeds:
            for deploy in deploys:
                for burst in bursts:
                    shield, drop_p, burst_p = evaluate(
                        angle, speed, deploy, burst,
                        drone_pos, missile_pos, target_points
                    )
                    count += 1
                    if count % 500 == 0:
                        print(f"  进度: {count}/{total} ({100*count/total:.0f}%), "
                              f"当前最优: {best['shielding']:.2f}s")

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
                        }
                        print(f"  [新最优] 角度={angle}° 速度={speed} "
                              f"投放={deploy}s 起爆={burst}s => {shield:.3f}s")

    print(f"\n搜索完成! {count}/{total} 组合")
    print(f"有效结果数: {len(valid_results)}")
    return best, valid_results


def refine_best(best, drone_pos, missile_pos, target_points):
    """在最优解附近进行精细搜索"""
    print(f"\n{'='*60}")
    print("第二阶段：精细搜索")
    print(f"{'='*60}")

    angle = best['angle']
    speed = best['speed']
    deploy = best['deploy_delay']
    burst = best['burst_delay']

    fine_angles = np.linspace(max(0, angle-20), min(360, angle+20), 21)
    fine_speeds = np.linspace(max(70, speed-12), min(140, speed+12), 13)
    fine_deploys = np.linspace(max(0, deploy-2), deploy+2, 9)
    fine_bursts = np.linspace(max(2, burst-4), burst+4, 17)

    improved = False
    for a in fine_angles:
        for s in fine_speeds:
            for d in fine_deploys:
                for b in fine_bursts:
                    shield, drop_p, burst_p = evaluate(
                        a, s, d, b, drone_pos, missile_pos, target_points, dt=0.2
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
                        }
                        improved = True
                        print(f"  [精细优化] 角度={a:.1f}° 速度={s:.1f} "
                              f"投放={d:.2f}s 起爆={b:.2f}s => {shield:.3f}s")

    return best, improved


def main():
    drone_pos = DRONE_POSITIONS['FY1']
    missile_pos = MISSILE_POSITIONS['M1']
    target_points = generate_target_points(8)

    # Phase 1: Coarse grid search
    best, valid_results = grid_search()

    # Phase 2: Refine
    best, improved = refine_best(best, drone_pos, missile_pos, target_points)

    # Phase 3: Precise evaluation
    print(f"\n{'='*60}")
    print("最终精确评估")
    print(f"{'='*60}")
    target_points_fine = generate_target_points(16)
    final_shield, drop_p, burst_p = evaluate(
        best['angle'], best['speed'], best['deploy_delay'], best['burst_delay'],
        drone_pos, missile_pos, target_points_fine, dt=0.1
    )
    best['shielding'] = round(float(final_shield), 3)
    best['drop_pos'] = [float(round(x, 2)) for x in drop_p]
    best['burst_pos'] = [float(round(x, 2)) for x in burst_p]

    print(f"\n最终最优参数:")
    print(f"  飞行方向角:   {best['angle']:.2f}°")
    print(f"  飞行速度:     {best['speed']:.2f} m/s")
    print(f"  投放延时:     {best['deploy_delay']:.2f}s")
    print(f"  起爆延时:     {best['burst_delay']:.2f}s")
    print(f"  投放点:       ({best['drop_pos'][0]:.1f}, {best['drop_pos'][1]:.1f}, {best['drop_pos'][2]:.1f})")
    print(f"  起爆点:       ({best['burst_pos'][0]:.1f}, {best['burst_pos'][1]:.1f}, {best['burst_pos'][2]:.1f})")
    print(f"  有效遮蔽时长: {best['shielding']:.2f}s")

    # Save results
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    with open(os.path.join(output_dir, 'q2_results.json'), 'w', encoding='utf-8') as f:
        json.dump({
            'problem': 2,
            'drone': 'FY1',
            'target': 'M1',
            'optimal': {
                'flight_angle_deg': round(best['angle'], 2),
                'flight_speed_m_s': round(best['speed'], 2),
                'deploy_delay_s': round(best['deploy_delay'], 2),
                'burst_delay_s': round(best['burst_delay'], 2),
                'drop_pos': best['drop_pos'],
                'burst_pos': best['burst_pos'],
                'effective_shielding_s': best['shielding'],
            },
            'total_valid_configs': len(valid_results),
        }, f, ensure_ascii=False, indent=2)

    # Save summary of all valid results (sorted)
    if valid_results:
        valid_results.sort(key=lambda x: x['shielding'], reverse=True)
        with open(os.path.join(output_dir, 'q2_scan_summary.json'), 'w', encoding='utf-8') as f:
            json.dump(valid_results[:200], f, ensure_ascii=False, indent=2)

    print(f"\n结果保存完成")


if __name__ == '__main__':
    main()
