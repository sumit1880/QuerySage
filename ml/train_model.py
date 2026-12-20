import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, KFold

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.plan_features import FEATURE_NAMES  # noqa: E402

DATA_CSV = ROOT / "ml" / "benchmark_data.csv"
MODEL_PATH = ROOT / "ml" / "random_forest_model.joblib"
METRICS_PATH = ROOT / "ml" / "model_metrics.json"

RF_PARAMS = {
    "n_estimators": 200,
    "random_state": 42,
    "min_samples_leaf": 2,
    "n_jobs": -1,
}


def _medape_pct(y_true_ms: np.ndarray, y_pred_ms: np.ndarray) -> float:
    denom = np.maximum(y_true_ms, 1e-6)
    return float(np.median(np.abs(y_true_ms - y_pred_ms) / denom) * 100.0)


def _compute_metrics(
    y_true_log: np.ndarray,
    y_pred_log: np.ndarray,
) -> dict[str, float]:
    y_true_ms = np.expm1(y_true_log)
    y_pred_ms = np.clip(np.expm1(y_pred_log), 0.0, None)
    ratio = y_pred_ms / np.maximum(y_true_ms, 1e-6)
    within_2x = float(np.mean((ratio >= 0.5) & (ratio <= 2.0)))
    return {
        "mae_ms": round(float(mean_absolute_error(y_true_ms, y_pred_ms)), 3),
        "rmse_ms": round(float(root_mean_squared_error(y_true_ms, y_pred_ms)), 3),
        "r2_ms": round(float(r2_score(y_true_ms, y_pred_ms)), 4),
        "r2_log": round(float(r2_score(y_true_log, y_pred_log)), 4),
        "medape_pct": round(_medape_pct(y_true_ms, y_pred_ms), 2),
        "within_2x": round(within_2x, 4),
    }


def _evaluate_cv(
    X: pd.DataFrame,
    y_log: np.ndarray,
    groups: pd.Series,
    splitter,
    is_group: bool = True,
) -> dict[str, dict]:
    oof_rf = np.zeros(len(X), dtype=float)
    oof_cost = np.zeros(len(X), dtype=float)
    oof_median = np.zeros(len(X), dtype=float)

    fold_metrics: dict[str, list[dict[str, float]]] = {
        "random_forest": [],
        "linear_cost_baseline": [],
        "median_baseline": [],
    }

    split_iter = splitter.split(X, y_log, groups) if is_group else splitter.split(X, y_log)
    cost_col = np.log1p(X["total_cost"].to_numpy(dtype=float)).reshape(-1, 1)

    for train_idx, test_idx in split_iter:
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y_log[train_idx], y_log[test_idx]

        rf = RandomForestRegressor(**RF_PARAMS)
        rf.fit(X_train, y_train)
        pred_rf = rf.predict(X_test)
        oof_rf[test_idx] = pred_rf
        fold_metrics["random_forest"].append(_compute_metrics(y_test, pred_rf))

        lr = LinearRegression()
        lr.fit(cost_col[train_idx], y_train)
        pred_cost = lr.predict(cost_col[test_idx])
        oof_cost[test_idx] = pred_cost
        fold_metrics["linear_cost_baseline"].append(_compute_metrics(y_test, pred_cost))

        med_val = float(np.median(y_train))
        pred_med = np.full(len(test_idx), med_val, dtype=float)
        oof_median[test_idx] = pred_med
        fold_metrics["median_baseline"].append(_compute_metrics(y_test, pred_med))

    oof_map = {
        "random_forest": oof_rf,
        "linear_cost_baseline": oof_cost,
        "median_baseline": oof_median,
    }
    summary: dict[str, dict] = {}
    for name, oof_log in oof_map.items():
        overall = _compute_metrics(y_log, oof_log)
        maes = [m["mae_ms"] for m in fold_metrics[name]]
        r2_logs = [m["r2_log"] for m in fold_metrics[name]]
        summary[name] = {
            "overall": overall,
            "fold_mae_ms_mean": round(float(np.mean(maes)), 3),
            "fold_mae_ms_std": round(float(np.std(maes)), 3),
            "fold_r2_log_mean": round(float(np.mean(r2_logs)), 4),
            "fold_r2_log_std": round(float(np.std(r2_logs)), 4),
            "oof_pred_log": oof_log,
        }
    return summary


