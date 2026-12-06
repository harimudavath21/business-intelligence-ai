import pandas as pd
from ingestion.validation import validate_sales_data


def process_csv(file):
    df = pd.read_csv(file)
    return validate_sales_data(df)