
from xgboost import XGBRegressor

from ml.feature_engineering import (
    create_features,
    FEATURE_COLUMNS
)


def train_sales_model(daily_data):

    if len(daily_data) < 60:
        return None, "Insufficient data for XGBoost"

    featured_data = create_features(daily_data)

    training_data = featured_data.dropna(
        subset=FEATURE_COLUMNS + ["revenue"]
    )

    if len(training_data) < 30:
        return None, "Insufficient training records"

    X = training_data[FEATURE_COLUMNS]
    y = training_data["revenue"]

    model = XGBRegressor(
        n_estimators=300,
        max_depth=4,
        learning_rate=0.03,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        random_state=42
    )

    model.fit(X, y)

    return model, "XGBoost"
