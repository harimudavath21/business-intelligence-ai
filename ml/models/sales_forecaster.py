"""Multi-model sales forecasting training, comparison, persistence, and prediction."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from config.settings import get_settings
from ml.evaluation.metrics import chronological_split, compute_regression_metrics
from ml.feature_engineering.features import (
    FEATURE_COLUMNS,
    create_time_series_features,
)

MIN_FULL_ML_HISTORY_DAYS = 45
MIN_STATISTICAL_HISTORY_DAYS = 21


def _candidate_models() -> dict[str, Any]:
    return {
        "Linear Regression": Pipeline(
            [("scaler", StandardScaler()), ("model", Ridge(alpha=1.0))]
        ),
        "Random Forest": RandomForestRegressor(
            n_estimators=180, max_depth=8, min_samples_leaf=3, random_state=42, n_jobs=-1
        ),
        "Gradient Boosting": GradientBoostingRegressor(
            n_estimators=180,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.85,
            random_state=42,
        ),
        "XGBoost": XGBRegressor(
            n_estimators=220,
            max_depth=4,
            learning_rate=0.04,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=2,
        ),
    }


def artifact_path_for_business(business_id: int) -> Path:
    """Return Joblib artifact path isolated per business_id."""
    artifacts_dir = Path(get_settings().MODEL_ARTIFACTS_DIR)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    return artifacts_dir / f"sales_forecaster_biz_{business_id}.joblib"


def train_and_evaluate_sales_models(
    daily_df: pd.DataFrame,
    business_id: int,
    save_artifact: bool = True,
) -> dict[str, Any]:
    """Train, chronologically evaluate, compare, and persist the best sales forecasting model."""
    if daily_df is None or len(daily_df) < MIN_FULL_ML_HISTORY_DAYS:
        raise ValueError(
            f"At least {MIN_FULL_ML_HISTORY_DAYS} daily observations are required for full ML model training "
            f"(received {0 if daily_df is None else len(daily_df)})."
        )

    featured = create_time_series_features(daily_df, target_col="revenue")
    model_df = featured.dropna(subset=FEATURE_COLUMNS + ["revenue"]).reset_index(drop=True)
    if len(model_df) < 16:
        raise ValueError(
            "Insufficient non-null feature rows after lag construction to train forecasting models."
        )

    train_df, val_df, test_df = chronological_split(model_df, train_ratio=0.70, val_ratio=0.15)
    X_train, y_train = train_df[FEATURE_COLUMNS], train_df["revenue"]
    X_val, y_val = val_df[FEATURE_COLUMNS], val_df["revenue"]
    X_test, y_test = test_df[FEATURE_COLUMNS], test_df["revenue"]

    comparison_results: list[dict[str, Any]] = []
    fitted_candidates: dict[str, Any] = {}
    val_residuals: dict[str, np.ndarray] = {}

    for name, estimator in _candidate_models().items():
        estimator.fit(X_train, y_train)
        val_pred = np.clip(estimator.predict(X_val), 0.0, None)
        test_pred = np.clip(estimator.predict(X_test), 0.0, None)

        val_metrics = compute_regression_metrics(y_val, val_pred)
        test_metrics = compute_regression_metrics(y_test, test_pred)

        comparison_results.append(
            {
                "model_name": name,
                "val_mae": val_metrics["mae"],
                "val_rmse": val_metrics["rmse"],
                "val_wape": val_metrics["wape"],
                "val_r2": val_metrics["r2"],
                "test_mae": test_metrics["mae"],
                "test_rmse": test_metrics["rmse"],
                "test_wape": test_metrics["wape"],
                "test_r2": test_metrics["r2"],
            }
        )
        fitted_candidates[name] = estimator
        val_residuals[name] = y_val.to_numpy(dtype=float) - val_pred

    # Select winning model strictly by lowest validation RMSE
    comparison_results.sort(key=lambda r: (r["val_rmse"], r["val_mae"]))
    best_summary = comparison_results[0]
    best_model_name = best_summary["model_name"]

    # Estimate empirical prediction interval width from validation+test residuals of best model
    best_eval_est = fitted_candidates[best_model_name]
    combined_eval_X = pd.concat([X_val, X_test], ignore_index=True)
    combined_eval_y = pd.concat([y_val, y_test], ignore_index=True).to_numpy(dtype=float)
    eval_preds = np.clip(best_eval_est.predict(combined_eval_X), 0.0, None)
    residual_std = float(np.std(combined_eval_y - eval_preds)) if len(eval_preds) > 1 else 0.0

    # Refit winning architecture on full historical feature set for future inference
    final_model = _candidate_models()[best_model_name]
    final_model.fit(model_df[FEATURE_COLUMNS], model_df["revenue"])

    feature_importances: list[dict[str, float | str]] = []
    if hasattr(final_model, "feature_importances_"):
        importances = final_model.feature_importances_
        pairs = sorted(
            zip(FEATURE_COLUMNS, importances), key=lambda x: x[1], reverse=True
        )[:10]
        feature_importances = [
            {"feature": col, "importance": round(float(val), 4)} for col, val in pairs
        ]
    elif hasattr(final_model, "named_steps") and hasattr(
        final_model.named_steps.get("model"), "coef_"
    ):
        coefs = np.abs(final_model.named_steps["model"].coef_)
        total = float(np.sum(coefs)) or 1.0
        pairs = sorted(
            zip(FEATURE_COLUMNS, coefs / total), key=lambda x: x[1], reverse=True
        )[:10]
        feature_importances = [
            {"feature": col, "importance": round(float(val), 4)} for col, val in pairs
        ]

    artifact_file = artifact_path_for_business(business_id)
    trained_at = datetime.now(timezone.utc).isoformat()
    bundle = {
        "business_id": business_id,
        "best_model_name": best_model_name,
        "model": final_model,
        "feature_columns": FEATURE_COLUMNS,
        "residual_std": residual_std,
        "comparison": comparison_results,
        "feature_importances": feature_importances,
        "training_rows": int(len(train_df)),
        "validation_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "history_rows": int(len(daily_df)),
        "history_end_date": pd.to_datetime(daily_df["date"]).max().date().isoformat(),
        "trained_at": trained_at,
        "artifact_path": str(artifact_file),
    }

    if save_artifact:
        joblib.dump(bundle, artifact_file)

    return bundle


def load_saved_sales_bundle(business_id: int) -> dict[str, Any] | None:
    """Load persisted Joblib model bundle for a business if present."""
    path = artifact_path_for_business(business_id)
    if not path.exists():
        return None
    try:
        return joblib.load(path)
    except Exception:
        return None


def _statistical_baseline_forecast(
    daily_df: pd.DataFrame, horizon_days: int
) -> tuple[pd.DataFrame, float]:
    """Weekday-weighted moving baseline used only when 21-44 days of data exist."""
    history = daily_df.sort_values("date").reset_index(drop=True).copy()
    history["dow"] = pd.to_datetime(history["date"]).dt.dayofweek
    overall_mean = float(history["revenue"].mean()) or 0.0
    dow_means = history.groupby("dow")["revenue"].mean().to_dict()
    recent_mean = float(history["revenue"].tail(14).mean()) or overall_mean
    residual_std = float(history["revenue"].std()) if len(history) > 1 else 0.0

    last_date = pd.to_datetime(history["date"]).max()
    rows = []
    for step in range(1, horizon_days + 1):
        next_date = last_date + pd.Timedelta(days=step)
        dow = next_date.dayofweek
        dow_factor = (dow_means.get(dow, overall_mean) / overall_mean) if overall_mean > 0 else 1.0
        pred = max(0.0, recent_mean * dow_factor)
        margin = 1.28 * residual_std * np.sqrt(1.0 + step / 30.0)
        rows.append(
            {
                "date": next_date.date().isoformat(),
                "day_name": next_date.strftime("%A"),
                "predicted_revenue": round(pred, 2),
                "lower_bound": round(max(0.0, pred - margin), 2),
                "upper_bound": round(pred + margin, 2),
            }
        )
    return pd.DataFrame(rows), residual_std


def generate_sales_forecast(
    daily_df: pd.DataFrame,
    business_id: int,
    horizon_days: int = 30,
    force_retrain: bool = False,
) -> dict[str, Any]:
    """Generate day-wise, weekday, and monthly revenue forecasts plus peak/low day analysis."""
    if daily_df is None or daily_df.empty:
        return {
            "sufficient_data": False,
            "message": "No historical sales records found. Upload sales data to generate forecasts.",
            "history_days": 0,
            "model_used": None,
            "forecasts": [],
            "monthly_forecast": [],
            "weekday_comparison": [],
            "high_sales_days": [],
            "low_sales_days": [],
            "evaluation": None,
        }

    history = daily_df[["date", "revenue"]].copy()
    history["date"] = pd.to_datetime(history["date"])
    history = history.sort_values("date").reset_index(drop=True)
    n_days = len(history)

    if n_days < MIN_STATISTICAL_HISTORY_DAYS:
        return {
            "sufficient_data": False,
            "message": (
                f"Insufficient historical data for forecasting ({n_days} days available; "
                f"at least {MIN_STATISTICAL_HISTORY_DAYS} days required, and "
                f"{MIN_FULL_ML_HISTORY_DAYS}+ days recommended for ML model comparison)."
            ),
            "history_days": n_days,
            "model_used": None,
            "forecasts": [],
            "monthly_forecast": [],
            "weekday_comparison": [],
            "high_sales_days": [],
            "low_sales_days": [],
            "evaluation": None,
        }

    bundle: dict[str, Any] | None = None
    if n_days >= MIN_FULL_ML_HISTORY_DAYS:
        if not force_retrain:
            bundle = load_saved_sales_bundle(business_id)
        latest_hist_date = history["date"].max().date().isoformat()
        if (
            bundle is None
            or bundle.get("history_rows") != n_days
            or bundle.get("history_end_date") != latest_hist_date
        ):
            bundle = train_and_evaluate_sales_models(history, business_id=business_id)

        model = bundle["model"]
        residual_std = float(bundle.get("residual_std", 0.0))
        model_used = bundle["best_model_name"]
        working = history.copy()
        forecast_rows: list[dict[str, Any]] = []

        for step in range(1, horizon_days + 1):
            next_date = working["date"].max() + pd.Timedelta(days=1)
            placeholder = pd.DataFrame({"date": [next_date], "revenue": [0.0]})
            combined = pd.concat([working, placeholder], ignore_index=True)
            feats = create_time_series_features(combined, target_col="revenue")
            X_next = feats[FEATURE_COLUMNS].iloc[[-1]].ffill().fillna(0.0)
            pred = max(0.0, float(model.predict(X_next)[0]))

            # 80% prediction interval scaling modestly with forecast horizon
            margin = 1.28 * residual_std * (1.0 + 0.015 * step)
            forecast_rows.append(
                {
                    "date": next_date.date().isoformat(),
                    "day_name": next_date.strftime("%A"),
                    "predicted_revenue": round(pred, 2),
                    "lower_bound": round(max(0.0, pred - margin), 2),
                    "upper_bound": round(pred + margin, 2),
                }
            )
            working = pd.concat(
                [working, pd.DataFrame({"date": [next_date], "revenue": [pred]})],
                ignore_index=True,
            )

        forecast_df = pd.DataFrame(forecast_rows)
    else:
        forecast_df, residual_std = _statistical_baseline_forecast(history, horizon_days)
        model_used = "Weekday Seasonal Baseline (21-44d history)"

    # Identify expected high-sales and low-sales days using data-driven thresholds
    preds = forecast_df["predicted_revenue"]
    q75 = float(preds.quantile(0.75)) if len(preds) >= 4 else float(preds.mean())
    q25 = float(preds.quantile(0.25)) if len(preds) >= 4 else float(preds.mean())
    mean_pred = float(preds.mean())

    high_days_df = forecast_df[forecast_df["predicted_revenue"] >= q75].sort_values(
        "predicted_revenue", ascending=False
    )
    low_days_df = forecast_df[forecast_df["predicted_revenue"] <= q25].sort_values(
        "predicted_revenue", ascending=True
    )

    # Upcoming days in the current year from forecast horizon
    current_year = int(history["date"].max().year)
    forecast_df["year"] = pd.to_datetime(forecast_df["date"]).dt.year
    current_year_peaks = forecast_df[
        (forecast_df["year"] == current_year)
        & (forecast_df["predicted_revenue"] >= q75)
    ]
    if current_year_peaks.empty:
        current_year_peaks = high_days_df

    # Monthly forecast aggregation
    forecast_df["month"] = pd.to_datetime(forecast_df["date"]).dt.strftime("%Y-%m")
    monthly_forecast = (
        forecast_df.groupby("month", as_index=False)
        .agg(
            predicted_revenue=("predicted_revenue", "sum"),
            lower_bound=("lower_bound", "sum"),
            upper_bound=("upper_bound", "sum"),
            days=("date", "count"),
        )
        .round(2)
        .to_dict(orient="records")
    )

    # Weekday comparison: Historical average vs Predicted average
    hist_wd = history.copy()
    hist_wd["day_name"] = hist_wd["date"].dt.strftime("%A")
    hist_wd["dow_idx"] = hist_wd["date"].dt.dayofweek
    hist_by_wd = (
        hist_wd.groupby(["dow_idx", "day_name"], as_index=False)["revenue"]
        .mean()
        .rename(columns={"revenue": "historical_avg_revenue"})
    )

    pred_wd = forecast_df.copy()
    pred_wd["dow_idx"] = pd.to_datetime(pred_wd["date"]).dt.dayofweek
    pred_by_wd = (
        pred_wd.groupby(["dow_idx", "day_name"], as_index=False)["predicted_revenue"]
        .mean()
        .rename(columns={"predicted_revenue": "predicted_avg_revenue"})
    )

    wd_merged = (
        pd.merge(hist_by_wd, pred_by_wd, on=["dow_idx", "day_name"], how="outer")
        .sort_values("dow_idx")
        .fillna(0.0)
        .round(2)
    )

    evaluation_summary = None
    if bundle is not None:
        evaluation_summary = {
            "best_model": bundle["best_model_name"],
            "comparison": bundle["comparison"],
            "feature_importances": bundle["feature_importances"],
            "training_rows": bundle["training_rows"],
            "validation_rows": bundle["validation_rows"],
            "test_rows": bundle["test_rows"],
            "trained_at": bundle["trained_at"],
        }

    return {
        "sufficient_data": True,
        "message": "Forecast generated successfully.",
        "history_days": n_days,
        "model_used": model_used,
        "projected_total_revenue": round(float(preds.sum()), 2),
        "projected_daily_avg": round(mean_pred, 2),
        "forecasts": forecast_df.drop(columns=["year", "month"]).to_dict(orient="records"),
        "monthly_forecast": monthly_forecast,
        "weekday_comparison": wd_merged.to_dict(orient="records"),
        "high_sales_days": current_year_peaks.head(10).drop(
            columns=["year", "month"], errors="ignore"
        ).to_dict(orient="records"),
        "low_sales_days": low_days_df.head(10).drop(
            columns=["year", "month"], errors="ignore"
        ).to_dict(orient="records"),
        "evaluation": evaluation_summary,
    }
