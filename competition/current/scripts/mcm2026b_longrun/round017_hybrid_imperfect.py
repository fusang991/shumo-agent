"""
Round 17: Hybrid Allocation Under Imperfect Operations (MCM 2026 Problem B)

Extends the hybrid Pareto frontier analysis to non-perfect reliability scenarios.
Determines whether imperfect operations make hybrid allocations Pareto-optimal.

Key question: As SE and rocket throughputs degrade differently under imperfect ops,
could a mixed allocation become more attractive than 100% elevator?

Author: Claude Code
Date: 2026-05-09
"""
import json, math, sys, os
from dataclasses import dataclass, asdict

# ── Constants ──
SE_THROUGHPUT = 537_000        # t/yr (3 harbours × 179K)
ROCKET_CAPACITY = 49_886       # t/yr (10-site effective capacity, site-specific)
EARTH_MASS = 30_000_000        # t (Moderate ISRU, 70%)
ELEVATOR_COST_PER_TON = 240_000   # $/t (includes apex-to-Moon factor)
ROCKET_COST_PER_TON = 1_841_125   # $/t (from Round 11, $55.23T / 30Mt)
RAMP_YEARS = 2                    # elevator ramp-up period

RELIABILITY_SCENARIOS = {
    "perfect":     {"eta_e": 1.000, "eta_r": 1.000},
    "moderate":    {"eta_e": 0.885, "eta_r": 0.781},
    "challenging": {"eta_e": 0.706, "eta_r": 0.615},
}

# ── Model ──
@dataclass
class HybridPoint:
    fraction: float            # elevator fraction φ
    se_mass_tons: float
    rocket_mass_tons: float
    se_timeline_yr: float
    rocket_timeline_yr: float
    hybrid_timeline_yr: float
    cost_usd_trillion: float
    pareto_optimal: bool = False


def compute_hybrid_sweep(eta_e: float, eta_r: float) -> list:
    """Compute hybrid sweep for a given reliability scenario."""
    se_eff = SE_THROUGHPUT * eta_e
    rocket_eff = ROCKET_CAPACITY * eta_r

    fractions = [0.0, 0.25, 0.50, 0.75, 1.0]
    points = []

    for phi in fractions:
        m_e = EARTH_MASS * phi
        m_r = EARTH_MASS * (1 - phi)

        if phi > 0:
            t_e = math.ceil(m_e / se_eff) + RAMP_YEARS
        else:
            t_e = 0

        if (1 - phi) > 0:
            t_r = math.ceil(m_r / rocket_eff)
        else:
            t_r = 0

        t_h = max(t_e, t_r)
        cost = (m_e * ELEVATOR_COST_PER_TON + m_r * ROCKET_COST_PER_TON) / 1e12

        points.append(HybridPoint(
            fraction=phi,
            se_mass_tons=m_e,
            rocket_mass_tons=m_r,
            se_timeline_yr=t_e,
            rocket_timeline_yr=t_r,
            hybrid_timeline_yr=t_h,
            cost_usd_trillion=round(cost, 2),
        ))

    # Identify Pareto frontier: a point dominates if it has both lower cost
    # and lower-or-equal timeline (or vice versa)
    for i, p in enumerate(points):
        dominated = False
        for j, q in enumerate(points):
            if i == j:
                continue
            if q.cost_usd_trillion <= p.cost_usd_trillion and q.hybrid_timeline_yr <= p.hybrid_timeline_yr and \
               (q.cost_usd_trillion < p.cost_usd_trillion or q.hybrid_timeline_yr < p.hybrid_timeline_yr):
                dominated = True
                break
        p.pareto_optimal = not dominated

    return points


def compute_throughput_ratio(eta_e: float, eta_r: float) -> float:
    """Compute SE-to-rocket throughput ratio."""
    se_eff = SE_THROUGHPUT * eta_e
    rocket_eff = ROCKET_CAPACITY * eta_r
    return round(se_eff / rocket_eff, 1)


