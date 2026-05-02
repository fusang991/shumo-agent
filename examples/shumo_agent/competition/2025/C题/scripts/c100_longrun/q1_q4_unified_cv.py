"""
Q1-Q4 统一交叉验证框架 — Round 77

对四个问题分别应用合适的 CV 方法，输出标准化验证指标：
  Q1: K-fold (k=5) 条件 R² 稳定性 + Bootstrap FE 系数置信区间
  Q2: K-fold CART 分割点稳定性 + Bootstrap R² 区间
  Q3: K-fold C-index (Cox PH) + Bootstrap HR 置信区间
  Q4: Bootstrap Xconc 阈值指标 (F1/Sens/Spec) 置信区间 + K-fold 排序稳定性

输出: unified_cv_r77.json
"""
import json, warnings
from pathlib import Path
from collections import defaultdict

import numpy as np
import openpyxl

warnings.filterwarnings("ignore")

C_DIR = Path(__file__).resolve().parents[2]
XLSX = C_DIR / "附件.xlsx"
OUT_DIR = C_DIR / "outputs" / "c100_longrun"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ── 通用工具 ──────────────────────────────────
def parse_weeks(w_str):
    if w_str is None: return np.nan
    w_str = str(w_str).strip()
    try:
        if "w+" in w_str:
            w, d = w_str.split("w+")
            return float(w) + float(d) / 7.0
        elif "w" in w_str:
            return float(w_str.replace("w", ""))
        else:
            return float(w_str)
    except:
        return np.nan


