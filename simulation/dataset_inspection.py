from pathlib import Path

import pandas as pd


def main():
    # Locate the CSV beside this script, independent of the current directory.
    script_directory = Path(__file__).resolve().parent
    csv_path = script_directory / "synthetic_metrics.csv"

    # Load the dataset for inspection only; no data is written or changed.
    dataset = pd.read_csv(csv_path)

    print("First 5 records:")
    print(dataset.head())

    print("\nDataset shape:")
    print(dataset.shape)

    print("\nColumn names:")
    print(dataset.columns)

    print("\nData types:")
    print(dataset.dtypes)

    print("\nMissing values per column:")
    print(dataset.isnull().sum())

    print("\nFault category distribution:")
    print(dataset["fault_type"].value_counts())

    print("\nBasic numerical statistics:")
    print(dataset.describe())


if __name__ == "__main__":
    main()