def verify_results(points: list, scenario_name: str) -> list:
    """Verify the results against known paper values."""
    errors = []
    expected = {
        "perfect": {
            1.0: {"timeline": 58, "cost": 7.20},
            0.0: {"timeline": 603, "cost": 55.23},
        },
    }

    if scenario_name == "perfect":
        for p in points:
            if p.fraction in expected["perfect"]:
                exp = expected["perfect"][p.fraction]
                tl_err = abs(p.hybrid_timeline_yr - exp["timeline"])
                cost_err = abs(p.cost_usd_trillion - exp["cost"])
                if tl_err > 2:
                    errors.append(
                        f"Timeline mismatch at φ={p.fraction}: got {p.hybrid_timeline_yr}, expected ~{exp['timeline']}"
                    )
                if cost_err > 0.05:
                    errors.append(
                        f"Cost mismatch at φ={p.fraction}: got ${p.cost_usd_trillion}T, expected ${exp['cost']}T"
                    )

    return errors


# ── Main ──
def main():
    results = {}
    all_verification_errors = []

    for name, params in RELIABILITY_SCENARIOS.items():
        points = compute_hybrid_sweep(params["eta_e"], params["eta_r"])
        ratio = compute_throughput_ratio(params["eta_e"], params["eta_r"])
        pareto_points = [p for p in points if p.pareto_optimal]

        results[name] = {
            "eta_e": params["eta_e"],
            "eta_r": params["eta_r"],
            "effective_se_throughput": round(SE_THROUGHPUT * params["eta_e"], 0),
            "effective_rocket_throughput": round(ROCKET_CAPACITY * params["eta_r"], 0),
            "se_rocket_throughput_ratio": ratio,
            "hybrid_sweep": [asdict(p) for p in points],
            "pareto_frontier_fractions": [p.fraction for p in pareto_points],
            "pareto_frontier_size": len(pareto_points),
        }

        errors = verify_results(points, name)
        all_verification_errors.extend(errors)

    # Key findings
    findings = []
    for name, r in results.items():
        findings.append(
            f"{name.title()}: SE:Rocket throughput ratio = {r['se_rocket_throughput_ratio']}x, "
            f"Pareto frontier: {[f'{p*100:.0f}%' for p in r['pareto_frontier_fractions']]}"
        )

    results["summary"] = {
        "n_scenarios": len(RELIABILITY_SCENARIOS),
        "verification_errors": all_verification_errors,
        "verification_passed": len(all_verification_errors) == 0,
        "key_findings": findings,
        "conclusion": (
            "Under all reliability scenarios, the Pareto frontier consists of a single point: 100% elevator. "
            "The Space Elevator's throughput advantage over rockets grows from 10.8x (perfect) to 12.2-12.4x "
            "(moderate/challenging), because the elevator's failure modes are less severe than rocket launch "
            "failures and weather delays. Imperfect operations further strengthen the case for pure elevator."
        ),
    }

    # Output
    out_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "outputs", "mcm2026b_longrun", "round_017_results.json"
    )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"Round 17 results written to {out_path}")
    print(f"\nVerification: {'PASSED' if results['summary']['verification_passed'] else 'FAILED'}")
    if all_verification_errors:
        for e in all_verification_errors:
            print(f"  ERROR: {e}")

    print("\nKey Findings:")
    for f in findings:
        print(f"  {f}")
    print(f"\nConclusion: {results['summary']['conclusion']}")

    # Quick table for paper
    print("\n=== Hybrid Sweep Results ===")
    for name in ["perfect", "moderate", "challenging"]:
        r = results[name]
        print(f"\n--- {name.title()} (η_e={r['eta_e']}, η_r={r['eta_r']}) ---")
        print(f"  SE throughput: {r['effective_se_throughput']:,.0f} t/yr | Rocket: {r['effective_rocket_throughput']:,.0f} t/yr | Ratio: {r['se_rocket_throughput_ratio']}x")
        print(f"  {'Fraction':>10} | {'Timeline':>10} | {'Cost ($T)':>10} | {'Pareto?':>8}")
        for p in r['hybrid_sweep']:
            print(f"  {p['fraction']*100:>9.0f}% | {p['hybrid_timeline_yr']:>10.0f} | {p['cost_usd_trillion']:>10.2f} | {str(p['pareto_optimal']):>8}")


if __name__ == "__main__":
    main()
