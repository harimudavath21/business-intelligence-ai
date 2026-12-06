
import pandas as pd

from ml.feature_engineering import (
    create_features,
    FEATURE_COLUMNS
)

from ml.train import train_sales_model


def forecast_sales(daily_data, days=7):

    if daily_data.empty:
        raise ValueError("No historical sales data available.")

    history = daily_data[["date", "revenue"]].copy()
    history["date"] = pd.to_datetime(history["date"])
    history = history.sort_values("date").reset_index(drop=True)

    model, method = train_sales_model(history)

    predictions = []

    for _ in range(days):

        next_date = history["date"].max() + pd.Timedelta(days=1)

        if model is not None:

            features = create_features(history)

            latest_features = features.iloc[[-1]].copy()

            # Generate features for the next date
            next_row = pd.DataFrame({
                "date": [next_date],
                "revenue": [0]
            })

            combined = pd.concat(
                [history, next_row],
                ignore_index=True
            )

            next_features = create_features(combined)
            X_next = next_features[FEATURE_COLUMNS].iloc[[-1]]

            prediction = float(model.predict(X_next)[0])

        else:
            # Fallback: average revenue from the last 7 observations
            prediction = float(
                history["revenue"].tail(7).mean()
            )

        prediction = max(0, prediction)

        predictions.append({
            "date": next_date,
            "predicted_revenue": round(prediction, 2),
            "method": method if model is not None else "7-day average"
        })

        # Append prediction so future days can use it as a lag
        history = pd.concat(
            [
                history,
                pd.DataFrame({
                    "date": [next_date],
                    "revenue": [prediction]
                })
            ],
            ignore_index=True
        )

    return pd.DataFrame(predictions)
