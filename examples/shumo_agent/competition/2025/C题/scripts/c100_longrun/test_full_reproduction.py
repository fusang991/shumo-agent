"""
C题 全流程独立复现测试 — 长周期实验 Round 61
================================================
功能:
  1. 备份现有 JSON 输出文件
  2. 依次运行所有求解器 (subprocess), 保持 seed=42
  3. 将新输出与备份的 JSON 基准进行数值一致性比较
  4. 容忍度: 确定型模型 rtol=1e-4, 随机模型 rtol=1e-2
  5. 恢复原始文件
  6. 生成机器可读复现报告

用法:
  python test_full_reproduction.py [--quick] [--keep-new]

--quick:     只运行关键求解器 (Q1增强, Q2修正, Q3精化, Q4精化)
--keep-new:  保留新生成的结果 (不恢复原始文件)
"""
import sys, json, os, subprocess, time, shutil, traceback
from pathlib import Path

C_DIR = Path(__file__).resolve().parents[2]
SCRIPT_DIR = C_DIR / "scripts" / "c100_longrun"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
BACKUP_DIR = OUT_DIR / ".reproduction_backup"

# ── 求解器注册表 ──
SOLVERS = [
    {
        "name": "Q1 基线",
        "script": "solve_q1_baseline.py",
        "outputs": ["q1_baseline_comparison.json"],
        "check_keys": {
            "q1_baseline_comparison.json": [
                ("model_a.n_individuals", 0, int),
            ]
        },
    },
    {
        "name": "Q1 增强",
        "script": "solve_q1_enhanced.py",
        "outputs": ["q1_enhanced_comparison.json"],
        "check_keys": {
            "q1_enhanced_comparison.json": [
                ("conditional_r2", 1e-4, float),
                ("n_individuals", 0, int),
            ]
        },
    },
    {
        "name": "Q2 基线",
        "script": "solve_q2_baseline.py",
        "outputs": ["q2_baseline_comparison.json"],
        "check_keys": {
            "q2_baseline_comparison.json": [
                ("n_women", 0, int),
            ]
        },
    },
    {
        "name": "Q2 左删失修正",
        "script": "solve_q2_corrected_leftcensoring.py",
        "outputs": ["q2_corrected_leftcensoring.json"],
        "check_keys": {
            "q2_corrected_leftcensoring.json": [
                ("comparison_by_method.lower_10w0.median", 1e-3, float),
                ("comparison_by_method.upper_first_obs.median", 1e-3, float),
                ("n_women", 0, int),
            ]
        },
    },
    {
        "name": "Q2 精化",
        "script": "solve_q2_refined.py",
        "outputs": ["q2_results.json"],
        "check_keys": {
            "q2_results.json": [
                ("n_total_women", 0, int),
                ("overall_median_attainment_week", 1e-3, float),
                ("groups.0.attainment_week_median", 1e-3, float),
            ]
        },
    },
    {
        "name": "Q3 基线",
        "script": "solve_q3.py",
        "outputs": ["q3_results.json"],
        "check_keys": {
            "q3_results.json": [
                ("n_women", 0, int),
            ]
        },
    },
    {
        "name": "Q3 左删失修正",
        "script": "solve_q3_corrected_leftcensoring.py",
        "outputs": ["q3_corrected_leftcensoring.json"],
        "check_keys": {
            "q3_corrected_leftcensoring.json": [
                ("n_women", 0, int),
                ("groups_interval.0.bmi_range", 0, str),
            ]
        },
    },
    {
        "name": "Q3 精化",
        "script": "solve_q3_refined.py",
        "outputs": ["q3_refined_results.json"],
        "check_keys": {
            "q3_refined_results.json": [
                ("n_women", 0, int),
                ("random_forest.cv_r2", 1e-2, float),
            ]
        },
    },
    {
        "name": "Q4 基线",
        "script": "solve_q4_baseline.py",
        "outputs": ["q4_results.json"],
        "check_keys": {
            "q4_results.json": [
                ("n_women", 0, int),
            ]
        },
    },
    {
        "name": "Q4 精化",
        "script": "solve_q4_refined.py",
        "outputs": ["q4_refined_results.json"],
        "check_keys": {
            "q4_refined_results.json": [
                ("n_women", 0, int),
                ("class_distribution.normal", 0, int),
                ("class_distribution.abnormal", 0, int),
            ]
        },
    },
    {
        "name": "Q3 Cox PH",
        "script": "solve_q3_cox_ph.py",
        "outputs": ["q3_cox_ph_r52.json"],
        "check_keys": {
            "q3_cox_ph_r52.json": [
                ("cox_ph_multivariate.coefficients.BMI.beta", 1e-3, float),
                ("cox_ph_multivariate.lr_p_value", 1e-4, float),
                ("logrank_tests.CART_merged.p_value", 1e-4, float),
            ]
        },
    },
    {
        "name": "Q3 风险修正",
        "script": "solve_q3_risk_fixed.py",
        "outputs": ["q3_risk_fixed_results.json"],
        "check_keys": {
            "q3_risk_fixed_results.json": [
                ("groups.0.adopted_method.optimal_nipt_week", 1e-3, float),
                ("n_women", 0, int),
            ]
        },
    },
    {
        "name": "Q4 Mahalanobis",
        "script": "solve_q4_mahalanobis.py",
        "outputs": ["q4_mahalanobis_results.json"],
        "check_keys": {
            "q4_mahalanobis_results.json": [
                ("methods.xconc_threshold.sensitivity", 1e-3, float),
                ("methods.xconc_threshold.specificity", 1e-3, float),
            ]
        },
    },
    {
        "name": "Q4 组合阈值搜索",
        "script": "q4_combined_threshold_search.py",
        "outputs": ["q4_combined_threshold_search.json"],
        "check_keys": {
            "q4_combined_threshold_search.json": [
                ("best_OR_rule.xc_t", 1e-3, float),
                ("best_OR_rule.f1", 1e-3, float),
            ]
        },
    },
    {
        "name": "Q4 类型特异性分析",
        "script": "q4_type_specific_analysis.py",
        "outputs": ["q4_type_specific_analysis.json"],
        "check_keys": {
            "q4_type_specific_analysis.json": [
                ("n_women", 0, int),
            ]
        },
    },
]