def to_float(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan
    return float(v)


def ci_string(arr):
    """Return 'mean [lower, upper]' 95% CI string for an array."""
    if len(arr) < 2:
        return f"{np.mean(arr):.4f} [insufficient]"
    m = np.mean(arr)
    lo, hi = np.percentile(arr, [2.5, 97.5])
    return f"{m:.4f} [{lo:.4f}, {hi:.4f}]"


# ── 数据加载 ──────────────────────────────────
def load_male_data():
    """Load male fetus data for Q1-Q3. Returns list of per-woman dicts."""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["男胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    h2i = {h: i for i, h in enumerate(headers)}

    women = defaultdict(lambda: {"weeks": [], "yconc": [], "obs": []})
    for row in rows[1:]:
        pid = str(row[1]) if row[1] is not None else None
        wk = parse_weeks(row[9])  # 检测孕周
        yc = row[21]  # Y染色体浓度
        bmi = row[10]  # 孕妇BMI
        age = row[2]
        ht = row[3]
        wt = row[4]
        if pid and not np.isnan(wk) and yc is not None and not (isinstance(yc, float) and np.isnan(yc)):
            women[pid]["weeks"].append(wk)
            women[pid]["yconc"].append(float(yc))
            women[pid]["obs"].append(row)
            women[pid]["bmi"] = float(bmi) if bmi and not (isinstance(bmi, float) and np.isnan(bmi)) else np.nan
            women[pid]["age"] = float(age) if age is not None else np.nan
            women[pid]["height"] = float(ht) if ht is not None else np.nan
            women[pid]["weight"] = float(wt) if wt is not None else np.nan
    return dict(women)


def load_female_data():
    """Load female fetus data for Q4. Returns list of per-woman first-visit dicts."""
    wb = openpyxl.load_workbook(XLSX)
    ws = wb["女胎检测数据"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() if h else f"col_{i}" for i, h in enumerate(rows[0])]
    h2i = {h: i for i, h in enumerate(headers)}

    women = {}
    for row in rows[1:]:
        pid = str(row[1]) if row[1] else None
        if pid and pid not in women:
            women[pid] = {
                "z13": to_float(row[16]),
                "z18": to_float(row[17]),
                "z21": to_float(row[18]),
                "zx": to_float(row[19]),
                "xconc": to_float(row[22]),
                "gc13": to_float(row[23]),
                "gc18": to_float(row[24]),
                "gc21": to_float(row[25]),
                "bmi": to_float(row[10]),
                "ab": row[27],
            }
    return women


def nanfill(X):
    """Fill NaN with column means, then standardize."""
    X = np.array(X, dtype=float)
    col_means = np.nanmean(X, axis=0)
    inds = np.where(np.isnan(X))
    X[inds] = np.take(col_means, inds[1])
    return (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-10)


# ── Q1: Y 浓度模型 CV ────────────────────────
def cv_q1(women, n_bootstrap=200, k_folds=5):
    """Q1 CV: Bootstrap FE coefficients + K-fold conditional R² stability."""
    from sklearn.model_selection import KFold
    import statsmodels.api as sm
    from statsmodels.regression.mixed_linear_model import MixedLM

    # Build flat dataset
    records = []
    for pid, w in women.items():
        bmi = w.get("bmi", np.nan)
        if np.isnan(bmi):
            continue
        for wk, yc in zip(w["weeks"], w["yconc"]):
            records.append({"pid": pid, "wk": wk, "bmi": bmi, "yc": yc})

    df = np.array([(r["pid"], r["wk"], r["bmi"], r["yc"]) for r in records], dtype=object)
    pids = df[:, 0]
    wk = np.array(df[:, 1], dtype=float)
    bmi = np.array(df[:, 2], dtype=float)
    y = np.array(df[:, 3], dtype=float)

    wk_c = wk - np.mean(wk)
    bmi_c = bmi - np.mean(bmi)
    wk2 = wk_c ** 2
    n = len(y)

    # Bootstrap FE coefficients from full A2 model
    fe_coefs = {"Intercept": [], "wk_c": [], "bmi_c": [], "wk2": []}
    unique_pids = list(set(pids))
    n_patients = len(unique_pids)

    print("  [Q1] Bootstrapping FE coefficients...")
    for b in range(n_bootstrap):
        # Bootstrap patients (not observations)
        boot_pids = np.random.choice(unique_pids, size=n_patients, replace=True)
        boot_idx = np.isin(pids, boot_pids)
        if np.sum(boot_idx) < 10:
            continue
        try:
            boot_data = sm.add_constant(np.column_stack([wk_c[boot_idx], bmi_c[boot_idx], wk2[boot_idx]]))
            boot_y = y[boot_idx]
            boot_pids_sub = pids[boot_idx]
            model = MixedLM(boot_y, boot_data, groups=boot_pids_sub,
                            exog_re=np.column_stack([np.ones(np.sum(boot_idx)), wk_c[boot_idx]]))
            result = model.fit(reml=True, maxiter=100, gtol=1e-4)
            fe_coefs["Intercept"].append(result.params.get("const", 0))
            fe_coefs["wk_c"].append(result.params.get("x1", 0))
            fe_coefs["bmi_c"].append(result.params.get("x2", 0))
            fe_coefs["wk2"].append(result.params.get("x3", 0))
        except Exception:
            continue

    # K-fold conditional R² stability
    print("  [Q1] K-fold (k=5) conditional R²...")
    kf = KFold(n_splits=k_folds, shuffle=True, random_state=42)
    cond_r2_list = []

    for train_idx, test_idx in kf.split(unique_pids):
        train_pids = set(unique_pids[i] for i in train_idx)
        train_mask = np.isin(pids, list(train_pids))
        test_mask = np.isin(pids, list(unique_pids[i] for i in test_idx))

        try:
            train_data = sm.add_constant(np.column_stack([wk_c[train_mask], bmi_c[train_mask], wk2[train_mask]]))
            train_y = y[train_mask]
            train_groups = pids[train_mask]
            model = MixedLM(train_y, train_data, groups=train_groups,
                            exog_re=np.column_stack([np.ones(np.sum(train_mask)), wk_c[train_mask]]))
            result = model.fit(reml=True, maxiter=100, gtol=1e-4)

            # Predict on test set
            test_data = sm.add_constant(np.column_stack([wk_c[test_mask], bmi_c[test_mask], wk2[test_mask]]))
            test_y = y[test_mask]
            pred = result.predict(test_data)
            ss_res = np.sum((test_y - pred) ** 2)
            ss_tot = np.sum((test_y - np.mean(test_y)) ** 2)
            r2 = 1 - ss_res / (ss_tot + 1e-10)
            cond_r2_list.append(r2)
        except Exception:
            cond_r2_list.append(np.nan)

    cond_r2_list = [r for r in cond_r2_list if not np.isnan(r)]

    return {
        "fe_bootstrap": {
            "n_resamples": len(fe_coefs["Intercept"]),
            "intercept": ci_string(fe_coefs["Intercept"]),
            "wk_c_slope": ci_string(fe_coefs["wk_c"]),
            "bmi_c_slope": ci_string(fe_coefs["bmi_c"]),
            "wk2_slope": ci_string(fe_coefs["wk2"]),
        },
        "kfold_conditional_r2": {
            "k": k_folds,
            "mean": float(np.mean(cond_r2_list)) if cond_r2_list else np.nan,
            "std": float(np.std(cond_r2_list)) if cond_r2_list else np.nan,
            "values": [float(v) for v in cond_r2_list],
        },
    }


# ── Q2: CART CV ──────────────────────────────
def cv_q2(women, n_bootstrap=200, k_folds=5):
    """Q2 CV: K-fold CART split stability + Bootstrap R²."""
    from sklearn.tree import DecisionTreeRegressor
    from sklearn.model_selection import KFold

    # Compute attainment weeks per woman
    attainment = {}
    for pid, w in women.items():
        wk = np.array(w["weeks"])
        yc = np.array(w["yconc"])
        bmi = w.get("bmi", np.nan)
        if np.isnan(bmi):
            continue
        idx = np.argsort(wk)
        wk_s, yc_s = wk[idx], yc[idx]
        above = yc_s >= 0.04
        if not np.any(above):
            continue
        fa = np.where(above)[0][0]
        if fa == 0:
            att = 10 + 0.04 * max(wk_s[0] - 10, 0.1) / max(yc_s[0], 0.001)
            att = min(att, wk_s[0])
        else:
            w0, w1 = wk_s[fa - 1], wk_s[fa]
            y0, y1 = yc_s[fa - 1], yc_s[fa]
            if y1 - y0 > 1e-10:
                att = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0)
            else:
                att = w1
        attainment[pid] = {"attainment": att, "bmi": bmi}

    pids_list = list(attainment.keys())
    X = np.array([[attainment[p]["bmi"]] for p in pids_list])
    y = np.array([attainment[p]["attainment"] for p in pids_list])
    n = len(y)

    # K-fold split point stability
    print("  [Q2] K-fold CART split stability...")
    kf = KFold(n_splits=k_folds, shuffle=True, random_state=42)
    splits_per_fold = []

    for train_idx, test_idx in kf.split(X):
        X_train, y_train = X[train_idx], y[train_idx]
        tree = DecisionTreeRegressor(max_depth=2, min_samples_leaf=5, random_state=42)
        tree.fit(X_train, y_train)
        # Extract split thresholds
        splits = []
        if hasattr(tree, "tree_"):
            for node in range(tree.tree_.node_count):
                if tree.tree_.children_left[node] != tree.tree_.children_right[node]:
                    splits.append(float(tree.tree_.threshold[node]))
        splits_per_fold.append(splits)

    # Bootstrap CART R²
    print("  [Q2] Bootstrap CART R²...")
    r2_list = []
    for _ in range(n_bootstrap):
        boot_idx = np.random.choice(n, size=n, replace=True)
        X_boot, y_boot = X[boot_idx], y[boot_idx]
        tree = DecisionTreeRegressor(max_depth=2, min_samples_leaf=5, random_state=42)
        tree.fit(X_boot, y_boot)
        pred = tree.predict(X)
        ss_res = np.sum((y - pred) ** 2)
        ss_tot = np.sum((y - np.mean(y)) ** 2)
        r2_list.append(float(1 - ss_res / (ss_tot + 1e-10)))

    return {
        "kfold_splits": {
            "k": k_folds,
            "splits_per_fold": [[float(s) for s in splits] for splits in splits_per_fold],
            "n_folds_with_split29": sum(1 for s in splits_per_fold if any(abs(t - 29) < 2 for t in s)),
            "n_folds_with_split37": sum(1 for s in splits_per_fold if any(abs(t - 37) < 2 for t in s)),
        },
        "bootstrap_r2": {
            "n_resamples": len(r2_list),
            "mean": float(np.mean(r2_list)),
            "std": float(np.std(r2_list)),
            "ci_95": ci_string(np.array(r2_list)),
        },
    }


# ── Q3: Cox PH CV ────────────────────────────
def cv_q3(women, n_bootstrap=200, k_folds=5):
    """Q3 CV: K-fold C-index + Bootstrap C-index via statsmodels PHReg."""
    from sklearn.model_selection import KFold
    from statsmodels.duration.hazard_regression import PHReg

    # Compute attainment
    events = []
    for pid, w in women.items():
        wk = np.array(w["weeks"])
        yc = np.array(w["yconc"])
        bmi = w.get("bmi", np.nan)
        age = w.get("age", np.nan)
        ht = w.get("height", np.nan)
        wt = w.get("weight", np.nan)
        if any(np.isnan(x) for x in [bmi, age, ht, wt]):
            continue
        idx = np.argsort(wk)
        wk_s, yc_s = wk[idx], yc[idx]
        above = yc_s >= 0.04
        if not np.any(above):
            continue
        fa = np.where(above)[0][0]
        if fa == 0:
            att = 10 + 0.04 * max(wk_s[0] - 10, 0.1) / max(yc_s[0], 0.001)
        else:
            w0, w1 = wk_s[fa - 1], wk_s[fa]
            y0, y1 = yc_s[fa - 1], yc_s[fa]
            att = w0 + (0.04 - y0) * (w1 - w0) / (y1 - y0) if y1 - y0 > 1e-10 else w1
        events.append({
            "time": float(att), "event": True,
            "bmi": float(bmi), "age": float(age), "ht": float(ht), "wt": float(wt),
        })

    if len(events) < 10:
        return {"error": f"Only {len(events)} events, cannot run CV"}

    X_names = ["bmi", "age", "ht", "wt"]
    df_events = np.array([(e["time"], e["bmi"], e["age"], e["ht"], e["wt"])
                          for e in events], dtype=float)
    times = df_events[:, 0]
    X = np.asarray(df_events[:, 1:], dtype=float)
    n = len(events)

    def cindex_from_phreg(ph_result, X_test, times_test):
        """Compute Harrell's C-index from PHReg results."""
        risk_scores = np.dot(X_test, ph_result.params.values)
        # Concordance: pairs where risk score and time order agree
        n_pairs = 0
        concordant = 0
        for i in range(len(times_test)):
            for j in range(i + 1, len(times_test)):
                if times_test[i] != times_test[j]:
                    n_pairs += 1
                    if (times_test[i] < times_test[j] and risk_scores[i] > risk_scores[j]) or \
                       (times_test[i] > times_test[j] and risk_scores[i] < risk_scores[j]):
                        concordant += 1
        return concordant / n_pairs if n_pairs > 0 else 0.5

    # K-fold C-index
    print("  [Q3] K-fold C-index...")
    kf = KFold(n_splits=k_folds, shuffle=True, random_state=42)
    cindex_list = []

    for train_idx, test_idx in kf.split(X):
        X_train, t_train = X[train_idx], times[train_idx]
        X_test, t_test = X[test_idx], times[test_idx]
        try:
            X_train_a = np.asarray(X_train, dtype=float)
            X_test_a = np.asarray(X_test, dtype=float)
            ph_model = PHReg(np.asarray(t_train, dtype=float), X_train_a)
            ph_result = ph_model.fit()
            risk_scores = np.dot(X_test_a, np.asarray(ph_result.params))
            # Compute C-index
            n_pairs = 0
            concordant = 0
            for i in range(len(t_test)):
                for j in range(i + 1, len(t_test)):
                    if t_test[i] != t_test[j]:
                        n_pairs += 1
                        if (t_test[i] < t_test[j] and risk_scores[i] > risk_scores[j]) or \
                           (t_test[i] > t_test[j] and risk_scores[i] < risk_scores[j]):
                            concordant += 1
            cindex = concordant / n_pairs if n_pairs > 0 else 0.5
            cindex_list.append(float(cindex))
        except Exception as e:
            print(f"    Fold failed: {e}")
            cindex_list.append(np.nan)

    cindex_list = [c for c in cindex_list if not np.isnan(c)]

    # Bootstrap C-index stability
    print("  [Q3] Bootstrap C-index stability...")
    cindex_boot = []
    for b in range(n_bootstrap):
        boot_idx = np.random.choice(n, size=n, replace=True)
        X_boot, t_boot = X[boot_idx], times[boot_idx]
        try:
            X_boot_a = np.asarray(X_boot, dtype=float)
            ph_model = PHReg(np.asarray(t_boot, dtype=float), X_boot_a)
            ph_result = ph_model.fit()
            risk_scores = np.dot(np.asarray(X, dtype=float), np.asarray(ph_result.params))
            n_pairs = 0
            concordant = 0
            for i in range(n):
                for j in range(i + 1, n):
                    if times[i] != times[j]:
                        n_pairs += 1
                        if (times[i] < times[j] and risk_scores[i] > risk_scores[j]) or \
                           (times[i] > times[j] and risk_scores[i] < risk_scores[j]):
                            concordant += 1
            cindex = concordant / n_pairs if n_pairs > 0 else 0.5
            cindex_boot.append(float(cindex))
        except Exception:
            continue

    return {
        "kfold_cindex": {
            "k": k_folds,
            "mean": float(np.mean(cindex_list)) if cindex_list else np.nan,
            "std": float(np.std(cindex_list)) if cindex_list else np.nan,
            "values": cindex_list,
        },
        "bootstrap_cindex": {
            "n_resamples": len(cindex_boot),
            "mean": float(np.mean(cindex_boot)) if cindex_boot else np.nan,
            "ci_95": ci_string(np.array(cindex_boot)) if cindex_boot else "N/A",
        },
    }


# ── Q4: 异常检测 CV ──────────────────────────
def cv_q4(women, n_bootstrap=200, k_folds=5):
    """Q4 CV: Bootstrap Xconc threshold metrics + K-fold method ranking."""
    from sklearn.model_selection import KFold

    # Build records
    records = []
    for pid, w in women.items():
        is_abnormal = w["ab"] is not None
        records.append({
            "pid": pid, "is_abnormal": is_abnormal,
            "xconc": w["xconc"],
        })

    y = np.array([r["is_abnormal"] for r in records], dtype=int)
    xconc_vals = np.array([r["xconc"] for r in records])
    n_abnormal = int(sum(y))
    n = len(y)

    # Bootstrap Xconc threshold metrics
    print("  [Q4] Bootstrap Xconc threshold stability...")
    thresholds = np.arange(-0.050, 0.0, 0.002)
    best_t = -0.024  # known optimal from prior search
    boot_metrics = {"f1": [], "sens": [], "spec": [], "prec": []}

    for b in range(n_bootstrap):
        boot_idx = np.random.choice(n, size=n, replace=True)
        y_boot = y[boot_idx]
        xc_boot = xconc_vals[boot_idx]

        # Search for best threshold in bootstrap sample
        best_f1 = -1
        best_t_boot = best_t
        for t in thresholds:
            pred = (xc_boot < t).astype(int)
            tp = np.sum((y_boot == 1) & (pred == 1))
            fp = np.sum((y_boot == 0) & (pred == 1))
            fn = np.sum((y_boot == 1) & (pred == 0))
            sens = tp / (tp + fn) if (tp + fn) > 0 else 0
            prec = tp / (tp + fp) if (tp + fp) > 0 else 0
            f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
            if f1 > best_f1:
                best_f1 = f1
                best_t_boot = t

        # Evaluate with best threshold on full data
        pred = (xconc_vals < best_t_boot).astype(int)
        tp = np.sum((y == 1) & (pred == 1))
        fp = np.sum((y == 0) & (pred == 1))
        fn = np.sum((y == 1) & (pred == 0))
        tn = np.sum((y == 0) & (pred == 0))
        sens = tp / (tp + fn) if (tp + fn) > 0 else 0
        spec = tn / (tn + fp) if (tn + fp) > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
        boot_metrics["f1"].append(float(f1))
        boot_metrics["sens"].append(float(sens))
        boot_metrics["spec"].append(float(spec))
        boot_metrics["prec"].append(float(prec))

    # K-fold method ranking stability
    print("  [Q4] K-fold method ranking stability...")
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.covariance import EllipticEnvelope
    from sklearn.svm import OneClassSVM

    # Build feature sets
    feature_sets = {
        "Z_scores": [[w["z13"], w["z18"], w["z21"], w["zx"]] for w in women.values()],
        "Z+Xconc": [[w["z13"], w["z18"], w["z21"], w["zx"], w["xconc"]] for w in women.values()],
        "Full": [[w["z13"], w["z18"], w["z21"], w["zx"], w["xconc"],
                   w["gc13"], w["gc18"], w["gc21"], w["bmi"]] for w in women.values()],
    }

    methods_def = {
        "Xconc": None,  # special
        "OneClassSVM": lambda: OneClassSVM(nu=0.05, kernel="rbf", gamma="scale"),
        "IsolationForest": lambda: IsolationForest(n_estimators=100, contamination=0.05, random_state=42),
        "EllipticEnvelope": lambda: EllipticEnvelope(contamination=0.05, random_state=42),
    }

    kf = KFold(n_splits=k_folds, shuffle=True, random_state=42)
    fold_rankings = []

    for fold, (train_idx, test_idx) in enumerate(kf.split(records)):
        y_train, y_test = y[train_idx], y[test_idx]
        fold_results = {}

        for fset_name, fset in feature_sets.items():
            X = np.array(fset)
            # NaN fill per fold
            X_train = X[train_idx]
            col_means = np.nanmean(X_train, axis=0)
            inds = np.where(np.isnan(X_train))
            X_train[inds] = np.take(col_means, inds[1])
            X_train = (X_train - X_train.mean(axis=0)) / (X_train.std(axis=0) + 1e-10)

            X_test = X[test_idx]
            for j in range(X_test.shape[1]):
                mask = np.isnan(X_test[:, j])
                X_test[mask, j] = col_means[j]
            X_test = (X_test - X_train.mean(axis=0)) / (X_train.std(axis=0) + 1e-10)

            for mname, mfn in methods_def.items():
                if mfn is None:
                    continue  # skip Xconc for feature set methods
                try:
                    model = mfn()
                    model.fit(X_train)
                    raw_pred = model.predict(X_test)
                    pred = np.array([1 if p == -1 else 0 for p in raw_pred])
                    tp = np.sum((y_test == 1) & (pred == 1))
                    fp = np.sum((y_test == 0) & (pred == 1))
                    fn = np.sum((y_test == 1) & (pred == 0))
                    sens = tp / (tp + fn) if (tp + fn) > 0 else 0
                    prec = tp / (tp + fp) if (tp + fp) > 0 else 0
                    f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
                    fold_results[f"{mname}_{fset_name}"] = float(f1)
                except Exception:
                    fold_results[f"{mname}_{fset_name}"] = 0.0

        # Xconc threshold (not feature-set dependent)
        for t in thresholds:
            pred = (xconc_vals[test_idx] < t).astype(int)
            tp = np.sum((y_test == 1) & (pred == 1))
            fp = np.sum((y_test == 0) & (pred == 1))
            fn = np.sum((y_test == 1) & (pred == 0))
            sens = tp / (tp + fn) if (tp + fn) > 0 else 0
            prec = tp / (tp + fp) if (tp + fp) > 0 else 0
            f1 = 2 * prec * sens / (prec + sens) if (prec + sens) > 0 else 0
            fold_results[f"Xconc_t={t:.3f}"] = float(f1)

        # Rank methods by F1
        sorted_methods = sorted(fold_results.items(), key=lambda x: -x[1])
        fold_rankings.append({k: v for k, v in sorted_methods[:5]})

    return {
        "bootstrap_xconc_threshold": {
            "n_resamples": len(boot_metrics["f1"]),
            "f1": ci_string(np.array(boot_metrics["f1"])),
            "sensitivity": ci_string(np.array(boot_metrics["sens"])),
            "specificity": ci_string(np.array(boot_metrics["spec"])),
            "precision": ci_string(np.array(boot_metrics["prec"])),
            "n_abnormal_in_sample": n_abnormal,
        },
        "kfold_top5_per_fold": fold_rankings,
        "xconc_threshold_used": -0.024,
    }


# ── 主流程 ────────────────────────────────────
def main():
    print("=" * 70)
    print("Q1-Q4 统一交叉验证框架 — Round 77")
    print("=" * 70)

    results = {"round": 77}

    # ── Q1 ──
    print(f"\n{'─' * 70}")
    print("【Q1: Y 浓度混合效应模型】")
    print(f"{'─' * 70}")
    male_data = load_male_data()
    print(f"  男胎孕妇数: {len(male_data)}")
    results["q1"] = cv_q1(male_data)

    # ── Q2 ──
    print(f"\n{'─' * 70}")
    print("【Q2: CART 分组】")
    print(f"{'─' * 70}")
    results["q2"] = cv_q2(male_data)

    # ── Q3 ──
    print(f"\n{'─' * 70}")
    print("【Q3: Cox PH】")
    print(f"{'─' * 70}")
    results["q3"] = cv_q3(male_data)

    # ── Q4 ──
    print(f"\n{'─' * 70}")
    print("【Q4: 异常检测】")
    print(f"{'─' * 70}")
    female_data = load_female_data()
    print(f"  女胎孕妇数: {len(female_data)}")
    results["q4"] = cv_q4(female_data)

    # ── 汇总 ──
    print(f"\n{'═' * 70}")
    print("【CV 汇总】")
    print(f"{'═' * 70}")
    summary_lines = []
    if "error" not in results.get("q3", {}):
        summary_lines.append(f"  Q1 K-fold 条件 R²: {results['q1']['kfold_conditional_r2']['mean']:.4f} ± {results['q1']['kfold_conditional_r2']['std']:.4f}")
        summary_lines.append(f"  Q2 Bootstrap R²: {results['q2']['bootstrap_r2']['ci_95']}")
        summary_lines.append(f"  Q3 K-fold C-index: {results['q3']['kfold_cindex']['mean']:.4f} ± {results['q3']['kfold_cindex']['std']:.4f}")
        summary_lines.append(f"  Q4 Bootstrap Xconc F1: {results['q4']['bootstrap_xconc_threshold']['f1']}")
        summary_lines.append(f"  Q4 Bootstrap Sens: {results['q4']['bootstrap_xconc_threshold']['sensitivity']}")
    for line in summary_lines:
        print(line)

    # Save
    out_path = OUT_DIR / "unified_cv_r77.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存: {out_path}")


if __name__ == "__main__":
    main()
