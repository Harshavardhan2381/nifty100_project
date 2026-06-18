from pathlib import Path
import os
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

CORE_PATH = Path(os.getenv("RAW_CORE"))
SUPP_PATH = Path(os.getenv("RAW_SUPPLEMENTARY"))

def load_excel(file_path):
    return pd.read_excel(
        file_path,
        header=1
    )

def load_core_files():
    files = list(CORE_PATH.glob("*.xlsx"))

    data = {}

    for file in files:
        data[file.stem] = load_excel(file)

    return data


def load_supplementary_files():
    files = list(SUPP_PATH.glob("*.xlsx"))

    data = {}

    for file in files:
        data[file.stem] = load_excel(file)

    return data


if __name__ == "__main__":

    core_data = load_core_files()
    supp_data = load_supplementary_files()

    print("\nCORE FILES")
    for name, df in core_data.items():
        print(name, df.shape)

    print("\nSUPPLEMENTARY FILES")
    for name, df in supp_data.items():
        print(name, df.shape)