QUICK_SOLVERS = {"Q1 增强", "Q2 左删失修正", "Q2 精化", "Q3 精化", "Q4 精化", "Q3 Cox PH", "Q3 风险修正", "Q4 组合阈值搜索", "Q4 Mahalanobis"}


def json_get(data, key_path, default=None):
    keys = key_path.split(".")
    val = data
    for k in keys:
        if isinstance(val, dict):
            val = val.get(k, default)
        elif isinstance(val, list) and k.isdigit():
            val = val[int(k)] if int(k) < len(val) else default
        else:
            return default
    return val


def backup_outputs(solver):
    """备份求解器的输出文件"""
    backed_up = []
    for out_file in solver["outputs"]:
        src = OUT_DIR / out_file
        if src.exists():
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            dst = BACKUP_DIR / out_file
            shutil.copy2(src, dst)
            backed_up.append(out_file)
    return backed_up


def restore_outputs(backed_up):
    """恢复原始输出文件"""
    for out_file in backed_up:
        src = BACKUP_DIR / out_file
        dst = OUT_DIR / out_file
        if src.exists():
            shutil.copy2(src, dst)


def run_solver(solver):
    """运行单个求解器脚本"""
    script_path = SCRIPT_DIR / solver["script"]
    if not script_path.exists():
        return {"status": "SKIP", "message": f"脚本不存在: {script_path}"}

    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True, text=True, timeout=600,
            cwd=str(SCRIPT_DIR),
        )
        if result.returncode != 0:
            stderr_tail = result.stderr[-500:] if result.stderr else ""
            stdout_tail = result.stdout[-500:] if result.stdout else ""
            return {"status": "FAIL", "message": f"退出码 {result.returncode}",
                    "stderr": stderr_tail, "stdout": stdout_tail}
        return {"status": "OK"}
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "message": "超过 600s 超时限制"}
    except Exception as e:
        return {"status": "ERROR", "message": str(e), "traceback": traceback.format_exc()}