def main() -> None:
    df = pd.read_csv(DATA_CSV)

    for col in FEATURE_NAMES:
        assert col in df.columns, f"Missing feature column: {col}"
        lower = col.lower()
        for banned in ("actual", "execution", "time", "buffer"):
            assert banned not in lower, f"Disallowed keyword {banned!r} in feature {col!r}"

    X = df[FEATURE_NAMES].copy()
    assert list(X.columns) == FEATURE_NAMES
    assert not X.isna().any().any(), "Feature matrix contains NaN values"

    y_ms = df["execution_time_ms"].to_numpy(dtype=float)
    assert not np.isnan(y_ms).any(), "Target contains NaN values"
    y_log = np.log1p(y_ms)
    groups = df["template_id"]

    gkf = GroupKFold(n_splits=5)
    group_res = _evaluate_cv(X, y_log, groups, gkf, is_group=True)

    # Leaky split kept only for explicit comparison against grouped generalization.
    skf = KFold(n_splits=5, shuffle=True, random_state=42)
    leaky_res = _evaluate_cv(X, y_log, groups, skf, is_group=False)

    rf_oof_ms = np.clip(np.expm1(group_res["random_forest"]["oof_pred_log"]), 0.0, None)
    per_template = []
    for tid, grp in df.groupby("template_id"):
        idx = grp.index.to_numpy()
        t_true = y_ms[idx]
        t_pred = rf_oof_ms[idx]
        per_template.append(
            {
                "template_id": tid,
                "rows": int(len(idx)),
                "mae_ms": round(float(mean_absolute_error(t_true, t_pred)), 3),
                "medape_pct": round(_medape_pct(t_true, t_pred), 2),
                "actual_median_ms": round(float(np.median(t_true)), 3),
            }
        )
    per_template_sorted = sorted(per_template, key=lambda r: r["mae_ms"], reverse=True)

    final_rf = RandomForestRegressor(**RF_PARAMS)
    final_rf.fit(X, y_log)

    importances = [
        {"feature": name, "importance": round(float(imp), 6)}
        for name, imp in sorted(
            zip(FEATURE_NAMES, final_rf.feature_importances_),
            key=lambda pair: pair[1],
            reverse=True,
        )
    ]

    cost_range = {
        "min": float(X["total_cost"].min()),
        "max": float(X["total_cost"].max()),
    }

    artifact = {
        "model": final_rf,
        "feature_names": list(FEATURE_NAMES),
        "log_target": True,
        "sklearn_version": sklearn.__version__,
        "trained_rows": int(len(df)),
        "training_total_cost_range": cost_range,
    }
    joblib.dump(artifact, MODEL_PATH)

    spread = (df["time_max_ms"] - df["time_min_ms"]) / df["execution_time_ms"].replace(0, np.nan)
    metrics_payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "algorithm": "RandomForestRegressor",
        "config": {
            "n_estimators": RF_PARAMS["n_estimators"],
            "random_state": RF_PARAMS["random_state"],
            "min_samples_leaf": RF_PARAMS["min_samples_leaf"],
            "target": "log1p(execution_time_ms)",
            "cv": "GroupKFold(n_splits=5, group=template_id)",
        },
        "dataset": {
            "rows": int(len(df)),
            "states": sorted(df["state"].unique().tolist()),
            "templates": int(df["template_id"].nunique()),
            "noise_median_relative_spread": round(float(spread.median()), 4),
            "training_total_cost_range": cost_range,
        },
        "group_kfold_results": {
            name: {k: v for k, v in vals.items() if k != "oof_pred_log"}
            for name, vals in group_res.items()
        },
        "leaky_shuffled_kfold_not_used_for_reporting": {
            k: v for k, v in leaky_res["random_forest"].items() if k != "oof_pred_log"
        },
        "per_template_rf": sorted(per_template, key=lambda r: r["template_id"]),
        "worst_5_templates_by_mae": per_template_sorted[:5],
        "feature_importances": importances,
    }
    METRICS_PATH.write_text(json.dumps(metrics_payload, indent=2) + "\n", encoding="utf-8")

    print("=== GROUPKFOLD (5 SPLITS BY template_id) ===")
    for name in ("random_forest", "linear_cost_baseline", "median_baseline"):
        m = metrics_payload["group_kfold_results"][name]
        ov = m["overall"]
        print(
            f"{name:22s} | MAE={ov['mae_ms']:8.3f}ms (fold {m['fold_mae_ms_mean']:.3f} +/- {m['fold_mae_ms_std']:.3f}) "
            f"| RMSE={ov['rmse_ms']:8.3f}ms | R2_ms={ov['r2_ms']:7.4f} "
            f"| R2_log={ov['r2_log']:7.4f} (fold {m['fold_r2_log_mean']:.4f} +/- {m['fold_r2_log_std']:.4f}) "
            f"| MedAPE={ov['medape_pct']:6.2f}% | within_2x={ov['within_2x']:.4f}"
        )
    print(f"\nTraining total_cost range: min={cost_range['min']}, max={cost_range['max']}")

    lk = metrics_payload["leaky_shuffled_kfold_not_used_for_reporting"]
    lkov = lk["overall"]
    print(
        "\n=== SHUFFLED KFOLD (NOT USED FOR REPORTING) ===\n"
        f"random_forest_leaky    | MAE={lkov['mae_ms']:8.3f}ms (fold {lk['fold_mae_ms_mean']:.3f} +/- {lk['fold_mae_ms_std']:.3f}) "
        f"| RMSE={lkov['rmse_ms']:8.3f}ms | R2_ms={lkov['r2_ms']:7.4f} "
        f"| R2_log={lkov['r2_log']:7.4f} (fold {lk['fold_r2_log_mean']:.4f} +/- {lk['fold_r2_log_std']:.4f}) "
        f"| MedAPE={lkov['medape_pct']:6.2f}% | within_2x={lkov['within_2x']:.4f}"
    )

    print("\n=== PER-TEMPLATE RF RESULTS (GROUPKFOLD OOF) ===")
    for r in metrics_payload["per_template_rf"]:
        print(
            f"  {r['template_id']} (n={r['rows']:2d}): MAE={r['mae_ms']:8.3f}ms | "
            f"MedAPE={r['medape_pct']:6.2f}% | actual_med={r['actual_median_ms']:8.3f}ms"
        )

    print("\n=== 5 WORST TEMPLATES BY MAE ===")
    for r in metrics_payload["worst_5_templates_by_mae"]:
        print(
            f"  {r['template_id']}: MAE={r['mae_ms']:8.3f}ms | MedAPE={r['medape_pct']:6.2f}%"
        )

    print("\n=== FEATURE IMPORTANCES (TOP 10) ===")
    for item in importances[:10]:
        print(f"  {item['feature']:20s}: {item['importance']:.6f}")


if __name__ == "__main__":
    main()
