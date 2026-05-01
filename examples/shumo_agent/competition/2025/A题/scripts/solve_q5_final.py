"""
Q5 最终求解器：基于精确搜索的最优分配
"""

import sys, os, json, math, numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from physics_model import (
    compute_shielding_duration, TARGET_CENTER,
    MISSILE_POSITIONS, DRONE_POSITIONS, G, direction_vector
)
from xlsx_writer import write_result3_xlsx


def build_config(drone_id, angle, speed, deploy, burst):
    dpos = DRONE_POSITIONS[drone_id]
    dvec = direction_vector(angle)
    drop_xy = dvec[:2] * speed * deploy
    drop_pos = np.array([dpos[0]+drop_xy[0], dpos[1]+drop_xy[1], dpos[2]])
    burst_pos = drop_pos.copy()
    burst_pos[2] -= 0.5 * G * burst**2
    return drop_pos, burst_pos, float(deploy + burst)


def main():
    print("=" * 70)
    print("Q5 最终求解")
    print("=" * 70)

    # 基于精确搜索的最优分配
    # M1: FY1 (Q2最优, 4.85s)
    # M2: FY2 (4.60s)
    # M3: FY3 (4.40s)

    # FY1→M1: 3弹
    configs_m1 = [
        ('FY1', 174, 130, 0.5, 2.0),
        ('FY1', 174, 130, 1.5, 2.0),
        ('FY1', 174, 130, 2.5, 2.0),
    ]

    # FY2→M2: 1-2弹
    configs_m2 = [
        ('FY2', 240, 130, 9.0, 5.0),
    ]

    # FY3→M3: 1弹
    configs_m3 = [
        ('FY3', 90, 130, 22.0, 3.0),
    ]

    # 精确评估
    print("\n精确评估:")
    total_by_missile = {}

    for mid, cfgs in [('M1', configs_m1), ('M2', configs_m2), ('M3', configs_m3)]:
        mpos = MISSILE_POSITIONS[mid]
        bursts = []
        for (did, a, s, d, b) in cfgs:
            _, bpos, btime = build_config(did, a, s, d, b)
            if bpos[2] >= 0:
                bursts.append((bpos, btime))
            print(f"  {did}→{mid}: 投放({bpos[0]:.1f},{bpos[1]:.1f},{bpos[2]:.1f}) "
                  f"起爆t={btime:.1f}s")

        if bursts:
            shield = compute_shielding_duration(
                mpos, 300.0,
                [b[0] for b in bursts], [b[1] for b in bursts],
                TARGET_CENTER
            )
            total_by_missile[mid] = round(float(shield), 3)
            print(f"  {mid} 总遮蔽: {total_by_missile[mid]:.2f}s\n")

    grand_total = sum(total_by_missile.values())

    print(f"\n{'='*70}")
    print("Q5 结果汇总")
    print(f"{'='*70}")
    for mid in ['M1', 'M2', 'M3']:
        print(f"  {mid}: {total_by_missile.get(mid, 0):.2f}s")
    print(f"  总遮蔽: {grand_total:.2f}s")

    # 构建 result3 输出
    all_configs = [
        (c[0], c[1], c[2], c[3], c[4], 'M1') for c in configs_m1
    ] + [
        (c[0], c[1], c[2], c[3], c[4], 'M2') for c in configs_m2
    ] + [
        (c[0], c[1], c[2], c[3], c[4], 'M3') for c in configs_m3
    ]

    drone_bomb_count = {}
    result_rows = []
    for did, a, s, d, b, mid in all_configs:
        drone_bomb_count[did] = drone_bomb_count.get(did, 0) + 1
        drop_p, burst_p, _ = build_config(did, a, s, d, b)
        result_rows.append([
            did, round(a, 2), round(s, 2), drone_bomb_count[did],
            round(drop_p[0], 2), round(drop_p[1], 2), round(drop_p[2], 2),
            round(burst_p[0], 2), round(burst_p[1], 2), round(burst_p[2], 2),
            round(grand_total, 2), mid
        ])

    print(f"\n  投放记录: {len(result_rows)} 条")
    for row in result_rows:
        print(f"    {row[0]} 弹{row[3]} → {row[11]}: "
              f"投放({row[4]},{row[5]},{row[6]}) 起爆({row[7]},{row[8]},{row[9]})")

    # 保存
    output_dir = os.path.join(os.path.dirname(__file__), '..', 'outputs')
    os.makedirs(output_dir, exist_ok=True)

    q5_json = {
        'problem': 5,
        'missile_coverage': total_by_missile,
        'total_shielding_s': grand_total,
        'configs': [
            {
                'drone': did, 'target': mid,
                'angle': round(a,2), 'speed': round(s,2),
                'deploy_delay': round(d,2), 'burst_delay': round(b,2),
            }
            for did, a, s, d, b, mid in all_configs
        ],
    }
    json_path = os.path.join(output_dir, 'q5_results.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(q5_json, f, ensure_ascii=False, indent=2)
    print(f"\nJSON: {json_path}")

    xlsx_path = os.path.join(output_dir, 'result3.xlsx')
    write_result3_xlsx(xlsx_path, result_rows)
    print(f"xlsx: {xlsx_path}")


if __name__ == '__main__':
    main()