class CompareResult:
    """比较结果封装"""
    def __init__(self):
        self.mismatches = []
        self.matches = []
        self.errors = []

    def add_match(self, desc):
        self.matches.append(desc)

    def add_mismatch(self, desc, ref, new, diff, tol):
        self.mismatches.append({"desc": desc, "ref": ref, "new": new, "diff": diff, "tol": tol})

    def add_error(self, desc, msg):
        self.errors.append({"desc": desc, "msg": msg})

    @property
    def all_pass(self):
        return len(self.mismatches) == 0 and len(self.errors) == 0


def compare_outputs(solver, backed_up):
    """比较新输出与备份"""
    result = CompareResult()

    for out_file in solver["outputs"]:
        new_path = OUT_DIR / out_file
        ref_path = BACKUP_DIR / out_file

        if not new_path.exists():
            result.add_error(out_file, "新输出文件不存在")
            continue
        if out_file not in backed_up or not ref_path.exists():
            result.add_error(out_file, "备份文件不存在, 无法比较")
            continue

        try:
            with open(new_path) as f:
                new_data = json.load(f)
            with open(ref_path) as f:
                ref_data = json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            result.add_error(out_file, f"JSON解析错误: {e}")
            continue

        # 文件大小检查
        new_size = os.path.getsize(new_path)
        ref_size = os.path.getsize(ref_path)
        size_ratio = new_size / max(ref_size, 1)
        if size_ratio < 0.8 or size_ratio > 1.2:
            result.add_mismatch(f"{out_file}.filesize", ref_size, new_size,
                                abs(new_size - ref_size) / max(ref_size, 1), 0.2)
            continue  # Size mismatch is fatal

        # 关键值检查
        checks = solver.get("check_keys", {}).get(out_file, [])
        for key_path, tol, val_type in checks:
            ref_val = json_get(ref_data, key_path)
            new_val = json_get(new_data, key_path)

            if ref_val is None and new_val is None:
                result.add_match(f"{out_file}.{key_path}: 均为空")
                continue

            ref_str, new_str = str(ref_val), str(new_val)

            if val_type == str:
                if ref_str == new_str:
                    result.add_match(f"{out_file}.{key_path}: {ref_str} == {new_str}")
                else:
                    result.add_mismatch(f"{out_file}.{key_path}", ref_str, new_str, 999, tol)
            elif val_type in (float, int):
                try:
                    ref_f, new_f = float(ref_val), float(new_val)
                    # Exactly equal (common for integers and identical floats)
                    if ref_f == new_f:
                        result.add_match(f"{out_file}.{key_path}: {ref_f} == {new_f}")
                    elif abs(ref_f) < 1e-12 and abs(new_f) < 1e-12:
                        result.add_match(f"{out_file}.{key_path}: 均为 0")
                    elif abs(ref_f) < 1e-12:
                        diff = abs(new_f - ref_f)
                        if diff <= tol:
                            result.add_match(f"{out_file}.{key_path}: {ref_f} ≈ {new_f} (absΔ={diff:.6g})")
                        else:
                            result.add_mismatch(f"{out_file}.{key_path}", ref_f, new_f, diff, tol)
                    else:
                        rel_diff = abs(new_f - ref_f) / abs(ref_f)
                        if rel_diff <= tol:
                            result.add_match(f"{out_file}.{key_path}: {ref_f} ≈ {new_f} (relΔ={rel_diff:.6g})")
                        else:
                            result.add_mismatch(f"{out_file}.{key_path}", ref_f, new_f, rel_diff, tol)
                except (ValueError, TypeError):
                    result.add_error(f"{out_file}.{key_path}", f"无法转为数值: ref={ref_val}, new={new_val}")

    return result


