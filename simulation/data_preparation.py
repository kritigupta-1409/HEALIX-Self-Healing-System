from pathlib import Path

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


def main():
    # Find the dataset beside this script, independent of the working directory.
    script_directory = Path(__file__).resolve().parent
    csv_path = script_directory / "synthetic_metrics.csv"
    dataset = pd.read_csv(csv_path)

    # Use only the requested metrics as model inputs and fault_type as the target.
    feature_columns = [
        "cpu_usage_percent",
        "memory_percent",
        "response_time_ms",
    ]
    X = dataset[feature_columns]
    y = dataset["fault_type"]

    # Keep each fault category represented in both splits.
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    # Fit the median imputer on training data only to avoid test-data leakage.
    preprocessing_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )
    X_train_processed = preprocessing_pipeline.fit_transform(X_train)
    X_test_processed = preprocessing_pipeline.transform(X_test)

    print("Original dataset shape:")
    print(dataset.shape)

    print("\nTraining feature shape:")
    print(X_train_processed.shape)

    print("\nTesting feature shape:")
    print(X_test_processed.shape)

    print("\nTraining target distribution:")
    print(y_train.value_counts())

    print("\nTesting target distribution:")
    print(y_test.value_counts())

    no_missing_values = (
        not pd.isna(X_train_processed).any()
        and not pd.isna(X_test_processed).any()
    )
    print("\nNo missing values remain in processed features:")
    print(no_missing_values)


if __name__ == "__main__":
    main()
