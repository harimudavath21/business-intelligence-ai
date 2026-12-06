
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

from ml.feature_engineering import (
    create_features,
    FEATURE_COLUMNS
)


def evaluate_sales_model(daily_data):

    if len(daily_data) < 60:
        raise ValueError(
            "At least 60 calendar days of sales history are required "
            "for this initial evaluation."
        )

    data = daily_data.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.sort_values("date").reset_index(drop=True)

    featured = create_features(data)

    featured = featured.dropna(
        subset=FEATURE_COLUMNS + ["revenue", "lag_7"]
    ).reset_index(drop=True)

    if len(featured) < 30:
        raise ValueError(
            "Not enough usable records after creating time-series features."
        )

    # Chronological split: earliest 80% for training, latest 20% for testing
    split_index = int(len(featured) * 0.8)

    train = featured.iloc[:split_index]
    test = featured.iloc[split_index:]

    if len(train) < 20 or len(test) < 7:
        raise ValueError(
            "Not enough training or testing records. "
            "Upload more historical sales data."
        )

    X_train = train[FEATURE_COLUMNS]
    y_train = train["revenue"]

    X_test = test[FEATURE_COLUMNS]
    y_test = test["revenue"]

    model = XGBRegressor(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.03,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        random_state=42
    )

    model.fit(X_train, y_train)

    xgb_predictions = np.maximum(
        0,
        model.predict(X_test)
    )

    # Predict using revenue from the same weekday last week
    baseline_predictions = np.maximum(
        0,
        test["lag_7"].to_numpy()
    )

    def calculate_metrics(actual, predicted):

        mae = np.mean(np.abs(actual - predicted))

        rmse = np.sqrt(
            np.mean((actual - predicted) ** 2)
        )

        denominator = np.sum(np.abs(actual))

        wape = (
            np.sum(np.abs(actual - predicted)) / denominator * 100
            if denominator != 0
            else np.nan
        )

        return {
            "MAE": round(float(mae), 2),
            "RMSE": round(float(rmse), 2),
            "WAPE (%)": round(float(wape), 2)
            if not np.isnan(wape) else None
        }

    xgb_metrics = calculate_metrics(
        y_test.to_numpy(),
        xgb_predictions
    )

    baseline_metrics = calculate_metrics(
        y_test.to_numpy(),
        baseline_predictions
    )

    comparison = pd.DataFrame({
        "date": test["date"].to_numpy(),
        "actual_revenue": y_test.to_numpy(),
        "xgboost_prediction": xgb_predictions,
        "baseline_prediction": baseline_predictions
    })

    metrics = pd.DataFrame([
        {"Model": "XGBoost", **xgb_metrics},
        {"Model": "Seasonal Naive", **baseline_metrics}
    ])

    return metrics, comparison