def main():
    import argparse
    parser = argparse.ArgumentParser(description="C题 全流程复现测试")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--keep-new", action="store_true")
    args = parser.parse_args()

    print("=" * 70)
    print("C题 全流程独立复现测试 — Round 26")
    print("=" * 70)

    # 筛选求解器
    solvers_to_run = [s for s in SOLVERS if not s.get("skip", False)]
    if args.quick:
        solvers_to_run = [s for s in solvers_to_run if s["name"] in QUICK_SOLVERS]
    print(f"运行 {len(solvers_to_run)} 个求解器")

    # 清理旧备份
    if BACKUP_DIR.exists():
        shutil.rmtree(BACKUP_DIR)

    summary = {
        "round": 61,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total": len(solvers_to_run),
        "passed": 0,
        "failed": 0,
        "skipped": 0,
        "details": {},
        "overall_status": "PASS",
    }

    for solver in solvers_to_run:
        name = solver["name"]
        print(f"\n  ── {name} ──")

        # Backup
        backed_up = backup_outputs(solver)
        if not backed_up:
            print(f"  ⚠ 无现有输出文件可备份, 跳过")
            summary["skipped"] += 1
            summary["details"][name] = {"status": "SKIP", "reason": "无现有输出"}
            continue

        # Run
        run_result = run_solver(solver)
        if run_result["status"] != "OK":
            print(f"  ✗ 运行失败: {run_result.get('message', '')}")
            if run_result.get("stderr"):
                print(f"    stderr: {run_result['stderr']}")
            summary["failed"] += 1
            summary["details"][name] = {"status": "RUN_FAIL", "message": run_result.get("message")}
            restore_outputs(backed_up)
            continue

        print(f"  ✓ 运行成功")

        # Compare
        comp = compare_outputs(solver, backed_up)

        for m in comp.matches:
            print(f"    ✓ {m}")
        for m in comp.mismatches:
            print(f"    ✗ {m['desc']}: ref={m['ref']}, new={m['new']}, Δ={m['diff']:.6g} (tol={m['tol']})")
        for e in comp.errors:
            print(f"    ⚠ {e['desc']}: {e['msg']}")

        if comp.all_pass:
            print(f"  ✓ 验证通过")
            summary["passed"] += 1
        else:
            print(f"  ✗ 验证不通过")
            summary["failed"] += 1

        summary["details"][name] = {
            "status": "PASS" if comp.all_pass else "NUM_FAIL",
            "matches": len(comp.matches),
            "mismatches": comp.mismatches,
            "errors": comp.errors,
        }

        # Restore unless --keep-new
        if not args.keep_new:
            restore_outputs(backed_up)

    # Clean up backup dir
    if BACKUP_DIR.exists() and not args.keep_new:
        shutil.rmtree(BACKUP_DIR)

    # ── Summary ──
    print("\n" + "=" * 70)
    print(f"结果: {summary['passed']} 通过, {summary['failed']} 失败, {summary['skipped']} 跳过")
    summary["overall_status"] = "PASS" if summary["failed"] == 0 else "FAIL"

    # ── Save report ──
    report_json = OUT_DIR / "reproduction_report_r26.json"
    with open(report_json, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False, default=str)
    print(f"报告: {report_json}")

    # ── Markdown summary ──
    lines = [
        "# Round 26 全流程复现测试报告",
        "",
        f"**时间**: {summary['timestamp']}",
        f"**求解器**: {summary['passed']}/{summary['total']} 通过, {summary['failed']} 失败, {summary['skipped']} 跳过",
        f"**状态**: {'✅ 全部通过' if summary['failed'] == 0 else '❌ 存在失败'}",
        "",
        "## 详细结果",
    ]
    for name, d in summary["details"].items():
        if d.get("status") == "PASS":
            lines.append(f"\n### {name} ✅")
        elif d.get("status") == "SKIP":
            lines.append(f"\n### {name} ⏭️ {d.get('reason', '')}")
        elif d.get("status") == "RUN_FAIL":
            lines.append(f"\n### {name} ❌ {d.get('message', '')}")
        else:
            lines.append(f"\n### {name} ❌ 数值不匹配")
            for m in d.get("mismatches", []):
                lines.append(f"- {m['desc']}: ref={m['ref']}, new={m['new']}, Δ={m['diff']:.6g}")
            for e in d.get("errors", []):
                lines.append(f"- ⚠ {e['desc']}: {e['msg']}")

    report_md = OUT_DIR / "reproduction_report_r26.md"
    with open(report_md, "w") as f:
        f.write("\n".join(lines))
    print(f"摘要: {report_md}")

    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
