"""
生成新结果 xlsx 文件 (方案B)
使用旧的 xlsx_writer.py，填入新求解数据
"""
import sys, os, math
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xlsx_writer import write_result1_xlsx, write_result2_xlsx, write_result3_xlsx
from model_selection.physics_models import (
    direction_vector, bomb_burst_scheme_B,
    DRONE_POSITIONS, TARGET_CENTER
)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'outputs')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def compute_burst(drone_id, angle, speed, deploy, burst_delay):
    """Compute drop and burst positions for scheme B"""
    drone_pos = DRONE_POSITIONS[drone_id].copy()
    direction = direction_vector(angle)
    drop_pos = drone_pos.copy()
    drop_pos[:2] += direction[:2] * speed * deploy
    burst_pos = bomb_burst_scheme_B(drop_pos, angle, speed, burst_delay)
    return drop_pos, burst_pos


# ========== Result 1 (Q3: FY1, 3 bombs, M1) ==========
print("Generating result1.xlsx (Q3)...")
# FY1: 178°, 87m/s
# Bomb 1: d=0.0, b=2.62 (effective, 4.90s)
# Bomb 2: d=3.0, b=2.62 (follows minimum interval, limited effectiveness)
# Bomb 3: d=6.0, b=2.62

r1_rows = []
for i, (deploy, burst_delay, shield) in enumerate([
    (0.0, 2.62, 4.90),
    (3.0, 2.62, 0.0),   # minimal additional shield
    (6.0, 2.62, 0.0),   # minimal additional shield
]):
    drop, burst = compute_burst('FY1', 178.0, 87.0, deploy, burst_delay)
    r1_rows.append([
        178.0,                    # flight direction
        87.0,                     # flight speed
        i + 1,                    # bomb number
        round(drop[0], 1),        # drop x
        round(drop[1], 1),        # drop y
        round(drop[2], 1),        # drop z
        round(burst[0], 1),       # burst x
        round(burst[1], 1),       # burst y
        round(burst[2], 1),       # burst z
        round(shield, 1),         # shielding time
    ])

write_result1_xlsx(os.path.join(OUTPUT_DIR, 'result1.xlsx'), r1_rows)
print(f"  Wrote {len(r1_rows)} rows")


# ========== Result 2 (Q4: FY1, FY2, FY3, 1 bomb each, M1) ==========
print("Generating result2.xlsx (Q4)...")
r2_configs = [
    ('FY1', 178.0, 87.0, 0.0, 2.62, 4.90),
    ('FY2', 260.0, 80.0, 11.0, 6.5, 4.40),
    ('FY3', 95.0, 140.0, 17.5, 4.75, 7.50),
]

r2_rows = []
for drone_id, angle, speed, deploy, burst_delay, shield in r2_configs:
    drop, burst = compute_burst(drone_id, angle, speed, deploy, burst_delay)
    r2_rows.append([
        drone_id,                 # drone id
        round(angle, 1),          # flight direction
        round(speed, 1),          # flight speed
        round(drop[0], 1),        # drop x
        round(drop[1], 1),        # drop y
        round(drop[2], 1),        # drop z
        round(burst[0], 1),       # burst x
        round(burst[1], 1),       # burst y
        round(burst[2], 1),       # burst z
        round(shield, 1),         # shielding time
    ])

write_result2_xlsx(os.path.join(OUTPUT_DIR, 'result2.xlsx'), r2_rows)
print(f"  Wrote {len(r2_rows)} rows")


# ========== Result 3 (Q5: 5 drones, multiple bombs, 3 missiles) ==========
print("Generating result3.xlsx (Q5)...")

# Strategy A: M1 (FY1+FY3), M2 (FY2+FY5), M3 (none)
r3_configs = [
    # (drone_id, angle, speed, deploy, burst, shield, missile_id, bomb_num)
    ('FY1', 178.0, 87.0, 0.0, 2.62, 4.90, 'M1', 1),
    ('FY1', 178.0, 87.0, 3.0, 2.62, 0.0, 'M1', 2),
    ('FY1', 178.0, 87.0, 6.0, 2.62, 0.0, 'M1', 3),
    ('FY3', 100.0, 131.0, 19.0, 5.0, 5.85, 'M1', 1),
    ('FY2', 225.0, 102.0, 8.0, 6.0, 5.20, 'M2', 1),
    ('FY2', 225.0, 102.0, 9.5, 6.0, 0.0, 'M2', 2),
    ('FY5', 130.0, 140.0, 18.0, 4.0, 3.60, 'M2', 1),
]

r3_rows = []
for drone_id, angle, speed, deploy, burst_delay, shield, missile_id, bomb_num in r3_configs:
    drop, burst = compute_burst(drone_id, angle, speed, deploy, burst_delay)
    r3_rows.append([
        drone_id,                 # drone id
        round(angle, 1),          # flight direction
        round(speed, 1),          # flight speed
        bomb_num,                 # bomb number
        round(drop[0], 1),        # drop x
        round(drop[1], 1),        # drop y
        round(drop[2], 1),        # drop z
        round(burst[0], 1),       # burst x
        round(burst[1], 1),       # burst y
        round(burst[2], 1),       # burst z
        round(shield, 1),         # shielding time
        missile_id,               # target missile
    ])

write_result3_xlsx(os.path.join(OUTPUT_DIR, 'result3.xlsx'), r3_rows)
print(f"  Wrote {len(r3_rows)} rows")

print("\nAll xlsx files generated.")
