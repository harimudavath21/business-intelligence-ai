"""Forecasting and ML model evaluation orchestration service."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from backend.services.data_loader import load_sales_df
from database.models import Business, ModelEvaluationRun
from ml.models.sales_forecaster import (
    MIN_FULL_ML_HISTORY_DAYS,
    load_saved_sales_bundle,
)
from ml.predict import run_demand_forecast, run_sales_forecast
from ml.preprocessing.cleaner import prepare_daily_sales_series
from ml.train import run_training


def _persist_evaluation_if_needed(
    db: Session, business_id: int, eval_data: dict[str, Any], artifact_path: str
) -> None:
    if not eval_data or not eval_data.get("comparison"):
        return
    best_name = eval_data["best_model"]
    best_row = next(
        (r for r in eval_data["comparison"] if r["model_name"] == best_name),
        eval_data["comparison"][0],
    )
    latest = (
        db.query(ModelEvaluationRun)
        .filter(ModelEvaluationRun.business_id == business_id)
        .order_by(ModelEvaluationRun.id.desc())
        .first()
    )
    if (
        latest is not None
        and latest.model_name == best_name
        and latest.training_rows == eval_data.get("training_rows", 0)
        and latest.test_rows == eval_data.get("test_rows", 0)
    ):
        return

    run = ModelEvaluationRun(
        business_id=business_id,
        model_name=best_name,
        all_models_metrics=json.dumps(eval_data["comparison"]),
        mae=float(best_row["test_mae"]),
        rmse=float(best_row["test_rmse"]),
        wape=float(best_row["test_wape"]),
        r2=float(best_row["test_r2"]),
        training_rows=int(eval_data.get("training_rows", 0)),
        validation_rows=int(eval_data.get("validation_rows", 0)),
        test_rows=int(eval_data.get("test_rows", 0)),
        artifact_path=artifact_path,
    )
    db.add(run)
    db.commit()


def get_sales_forecast_service(
    db: Session,
    business: Business,
    horizon_days: int = 30,
    force_retrain: bool = False,
) -> dict[str, Any]:
    """Generate revenue forecasts and persist evaluation summary if newly trained."""
    sales_df = load_sales_df(db, business.id)
    result = run_sales_forecast(
        sales_df=sales_df,
        business_id=business.id,
        horizon_days=horizon_days,
        force_retrain=force_retrain,
    )
    if result.get("evaluation"):
        bundle = load_saved_sales_bundle(business.id)
        artifact_path = bundle["artifact_path"] if bundle else ""
        _persist_evaluation_if_needed(db, business.id, result["evaluation"], artifact_path)

    # Include recent 90 days of historical daily revenue for visual overlay
    daily_hist = prepare_daily_sales_series(sales_df)
    hist_tail = []
    if not daily_hist.empty:
        tail_df = daily_hist.tail(90).copy()
        tail_df["date"] = tail_df["date"].dt.strftime("%Y-%m-%d")
        hist_tail = tail_df[["date", "revenue", "orders", "units"]].round(2).to_dict(
            orient="records"
        )
    result["historical_daily"] = hist_tail
    return result


def get_demand_forecast_service(
    db: Session,
    business: Business,
    horizon_days: int = 30,
) -> dict[str, Any]:
    """Generate product-level and category-level demand forecasts."""
    sales_df = load_sales_df(db, business.id)
    return run_demand_forecast(sales_df=sales_df, horizon_days=horizon_days)


def get_model_evaluation_service(
    db: Session,
    business: Business,
    retrain: bool = False,
) -> dict[str, Any]:
    """Return latest chronological evaluation metrics across candidate ML models."""
    sales_df = load_sales_df(db, business.id)
    daily_df = prepare_daily_sales_series(sales_df)
    n_days = len(daily_df)

    if n_days < MIN_FULL_ML_HISTORY_DAYS:
        return {
            "sufficient_data": False,
            "message": (
                f"At least {MIN_FULL_ML_HISTORY_DAYS} daily observations are required for "
                f"chronological train/validation/test ML model benchmarking (currently {n_days} days)."
            ),
            "history_days": n_days,
            "best_model": None,
            "comparison": [],
            "feature_importances": [],
            "history_runs": [],
        }

    bundle = load_saved_sales_bundle(business.id)
    latest_hist_date = daily_df["date"].max().date().isoformat()
    if (
        retrain
        or bundle is None
        or bundle.get("history_rows") != n_days
        or bundle.get("history_end_date") != latest_hist_date
    ):
        bundle = run_training(sales_df, business_id=business.id)
        _persist_evaluation_if_needed(
            db,
            business.id,
            {
                "best_model": bundle["best_model_name"],
                "comparison": bundle["comparison"],
                "training_rows": bundle["training_rows"],
                "validation_rows": bundle["validation_rows"],
                "test_rows": bundle["test_rows"],
            },
            bundle["artifact_path"],
        )

    runs = (
        db.query(ModelEvaluationRun)
        .filter(ModelEvaluationRun.business_id == business.id)
        .order_by(ModelEvaluationRun.trained_at.desc())
        .limit(10)
        .all()
    )

    return {
        "sufficient_data": True,
        "message": "Chronological evaluation completed.",
        "history_days": n_days,
        "best_model": bundle["best_model_name"],
        "comparison": bundle["comparison"],
        "feature_importances": bundle.get("feature_importances", []),
        "training_rows": bundle["training_rows"],
        "validation_rows": bundle["validation_rows"],
        "test_rows": bundle["test_rows"],
        "trained_at": bundle["trained_at"],
        "history_runs": [
            {
                "id": r.id,
                "model_name": r.model_name,
                "mae": r.mae,
                "rmse": r.rmse,
                "wape": r.wape,
                "r2": r.r2,
                "training_rows": r.training_rows,
                "validation_rows": r.validation_rows,
                "test_rows": r.test_rows,
                "trained_at": r.trained_at.isoformat(),
            }
            for r in runs
        ],
    }
