import pandas as pd


def normalize_year(year):
    """
    Convert year values into integer format.
    Examples:
    2024 -> 2024
    2024.0 -> 2024
    '2023-24' -> 2023
    """

    if pd.isna(year):
        return None

    year = str(year).strip()

    if "-" in year:
        return int(year[:4])

    return int(float(year))


def normalize_ticker(ticker):
    """
    Standardize ticker symbols.
    """

    if ticker is None:
        return None

    return str(ticker).strip().upper()
