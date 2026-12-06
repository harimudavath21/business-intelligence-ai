import pandas as pd
from ingestion.validation import validate_sales_data


def process_excel(file):
    df = pd.read_excel(file)
    return validate_sales_data(df)